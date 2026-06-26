from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping

from crypto_ai_system.events.dead_letter_queue import DeadLetterQueue
from crypto_ai_system.stores.decision_store import DecisionStore
from crypto_ai_system.stores.execution_store import ExecutionStore
from crypto_ai_system.stores.market_snapshot_store import MarketSnapshotStore
from crypto_ai_system.stores.missed_trade_store import MissedTradeStore
from crypto_ai_system.stores.outcome_store import OutcomeStore
from crypto_ai_system.stores.signal_store import SignalStore


EVENT_STORE_MAP = {
    "market.snapshot": "market_snapshot_store.jsonl",
    "signal.entry_candidate": "signal_store.jsonl",
    "decision.parallel_gate_runner": "decision_store.jsonl",
    "decision.production_entry_gate": "decision_store.jsonl",
    "decision.hot_path_blocked": "decision_store.jsonl",
    "execution.paper_route_result": "execution_store.jsonl",
    "execution.shadow_route_result": "execution_store.jsonl",
    "order_lifecycle.shadow_result": "order_lifecycle_store.jsonl",
    "outcome.trade_result": "outcome_store.jsonl",
    "missed_trade.blocked_candidate": "missed_trade_store.jsonl",
}

EVENT_STORE_CLASS_MAP = {
    "market.snapshot": MarketSnapshotStore,
    "signal.entry_candidate": SignalStore,
    "decision.parallel_gate_runner": DecisionStore,
    "decision.production_entry_gate": DecisionStore,
    "decision.hot_path_blocked": DecisionStore,
    "execution.paper_route_result": ExecutionStore,
    "execution.shadow_route_result": ExecutionStore,
    "outcome.trade_result": OutcomeStore,
    "missed_trade.blocked_candidate": MissedTradeStore,
}


@dataclass(frozen=True)
class WorkerConsumeResult:
    status: str
    consumed_events: int
    written_events: int
    skipped_events: int
    failed_events: int
    store_counts: dict[str, int] = field(default_factory=dict)
    dead_letter_count: int = 0
    source_path: str | None = None
    store_dir: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class StoreWriterWorker:
    """Cold Path worker that consumes EventBus JSONL events and writes stores.

    This worker is intentionally separate from HotPathOrderService. Running it is
    a Cold Path action and can be scheduled or retried independently.
    """

    def __init__(
        self,
        event_path: str | Path = "data/events/hot_path_events.jsonl",
        store_dir: str | Path = "data/stores",
        dead_letter_path: str | Path = "data/events/dead_letter.jsonl",
    ) -> None:
        self.event_path = Path(event_path)
        self.store_dir = Path(store_dir)
        self.dead_letters = DeadLetterQueue(dead_letter_path)

    def consume_all(self) -> WorkerConsumeResult:
        self.store_dir.mkdir(parents=True, exist_ok=True)
        if not self.event_path.exists():
            return WorkerConsumeResult("NO_EVENTS", 0, 0, 0, 0, source_path=str(self.event_path), store_dir=str(self.store_dir))

        consumed = written = skipped = failed = dead = 0
        store_counts: dict[str, int] = {}
        seen_ids: set[str] = set()
        with self.event_path.open("r", encoding="utf-8") as fh:
            for line_no, line in enumerate(fh, start=1):
                text = line.strip()
                if not text:
                    skipped += 1
                    continue
                consumed += 1
                try:
                    event = json.loads(text)
                    event_id = str(event.get("event_id") or "")
                    event_type = str(event.get("event_type") or "")
                    if event_id and event_id in seen_ids:
                        skipped += 1
                        continue
                    if event_id:
                        seen_ids.add(event_id)
                    store_cls = EVENT_STORE_CLASS_MAP.get(event_type)
                    store_name = EVENT_STORE_MAP.get(event_type, "unknown_event_store.jsonl")
                    if store_cls is not None:
                        result = store_cls(store_dir=self.store_dir).append_event(event)
                        if not result.written:
                            raise ValueError("store_validation_failed:" + ",".join(result.errors))
                    else:
                        self._append_store(store_name, event)
                    written += 1
                    store_counts[store_name] = store_counts.get(store_name, 0) + 1
                except Exception as exc:
                    failed += 1
                    dead += 1
                    self.dead_letters.append(event={"raw_line": text, "line_no": line_no}, reason="worker_consume_failed", error=str(exc))
        status = "CONSUMED" if failed == 0 else "CONSUMED_WITH_ERRORS"
        return WorkerConsumeResult(status, consumed, written, skipped, failed, store_counts, dead, str(self.event_path), str(self.store_dir))

    def _append_store(self, store_name: str, event: Mapping[str, Any]) -> None:
        path = self.store_dir / store_name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(event), ensure_ascii=False, sort_keys=True, default=str) + "\n")


def run_store_writer_worker(
    event_path: str | Path = "data/events/hot_path_events.jsonl",
    store_dir: str | Path = "data/stores",
) -> dict[str, Any]:
    return StoreWriterWorker(event_path=event_path, store_dir=store_dir).consume_all().to_dict()

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


PASS = "PASS"
FAIL = "FAIL"
TIMEOUT = "TIMEOUT"
EXCEPTION = "EXCEPTION"


@dataclass(frozen=True)
class RuntimeGateResult:
    """Common v5 Hot Path gate result schema.

    Used by the ParallelGateRunner. It intentionally carries latency and
    timeout metadata so Hot Path performance can be measured without doing any
    DB/report writes inside the trading thread.
    """

    name: str
    passed: bool
    status: str
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)
    latency_ms: float = 0.0
    timeout: bool = False
    exception: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def coerce_gate_result(raw: Any, *, name: str, latency_ms: float = 0.0, timeout: bool = False, exception: str | None = None) -> RuntimeGateResult:
    """Convert legacy gate results or dictionaries into RuntimeGateResult."""
    if isinstance(raw, RuntimeGateResult):
        return RuntimeGateResult(
            name=raw.name,
            passed=raw.passed,
            status=raw.status,
            block_reasons=list(raw.block_reasons),
            warnings=list(raw.warnings),
            details=dict(raw.details),
            latency_ms=latency_ms if latency_ms else raw.latency_ms,
            timeout=timeout or raw.timeout,
            exception=exception or raw.exception,
        )
    data: dict[str, Any]
    to_dict = getattr(raw, "to_dict", None)
    if callable(to_dict):
        data = dict(to_dict())
    elif isinstance(raw, dict):
        data = dict(raw)
    else:
        return RuntimeGateResult(
            name=name,
            passed=False,
            status=EXCEPTION,
            block_reasons=["GATE_RESULT_INVALID"],
            details={"raw_type": type(raw).__name__},
            latency_ms=latency_ms,
            timeout=timeout,
            exception=exception,
        )
    return RuntimeGateResult(
        name=str(data.get("name") or name),
        passed=bool(data.get("passed", False)) and not timeout and exception is None,
        status=str(data.get("status") or (PASS if data.get("passed") else FAIL)),
        block_reasons=list(data.get("block_reasons") or []),
        warnings=list(data.get("warnings") or []),
        details=dict(data.get("details") or {}),
        latency_ms=latency_ms,
        timeout=timeout,
        exception=exception,
    )

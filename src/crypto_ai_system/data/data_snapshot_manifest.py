from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import pandas as pd

from crypto_ai_system.config import AppConfig
from crypto_ai_system.utils.audit import sha256_file, sha256_json, stable_id, utc_now_canonical


DATA_SNAPSHOT_MANIFEST_VERSION = "step270_raw_data_snapshot_manifest_v1"
OPTIONAL_DATA_HEALTH_VERSION = "step270_optional_data_health_v1"

OPTIONAL_COLLECTOR_GROUPS: dict[str, dict[str, str]] = {
    "binance_futures": {
        "source": "binance_futures_public",
        "feature_frame": "binance_derivatives_features",
        "matrix_group": "extra_derivatives_features",
    },
    "coinmetrics_exchange_flow": {
        "source": "coinmetrics_community",
        "feature_frame": "exchange_flow_features",
        "matrix_group": "exchange_flow_features",
    },
    "farside_etf_flow": {
        "source": "farside_etf_flow",
        "feature_frame": "etf_flow_features",
        "matrix_group": "etf_flow_features",
    },
    "defillama_stablecoins": {
        "source": "defillama_stablecoins",
        "feature_frame": "stablecoin_liquidity_features",
        "matrix_group": "stablecoin_liquidity_features",
    },
}

FEATURE_FRAME_TO_COLLECTOR = {
    spec["feature_frame"]: name for name, spec in OPTIONAL_COLLECTOR_GROUPS.items()
}


def _canonical_ts(value: Any) -> str | None:
    ts = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(ts):
        return None
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def _now_ts(now_utc: str | None = None) -> pd.Timestamp:
    value = now_utc or utc_now_canonical()
    ts = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(ts):
        ts = pd.to_datetime(utc_now_canonical(), utc=True)
    return ts


def _frame_hash(frame: pd.DataFrame) -> str:
    if frame is None or frame.empty:
        return sha256_json([])
    canonical = frame.copy().replace({np.nan: None})
    canonical = canonical.reindex(sorted(canonical.columns), axis=1)
    return sha256_json(canonical.to_dict(orient="records"))


def _frame_timestamp_range(frame: pd.DataFrame) -> tuple[str | None, str | None]:
    if frame is None or frame.empty or "timestamp" not in frame.columns:
        return None, None
    ts = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce").dropna()
    if ts.empty:
        return None, None
    return ts.min().strftime("%Y-%m-%dT%H:%M:%SZ"), ts.max().strftime("%Y-%m-%dT%H:%M:%SZ")


def _latest_timestamp_for_frames(frames: Mapping[str, pd.DataFrame], frame_names: list[str]) -> str | None:
    latest: pd.Timestamp | None = None
    for name in frame_names:
        frame = frames.get(name)
        if frame is None or frame.empty or "timestamp" not in frame.columns:
            continue
        ts = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce").dropna()
        if ts.empty:
            continue
        candidate = ts.max()
        if latest is None or candidate > latest:
            latest = candidate
    return latest.strftime("%Y-%m-%dT%H:%M:%SZ") if latest is not None else None


def _collector_frame_names(collector_name: str, raw_frames: Mapping[str, pd.DataFrame]) -> list[str]:
    if collector_name == "binance_futures":
        return [name for name in raw_frames if name.startswith("binance_")]
    if collector_name == "coinmetrics_exchange_flow":
        return ["coinmetrics_exchange_flow"]
    if collector_name == "farside_etf_flow":
        return ["farside_btc_etf_flow"]
    if collector_name == "defillama_stablecoins":
        return [name for name in raw_frames if name.startswith("defillama_")]
    return []


def _max_age_sec_for(cfg: AppConfig | None, collector_name: str) -> float:
    if cfg is None:
        return 72 * 3600.0
    specific = cfg.get(f"additional_data.health.{collector_name}.max_age_sec")
    if specific is not None:
        try:
            return float(specific)
        except Exception:
            pass
    default = cfg.get("additional_data.health.max_age_sec", 72 * 3600)
    try:
        return float(default)
    except Exception:
        return 72 * 3600.0


def _error_text(status: Mapping[str, Any]) -> str | None:
    error = status.get("error")
    if error:
        return str(error)
    errors = status.get("errors")
    if isinstance(errors, dict) and errors:
        return json.dumps(errors, sort_keys=True, ensure_ascii=False, default=str)
    if isinstance(errors, list) and errors:
        return json.dumps(errors, sort_keys=True, ensure_ascii=False, default=str)
    return None


def build_optional_source_health(
    collector_name: str,
    status: Mapping[str, Any] | None,
    raw_frames: Mapping[str, pd.DataFrame],
    cfg: AppConfig | None = None,
    *,
    now_utc: str | None = None,
) -> dict[str, Any]:
    spec = OPTIONAL_COLLECTOR_GROUPS[collector_name]
    status = dict(status or {})
    frame_names = _collector_frame_names(collector_name, raw_frames)
    rows = int(sum(len(raw_frames.get(name, pd.DataFrame())) for name in frame_names))
    enabled = bool(status.get("enabled", True))
    data_available = bool(status.get("data_available", rows > 0 or bool(status.get("frames"))))
    ok = bool(status.get("ok", False))
    collector_error = _error_text(status)
    last_success_utc = _latest_timestamp_for_frames(raw_frames, frame_names) if data_available else None
    source_age_sec: float | None = None
    stale = False
    if last_success_utc:
        age = (_now_ts(now_utc) - pd.to_datetime(last_success_utc, utc=True)).total_seconds()
        source_age_sec = max(0.0, float(age))
        stale = source_age_sec > _max_age_sec_for(cfg, collector_name)

    if not enabled:
        collector_status = "disabled"
    elif collector_error and not data_available:
        collector_status = "error"
    elif not data_available:
        collector_status = "missing"
    elif stale:
        collector_status = "stale"
    elif ok or data_available:
        collector_status = "ok"
    else:
        collector_status = "error"

    return {
        "collector": collector_name,
        "source": str(status.get("source") or spec["source"]),
        "feature_frame": spec["feature_frame"],
        "matrix_group": spec["matrix_group"],
        "enabled": enabled,
        "ok": bool(ok and data_available and not stale),
        "data_available": data_available,
        "rows": rows,
        "collector_status": collector_status,
        "collector_error": collector_error,
        "source_age_sec": source_age_sec,
        "stale": bool(stale),
        "neutral_due_to_missing": bool(not data_available),
        "last_success_utc": last_success_utc,
        "live_candidate_eligible": bool(data_available and not stale and collector_status == "ok"),
        "version": OPTIONAL_DATA_HEALTH_VERSION,
    }


def build_optional_data_health(
    source_status: Mapping[str, Any],
    raw_frames: Mapping[str, pd.DataFrame],
    cfg: AppConfig | None = None,
    *,
    now_utc: str | None = None,
) -> dict[str, dict[str, Any]]:
    return {
        collector: build_optional_source_health(collector, source_status.get(collector, {}), raw_frames, cfg, now_utc=now_utc)
        for collector in OPTIONAL_COLLECTOR_GROUPS
    }


def annotate_feature_frames_with_optional_health(
    feature_frames: Mapping[str, pd.DataFrame],
    optional_data_health: Mapping[str, Mapping[str, Any]],
) -> dict[str, pd.DataFrame]:
    annotated: dict[str, pd.DataFrame] = {}
    for name, frame in (feature_frames or {}).items():
        if frame is None:
            continue
        out = frame.copy()
        collector = FEATURE_FRAME_TO_COLLECTOR.get(name)
        health = optional_data_health.get(collector, {}) if collector else {}
        if health:
            matrix_group = str(health.get("matrix_group") or name)
            values = {
                "collector_status": health.get("collector_status"),
                "collector_error": health.get("collector_error"),
                "source_age_sec": health.get("source_age_sec"),
                "stale": bool(health.get("stale", False)),
                "neutral_due_to_missing": bool(health.get("neutral_due_to_missing", False)),
                "last_success_utc": health.get("last_success_utc"),
                "live_candidate_eligible": bool(health.get("live_candidate_eligible", False)),
            }
            for key, value in values.items():
                out[key] = value
                out[f"{matrix_group}_{key}"] = value
        annotated[name] = out
    return annotated


def build_data_snapshot_manifest(
    raw_frames: Mapping[str, pd.DataFrame],
    source_status: Mapping[str, Any],
    cfg: AppConfig | None = None,
    *,
    source_files: Mapping[str, str] | None = None,
    optional_data_health: Mapping[str, Mapping[str, Any]] | None = None,
    created_at_utc: str | None = None,
) -> dict[str, Any]:
    created = created_at_utc or utc_now_canonical()
    optional_health = dict(optional_data_health or build_optional_data_health(source_status, raw_frames, cfg, now_utc=created))
    frame_summaries: dict[str, dict[str, Any]] = {}
    for name, frame in sorted((raw_frames or {}).items()):
        if not isinstance(frame, pd.DataFrame):
            continue
        min_ts, max_ts = _frame_timestamp_range(frame)
        frame_summaries[name] = {
            "rows": int(len(frame)),
            "columns": sorted(map(str, frame.columns)),
            "frame_sha256": _frame_hash(frame),
            "min_timestamp_utc": min_ts,
            "max_timestamp_utc": max_ts,
        }

    file_summaries: dict[str, dict[str, Any]] = {}
    for name, path_text in sorted((source_files or {}).items()):
        path = Path(path_text)
        file_summaries[name] = {
            "path": str(path),
            "exists": path.exists(),
            "sha256": sha256_file(path) if path.exists() else None,
        }

    source_bundle_sha256 = sha256_json({
        "frames": {k: v["frame_sha256"] for k, v in frame_summaries.items()},
        "files": {k: v["sha256"] for k, v in file_summaries.items()},
        "optional_data_health": optional_health,
    })
    payload = {
        "source_bundle_sha256": source_bundle_sha256,
        "frame_count": len(frame_summaries),
        "source_status": source_status,
        "optional_data_health": optional_health,
    }
    data_snapshot_id = stable_id("data_snapshot", payload, 24)
    price_frames_present = any(
        int(summary.get("rows") or 0) > 0 and any(token in name.lower() for token in ("ohlcv", "price", "candle"))
        for name, summary in frame_summaries.items()
    )
    optional_sources_missing = sorted(
        str(name) for name, health in optional_health.items() if bool(health.get("neutral_due_to_missing"))
    )
    stale_optional_source_count = int(sum(bool(h.get("stale")) for h in optional_health.values()))
    source_status_text = json.dumps(source_status, sort_keys=True, ensure_ascii=False, default=str).lower()
    fallback_flag = "fallback" in source_status_text
    synthetic_flag = "synthetic" in source_status_text
    sample_flag = "sample" in source_status_text
    if not price_frames_present:
        data_quality_status = "blocked_missing_price"
    elif fallback_flag:
        data_quality_status = "blocked_fallback"
    elif synthetic_flag:
        data_quality_status = "blocked_synthetic"
    elif sample_flag:
        data_quality_status = "blocked_sample"
    elif optional_sources_missing:
        data_quality_status = "valid_with_optional_missing"
    else:
        data_quality_status = "valid"
    manifest_without_sha = {
        "data_snapshot_id": data_snapshot_id,
        "source_bundle_sha256": source_bundle_sha256,
        "raw_frames": frame_summaries,
        "source_files": file_summaries,
        "source_status": source_status,
        "optional_data_health": optional_health,
        "hard_required_sources_present": bool(price_frames_present),
        "optional_sources_missing": optional_sources_missing,
        "missing_optional_source_count": int(len(optional_sources_missing)),
        "stale_optional_source_count": stale_optional_source_count,
        "stale_source_count": stale_optional_source_count,
        "fallback_flag": bool(fallback_flag),
        "synthetic_flag": bool(synthetic_flag),
        "sample_flag": bool(sample_flag),
        "data_quality_status": data_quality_status,
        "live_candidate_eligible": bool(
            price_frames_present
            and data_quality_status == "valid"
            and all(h.get("live_candidate_eligible") for h in optional_health.values())
        ),
        "created_at_utc": created,
        "version": DATA_SNAPSHOT_MANIFEST_VERSION,
        "hardening_version": "step285_data_snapshot_registry_hardening_v1",
    }
    data_snapshot_sha256 = sha256_json(manifest_without_sha)
    manifest = dict(manifest_without_sha)
    manifest["data_snapshot_sha256"] = data_snapshot_sha256
    return manifest


def write_data_snapshot_manifest(path: str | Path, manifest: Mapping[str, Any]) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dict(manifest), indent=2, ensure_ascii=False, sort_keys=True, default=str), encoding="utf-8")
    return str(p)


def persist_data_snapshot_registries(cfg: AppConfig, manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Persist source and data snapshot registry records for an immutable manifest.

    Registry files are append-only. Damaged existing registries fail closed via
    RegistryIntegrityError and are not regenerated silently.
    """
    from crypto_ai_system.registry.data_snapshot_registry import persist_data_snapshot_registry_record
    from crypto_ai_system.registry.source_registry import persist_source_registry_records

    source_records = persist_source_registry_records(cfg, manifest)
    data_snapshot_record = persist_data_snapshot_registry_record(
        cfg,
        manifest,
        source_registry_records=source_records,
    )
    return {
        "source_registry_records": source_records,
        "data_snapshot_registry_record": data_snapshot_record,
    }

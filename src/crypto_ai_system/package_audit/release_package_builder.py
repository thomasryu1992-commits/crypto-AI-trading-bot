from __future__ import annotations

import hashlib
import json
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Literal

from .package_profiles import ProfileName, build_package_profile_manifest


@dataclass
class ReleasePackageBuildResult:
    status: str
    profile: str
    source_root: str
    output_zip: str
    manifest_path: str
    included_count: int
    excluded_count: int
    zip_file_count: int
    zip_size_bytes: int
    sha256: str
    release_root_dir: str
    excluded_tests: bool
    excluded_runtime_artifacts: bool
    excluded_step_reports: bool
    destructive_action_performed: bool = False
    functional_code_removed: bool = False
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    auto_live_apply: bool = False
    notes: List[str] | None = None

    def to_dict(self) -> Dict[str, object]:
        payload = asdict(self)
        payload["notes"] = payload.get("notes") or []
        return payload


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_runtime_artifact(rel: str) -> bool:
    return rel.startswith((
        "data/events/",
        "data/reports/",
        "data/telegram/",
        "data/feedback/",
        "data/stores/",
        "storage/latest/",
        "storage/logs/",
    ))


def _is_step_report(rel: str) -> bool:
    name = Path(rel).name
    return name.startswith("STEP") and (name.endswith("_REPORT.md") or name.endswith("_BUILD_VALIDATION.json"))


def _validate_zip_policy(zip_path: Path, *, profile: ProfileName) -> Dict[str, object]:
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = [name for name in zf.namelist() if not name.endswith("/")]
    # Strip the release root dir if present.
    stripped = []
    for name in names:
        parts = Path(name).parts
        stripped.append("/".join(parts[1:]) if len(parts) > 1 else name)
    has_tests = any(p.startswith("tests/") or ("/" not in p and Path(p).name.startswith("test_")) for p in stripped)
    has_runtime_artifacts = any(_is_runtime_artifact(p) for p in stripped)
    has_step_reports = any(_is_step_report(p) for p in stripped)
    return {
        "zip_file_count": len(names),
        "excluded_tests": not has_tests if profile == "release" else True,
        "excluded_runtime_artifacts": not has_runtime_artifacts if profile == "release" else True,
        "excluded_step_reports": not has_step_reports if profile == "release" else True,
        "contains_tests": has_tests,
        "contains_runtime_artifacts": has_runtime_artifacts,
        "contains_step_reports": has_step_reports,
    }


def build_profile_zip(
    root: str | Path,
    output_zip: str | Path,
    *,
    profile: ProfileName = "release",
    release_root_dir: str = "crypto_ai_system_release",
    include_manifest_in_zip: bool = True,
) -> ReleasePackageBuildResult:
    """Build a profile-based ZIP without deleting or modifying the source package.

    Step191 uses the Step190 release profile manifest to create an actual distributable ZIP.
    The builder is intentionally copy-only and fail-safe: it never enables live trading,
    never calls adapters, and never deletes functional code from the source package.
    """
    root_path = Path(root).resolve()
    output_path = Path(output_zip).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    manifest = build_package_profile_manifest(root_path, profile)
    included_files = list(manifest.included_files)
    manifest_payload = {
        "status": "STEP191_RELEASE_PACKAGE_MANIFEST_CREATED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "profile": profile,
        "source_root": root_path.as_posix(),
        "release_root_dir": release_root_dir,
        "included_count": len(included_files),
        "excluded_count": manifest.excluded_count,
        "included_files": included_files,
        "excluded_files": manifest.excluded_files,
        "safety": {
            "destructive_action_performed": False,
            "functional_code_removed": False,
            "live_order_executed": False,
            "real_adapter_call_performed": False,
            "telegram_real_send": False,
            "auto_live_apply": False,
        },
        "notes": [
            "Release ZIP is generated from Step190 profile manifest.",
            "Source package is not modified or pruned destructively.",
            "Release profile excludes tests, step reports, validation JSON, and runtime outputs.",
        ],
    }
    manifest_path = output_path.parent / f"{profile}_package_manifest.json"
    manifest_path.write_text(json.dumps(manifest_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if output_path.exists():
        output_path.unlink()
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in included_files:
            src = root_path / rel
            if not src.exists() or not src.is_file():
                continue
            # Avoid packing the output ZIP or manifest if the dist folder falls under source root.
            if src.resolve() in {output_path, manifest_path}:
                continue
            arcname = f"{release_root_dir}/{rel}"
            zf.write(src, arcname)
        if include_manifest_in_zip:
            zf.writestr(f"{release_root_dir}/RELEASE_PACKAGE_MANIFEST.json", json.dumps(manifest_payload, indent=2, ensure_ascii=False))

    validation = _validate_zip_policy(output_path, profile=profile)
    if profile == "release":
        failed = [
            name for name in ["excluded_tests", "excluded_runtime_artifacts", "excluded_step_reports"]
            if not validation[name]
        ]
        if failed:
            raise AssertionError(f"Release ZIP policy failed: {failed}")

    return ReleasePackageBuildResult(
        status="STEP191_RELEASE_PACKAGE_BUILD_OK",
        profile=profile,
        source_root=root_path.as_posix(),
        output_zip=output_path.as_posix(),
        manifest_path=manifest_path.as_posix(),
        included_count=len(included_files),
        excluded_count=manifest.excluded_count,
        zip_file_count=int(validation["zip_file_count"]),
        zip_size_bytes=output_path.stat().st_size,
        sha256=_sha256_file(output_path),
        release_root_dir=release_root_dir,
        excluded_tests=bool(validation["excluded_tests"]),
        excluded_runtime_artifacts=bool(validation["excluded_runtime_artifacts"]),
        excluded_step_reports=bool(validation["excluded_step_reports"]),
        notes=[
            "Actual release package ZIP was built.",
            "Source package was not destructively modified.",
            "Live execution, adapter calls, Telegram send, and auto-live strategy apply remain disabled.",
        ],
    )


def inspect_release_zip(zip_path: str | Path) -> Dict[str, object]:
    path = Path(zip_path).resolve()
    validation = _validate_zip_policy(path, profile="release")
    return {
        "zip_path": path.as_posix(),
        "zip_size_bytes": path.stat().st_size,
        "sha256": _sha256_file(path),
        **validation,
    }

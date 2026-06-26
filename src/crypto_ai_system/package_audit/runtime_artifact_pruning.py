from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Literal

from .package_inventory import find_runtime_artifact_candidates

ProfileName = Literal["developer", "release", "audit"]


@dataclass
class RuntimeArtifactDecision:
    path: str
    action: str
    reason: str

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class RuntimePruningManifest:
    profile: str
    artifact_count: int
    decisions: List[Dict[str, object]]
    destructive_action_performed: bool
    notes: List[str]

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def build_runtime_pruning_manifest(root: str | Path, profile: ProfileName) -> RuntimePruningManifest:
    artifacts = find_runtime_artifact_candidates(Path(root).resolve())
    decisions: List[RuntimeArtifactDecision] = []
    for rel in artifacts:
        if profile == "release":
            decisions.append(RuntimeArtifactDecision(rel, "prune_from_release_package", "runtime_output_not_required_for_release"))
        elif profile == "developer":
            decisions.append(RuntimeArtifactDecision(rel, "keep_in_developer_package", "useful_for_debugging_or_fixture_review"))
        elif profile == "audit":
            decisions.append(RuntimeArtifactDecision(rel, "keep_in_audit_package", "evidence_for_package_audit"))
        else:
            raise ValueError(f"Unsupported profile: {profile}")
    notes = [
        "This is a dry-run pruning manifest only.",
        "No source package file is deleted by Step190.",
        "Release package generation may use this manifest to exclude runtime outputs.",
    ]
    return RuntimePruningManifest(
        profile=profile,
        artifact_count=len(artifacts),
        decisions=[d.to_dict() for d in decisions],
        destructive_action_performed=False,
        notes=notes,
    )


def build_all_runtime_pruning_manifests(root: str | Path) -> Dict[str, Dict[str, object]]:
    return {
        profile: build_runtime_pruning_manifest(root, profile).to_dict()
        for profile in ("developer", "release", "audit")
    }

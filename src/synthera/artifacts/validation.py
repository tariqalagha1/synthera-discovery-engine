"""Artifact Validation — enforces 07_ARTIFACT_CONTRACTS.md common envelope."""
from __future__ import annotations
import hashlib
import json
from datetime import datetime
from typing import Any
from synthera.state.schema import ArtifactEnvelope


REQUIRED_ENVELOPE_FIELDS = [
    "artifact_id", "artifact_type", "schema_version", "workflow_id",
    "candidate_id", "producer_team", "producer_agent", "created_at",
    "input_artifact_ids", "engine_versions", "source_references",
    "confidence", "uncertainty", "limitations", "validation_status",
    "artifact_hash",
]

VALID_ARTIFACT_TYPES = {
    "intake_hypothesis", "normalized_context", "evidence_map",
    "traditional_evidence", "candidate_pool", "rwe_signals",
    "serendipity_signals", "graph_predictions", "mechanism_dossier",
    "molecular_safety_profile", "translational_readiness",
    "ranked_candidates", "quality_gate_report", "portfolio_decision",
    "scientific_review", "final_evidence_package",
    "audit_event", "registry_update",
}


def compute_hash(data: dict) -> str:
    """SHA-256 hash of JSON-serialized artifact data."""
    canonical = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def validate_envelope(artifact: dict) -> tuple[bool, list[str]]:
    """Validate artifact against common envelope contract (07). Returns (valid, errors)."""
    errors = []
    for field in REQUIRED_ENVELOPE_FIELDS:
        if field not in artifact:
            errors.append(f"Missing required field: {field}")

    if "artifact_type" in artifact:
        if artifact["artifact_type"] not in VALID_ARTIFACT_TYPES:
            errors.append(f"Invalid artifact_type: {artifact['artifact_type']}")

    # Rule: no artifact may omit uncertainty
    if artifact.get("uncertainty", "").strip() == "":
        errors.append("Artifact must include uncertainty")

    # Rule: no artifact may claim clinical efficacy from model output alone
    if artifact.get("confidence", 0) > 0.95 and not artifact.get("source_references"):
        errors.append("High confidence requires source references")

    return len(errors) == 0, errors


def create_envelope(
    artifact_type: str,
    workflow_id: str,
    candidate_id: str,
    producer_team: str,
    producer_agent: str,
    payload: dict[str, Any],
    confidence: float = 0.0,
    uncertainty: str = "",
    engine_versions: dict | None = None,
    source_references: list | None = None,
    input_artifact_ids: list | None = None,
) -> dict:
    """Create a validated artifact envelope (07)."""
    data = {
        "artifact_id": str(__import__("uuid").uuid4()),
        "artifact_type": artifact_type,
        "schema_version": "1.0",
        "workflow_id": workflow_id,
        "candidate_id": candidate_id,
        "producer_team": producer_team,
        "producer_agent": producer_agent,
        "created_at": datetime.utcnow().isoformat(),
        "input_artifact_ids": input_artifact_ids or [],
        "engine_versions": engine_versions or {},
        "source_references": source_references or [],
        "confidence": confidence,
        "uncertainty": uncertainty or "No uncertainty assessment provided",
        "limitations": [],
        "validation_status": "PENDING",
        **payload,
    }
    data["artifact_hash"] = compute_hash(data)
    valid, errors = validate_envelope(data)
    if not valid:
        raise ValueError(f"Artifact validation failed: {'; '.join(errors)}")
    data["validation_status"] = "VALIDATED"
    return data

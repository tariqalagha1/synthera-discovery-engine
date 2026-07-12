"""Synthera State Schema — Pydantic models per 04_DATA_SCHEMA.md."""
from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4
from pydantic import BaseModel, Field


# ── Lifecycle States (05) ──

class LifecycleStage(str, Enum):
    INTAKE = "INTAKE"
    NORMALIZATION = "NORMALIZATION"
    DISCOVERY = "DISCOVERY"
    EVIDENCE_REVIEW = "EVIDENCE_REVIEW"
    MECHANISM_VALIDATION = "MECHANISM_VALIDATION"
    EXPERIMENTAL_READINESS = "EXPERIMENTAL_READINESS"
    TRANSLATIONAL_REVIEW = "TRANSLATIONAL_REVIEW"
    RANKING = "RANKING"
    SCIENTIFIC_REVIEW = "SCIENTIFIC_REVIEW"
    GO = "GO"
    REVISE = "REVISE"
    HOLD = "HOLD"
    KILL = "KILL"
    COMPLETE = "COMPLETE"
    POST_MARKET_MONITORING = "POST_MARKET_MONITORING"


# ── Decisions (00) ──

class DecisionType(str, Enum):
    GO = "GO"
    REVISE = "REVISE"
    HOLD = "HOLD"
    KILL = "KILL"
    COMPLETE = "COMPLETE"
    ESCALATE = "ESCALATE"


# ── Failure Classes (10) ──

class FailureClass(str, Enum):
    DATA_INSUFFICIENT = "DATA_INSUFFICIENT"
    DATA_QUALITY_FAILURE = "DATA_QUALITY_FAILURE"
    SCHEMA_INVALID = "SCHEMA_INVALID"
    PROVENANCE_MISSING = "PROVENANCE_MISSING"
    MODEL_LOW_CONFIDENCE = "MODEL_LOW_CONFIDENCE"
    BIOLOGICAL_PLAUSIBILITY_FAILURE = "BIOLOGICAL_PLAUSIBILITY_FAILURE"
    SAFETY_REJECTION = "SAFETY_REJECTION"
    CROSS_ENGINE_CONFLICT = "CROSS_ENGINE_CONFLICT"
    CONTRADICTORY_EVIDENCE = "CONTRADICTORY_EVIDENCE"
    REPRODUCIBILITY_FAILURE = "REPRODUCIBILITY_FAILURE"
    EXECUTION_TIMEOUT = "EXECUTION_TIMEOUT"
    COST_LIMIT_EXCEEDED = "COST_LIMIT_EXCEEDED"
    POLICY_ABORT = "POLICY_ABORT"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"


# ── Quality Gates (06) ──

class GateResult(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"


# ── Core Entities (04) ──

class Drug(BaseModel):
    drug_id: str
    canonical_name: str
    synonyms: list[str] = Field(default_factory=list)
    approval_status: str = ""
    marketed_indications: list[str] = Field(default_factory=list)
    mechanism_summary: str = ""
    targets: list[str] = Field(default_factory=list)
    formulations: list[str] = Field(default_factory=list)
    routes: list[str] = Field(default_factory=list)
    known_safety_profile: str = ""
    source_references: list[str] = Field(default_factory=list)


class Disease(BaseModel):
    disease_id: str
    canonical_name: str
    synonyms: list[str] = Field(default_factory=list)
    ontology_ids: list[str] = Field(default_factory=list)
    phenotype_summary: str = ""
    pathways: list[str] = Field(default_factory=list)
    populations: list[str] = Field(default_factory=list)
    severity: str = ""
    unmet_need: str = ""


class Candidate(BaseModel):
    candidate_id: str = Field(default_factory=lambda: str(uuid4()))
    drug_id: str = ""
    disease_id: str = ""
    hypothesis_type: str = ""
    proposed_mechanism: str = ""
    population: str = ""
    dose_hypothesis: str = ""
    route_hypothesis: str = ""
    formulation_hypothesis: str = ""
    combination_hypothesis: str = ""
    lifecycle_state: LifecycleStage = LifecycleStage.INTAKE
    owner: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    version: int = 1


class Evidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: str(uuid4()))
    evidence_type: str = ""
    source_type: str = ""
    source_uri: str = ""
    citation: str = ""
    publication_date: str = ""
    population: str = ""
    intervention: str = ""
    comparator: str = ""
    outcome: str = ""
    support_direction: str = ""
    evidence_strength: str = ""
    quality_score: float = 0.0
    bias_flags: list[str] = Field(default_factory=list)
    provenance: str = ""
    extracted_by: str = ""
    verified_by: str = ""


class Mechanism(BaseModel):
    mechanism_id: str = Field(default_factory=lambda: str(uuid4()))
    targets: list[str] = Field(default_factory=list)
    pathways: list[str] = Field(default_factory=list)
    biological_processes: list[str] = Field(default_factory=list)
    disease_link: str = ""
    drug_link: str = ""
    confidence: float = 0.0
    supporting_evidence: list[str] = Field(default_factory=list)
    contradicting_evidence: list[str] = Field(default_factory=list)
    biomarkers: list[str] = Field(default_factory=list)


class SafetyFinding(BaseModel):
    finding_id: str = Field(default_factory=lambda: str(uuid4()))
    drug_id: str = ""
    population: str = ""
    organ_system: str = ""
    severity: str = ""
    reversibility: str = ""
    exposure_relation: str = ""
    source: str = ""
    confidence: float = 0.0
    regulatory_status: str = ""


class Decision(BaseModel):
    decision_id: str = Field(default_factory=lambda: str(uuid4()))
    candidate_id: str = ""
    decision_type: DecisionType = DecisionType.HOLD
    authority: str = ""
    reason: str = ""
    evidence_ids: list[str] = Field(default_factory=list)
    policy_ids: list[str] = Field(default_factory=list)
    previous_state: str = ""
    new_state: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ── Persistent Workflow State (04 §2) ──

class ScientificState(BaseModel):
    input_context: dict[str, Any] = Field(default_factory=dict)
    normalized_entities: dict[str, Any] = Field(default_factory=dict)
    literature_evidence: list[dict] = Field(default_factory=list)
    traditional_evidence: list[dict] = Field(default_factory=list)
    natural_product_evidence: list[dict] = Field(default_factory=list)
    rwe_evidence: list[dict] = Field(default_factory=list)
    serendipity_signals: list[dict] = Field(default_factory=list)
    candidate_pool: list[dict] = Field(default_factory=list)
    graph_predictions: list[dict] = Field(default_factory=list)
    mechanism_dossiers: list[dict] = Field(default_factory=list)
    molecular_safety_profiles: list[dict] = Field(default_factory=list)
    translational_assessments: list[dict] = Field(default_factory=list)
    negative_evidence: list[dict] = Field(default_factory=list)
    contradictions: list[dict] = Field(default_factory=list)
    rankings: list[dict] = Field(default_factory=list)
    reports: list[dict] = Field(default_factory=list)


class ControlState(BaseModel):
    workflow_id: str = Field(default_factory=lambda: str(uuid4()))
    stage: LifecycleStage = LifecycleStage.INTAKE
    strategy: str = ""
    retry_count: int = 0
    loop_count: int = 0
    execution_budget: float = 500.0
    cost_used: float = 0.0
    gate_results: dict[str, GateResult] = Field(default_factory=dict)
    stop_conditions: list[str] = Field(default_factory=list)
    hold_reasons: list[str] = Field(default_factory=list)
    escalation_status: str = ""
    route_history: list[str] = Field(default_factory=list)


class AuditState(BaseModel):
    events: list[dict] = Field(default_factory=list)
    model_versions: dict[str, str] = Field(default_factory=dict)
    engine_versions: dict[str, str] = Field(default_factory=dict)
    dataset_versions: dict[str, str] = Field(default_factory=dict)
    input_hashes: list[str] = Field(default_factory=list)
    artifact_hashes: list[str] = Field(default_factory=list)
    human_actions: list[dict] = Field(default_factory=list)
    checkpoint_ids: list[str] = Field(default_factory=list)
    policy_versions: dict[str, str] = Field(default_factory=dict)


class PortfolioState(BaseModel):
    priority: str = ""
    scientific_value: float = 0.0
    feasibility: float = 0.0
    safety_risk: float = 0.0
    commercial_relevance: float = 0.0
    resource_estimate: str = ""
    strategic_fit: str = ""
    dependencies: list[str] = Field(default_factory=list)
    portfolio_decision: str = ""


class RegistryState(BaseModel):
    discovery_entries: list[dict] = Field(default_factory=list)
    repurposing_entries: list[dict] = Field(default_factory=list)
    mechanism_entries: list[dict] = Field(default_factory=list)
    negative_evidence_entries: list[dict] = Field(default_factory=list)
    failure_entries: list[dict] = Field(default_factory=list)
    contradiction_entries: list[dict] = Field(default_factory=list)
    reproducibility_entries: list[dict] = Field(default_factory=list)
    population_signal_entries: list[dict] = Field(default_factory=list)


class WorkflowState(BaseModel):
    """Top-level persistent state object (04 §2)."""
    scientific_state: ScientificState = Field(default_factory=ScientificState)
    control_state: ControlState = Field(default_factory=ControlState)
    audit_state: AuditState = Field(default_factory=AuditState)
    portfolio_state: PortfolioState = Field(default_factory=PortfolioState)
    registry_state: RegistryState = Field(default_factory=RegistryState)


# ── Artifact Common Envelope (07) ──

class ArtifactEnvelope(BaseModel):
    artifact_id: str = Field(default_factory=lambda: str(uuid4()))
    artifact_type: str
    schema_version: str = "1.0"
    workflow_id: str = ""
    candidate_id: str = ""
    producer_team: str = ""
    producer_agent: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    input_artifact_ids: list[str] = Field(default_factory=list)
    engine_versions: dict[str, str] = Field(default_factory=dict)
    source_references: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    uncertainty: str = ""
    limitations: list[str] = Field(default_factory=list)
    validation_status: str = "PENDING"
    artifact_hash: str = ""

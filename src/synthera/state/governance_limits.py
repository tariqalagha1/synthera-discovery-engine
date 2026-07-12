"""Governance Limits — quantified per 15_GOVERNANCE_LIMITS.md."""
from dataclasses import dataclass, field


@dataclass
class GovernanceLimits:
    # Workflow limits (15 §2)
    max_workflow_loops: int = 5           # WL-01
    max_retries_per_node: int = 3          # WL-02
    max_retries_per_workflow: int = 15     # WL-03
    max_workflow_runtime_hours: int = 24   # WL-04
    max_workflow_cost_usd: float = 500.0   # WL-05
    max_concurrent_evaluations: int = 10   # WL-06

    # Revision limits (15 §3)
    max_revisions_per_strategy: int = 2    # RL-01
    max_revisions_per_candidate: int = 10  # RL-02
    max_hold_duration_days: int = 30       # RL-03
    max_unresolved_contradictions: int = 3 # RL-04

    # Evidence limits (15 §4)
    evidence_age_limits: dict = field(default_factory=lambda: {
        "RCT": 10, "OBSERVATIONAL": 7, "RWE": 5,
        "MOLECULAR": 5, "IN_SILICO": 3, "PRECLINICAL": 10,
        "SYSTEMATIC_REVIEW": 5, "TRADITIONAL": None, "ETHNOPHARMACOLOGY": None,
    })
    min_evidence_diversity_sources: int = 3       # EL-02
    min_evidence_diversity_classes: int = 2        # EL-02
    min_provenance_coverage: float = 1.0           # EL-03
    min_reproducibility_score: float = 0.70        # EL-04
    min_confidence_threshold: float = 0.60         # EL-05

    # Artifact limits (15 §5)
    max_artifact_size_mb: int = 10    # AL-01
    max_state_size_mb: int = 50       # AL-02
    max_checkpoint_count: int = 5     # AL-03
    max_audit_event_size_kb: int = 10 # AL-04

    # Human governance (15 §6)
    human_review_sla_hours: int = 72    # HL-01
    escalation_timeout_hours: int = 24  # HL-02
    publication_timeout_hours: int = 120 # HL-03

    # Resource limits (15 §7)
    max_cpu_vcpu: int = 8       # RS-01
    max_memory_gb: int = 32     # RS-02
    max_queue_depth: int = 20   # RS-03
    monthly_budget_usd: float = 5000.0  # RS-05


# Singleton
LIMITS = GovernanceLimits()

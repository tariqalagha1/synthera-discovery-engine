"""Synthera Supervisor and Governance Layer — MISSION-M6.

The management layer: supervisors monitor, evaluate, intervene, and
escalate during mission execution without performing scientific work.

Supervisor hierarchy: L1 Specialist → L2 Domain → L3 Mission → L4 Governance.
12 quality gates, 5 governance principles, policy-driven enforcement.

Principle: The supervisor protects the organization.
"""

from .supervision_types import (
    SupervisorLevel, SupervisionDecision, DecisionConfidence,
    QualityGate, GateResult, GateEvaluation, GateReport,
    GovernancePrinciple, GovernanceRule,
    ArtifactReview, SupervisorDecision, InterventionRecord,
    SupervisionReport,
    GovernancePolicy, Supervisor,
    GATE_FAILURE_ACTIONS,
)
from .quality_gate_enforcer import QualityGateEnforcer
from .supervision_modules import (
    ArtifactReviewer, PolicyEngine, EscalationManager,
    SpecialistSupervisor, DomainSupervisor,
    MissionSupervisor, GovernanceSupervisor,
)
from .supervision_service import SupervisionService

__all__ = [
    # Types
    "SupervisorLevel", "SupervisionDecision", "DecisionConfidence",
    "QualityGate", "GateResult", "GateEvaluation", "GateReport",
    "GovernancePrinciple", "GovernanceRule",
    "ArtifactReview", "SupervisorDecision", "InterventionRecord",
    "SupervisionReport", "GovernancePolicy", "Supervisor",
    "GATE_FAILURE_ACTIONS",
    # Components
    "QualityGateEnforcer",
    "ArtifactReviewer", "PolicyEngine", "EscalationManager",
    "SpecialistSupervisor", "DomainSupervisor",
    "MissionSupervisor", "GovernanceSupervisor",
    # Service
    "SupervisionService",
]

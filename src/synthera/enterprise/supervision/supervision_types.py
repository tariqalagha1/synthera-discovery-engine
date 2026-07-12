"""Supervision Types — supervisor hierarchy, quality gates, policies, decisions.

Management layer of Synthera: supervisors monitor, evaluate, intervene,
and escalate during mission execution without performing scientific work.

Policy-driven decisions, replaceable rule engines, versioned governance
contracts, event-driven interventions, additive policy evolution.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


# ── Supervisor Levels ──

class SupervisorLevel(str, Enum):
    L1_SPECIALIST = "L1_SPECIALIST"
    L2_DOMAIN = "L2_DOMAIN"
    L3_MISSION = "L3_MISSION"
    L4_GOVERNANCE = "L4_GOVERNANCE"


# ── Decision Types ──

class SupervisionDecision(str, Enum):
    GO = "GO"
    HOLD = "HOLD"
    REVISE = "REVISE"
    ESCALATE = "ESCALATE"
    TERMINATE = "TERMINATE"


class DecisionConfidence(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


# ── Quality Gates (QG-01 through QG-12) ──

class QualityGate(str, Enum):
    QG01_INTAKE = "QG-01 Intake Completeness"
    QG02_NORMALIZATION = "QG-02 Normalization"
    QG03_PROVENANCE = "QG-03 Provenance"
    QG04_EVIDENCE_DIVERSITY = "QG-04 Evidence Diversity"
    QG05_NEGATIVE_EVIDENCE = "QG-05 Negative Evidence"
    QG06_BIOLOGICAL_PLAUSIBILITY = "QG-06 Biological Plausibility"
    QG07_CROSS_ENGINE = "QG-07 Cross-Engine Consistency"
    QG08_SAFETY = "QG-08 Safety"
    QG09_REPRODUCIBILITY = "QG-09 Reproducibility"
    QG10_TRANSLATIONAL = "QG-10 Translational Feasibility"
    QG11_HUMAN_APPROVAL = "QG-11 Human Scientific Approval"
    QG12_PUBLICATION = "QG-12 Publication Readiness"


class GateResult(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    PENDING = "PENDING"


# ── Gate Failure Actions ──

GATE_FAILURE_ACTIONS: dict[str, SupervisionDecision] = {
    "correctable_contract": SupervisionDecision.REVISE,
    "missing_external_evidence": SupervisionDecision.HOLD,
    "irreproducible_result": SupervisionDecision.REVISE,
    "non_mitigable_safety": SupervisionDecision.TERMINATE,
    "high_value_conflict": SupervisionDecision.ESCALATE,
    "provenance_missing": SupervisionDecision.REVISE,
    "diversity_insufficient": SupervisionDecision.REVISE,
    "negative_evidence_missing": SupervisionDecision.REVISE,
}


# ── Governance Rules ──

class GovernancePrinciple(str, Enum):
    SCIENTIFIC_INTEGRITY = "SCIENTIFIC_INTEGRITY"
    EXECUTION_CONTROL = "EXECUTION_CONTROL"
    HUMAN_OVERSIGHT = "HUMAN_OVERSIGHT"
    PORTFOLIO_GOVERNANCE = "PORTFOLIO_GOVERNANCE"
    CULTURAL_ETHICS = "CULTURAL_ETHICS"


@dataclass
class GovernanceRule:
    """A single enforceable governance rule."""
    rule_id: str = field(default_factory=lambda: str(uuid4()))
    principle: GovernancePrinciple = GovernancePrinciple.SCIENTIFIC_INTEGRITY
    rule_text: str = ""
    violation_action: SupervisionDecision = SupervisionDecision.HOLD
    auto_enforce: bool = True
    version: str = "1.0.0"

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "principle": self.principle.value,
            "rule_text": self.rule_text,
            "violation_action": self.violation_action.value,
            "auto_enforce": self.auto_enforce,
            "version": self.version,
        }


# ── Quality Gate Evaluation ──

@dataclass
class GateEvaluation:
    """Result of evaluating a single quality gate."""
    evaluation_id: str = field(default_factory=lambda: str(uuid4()))
    gate: QualityGate = QualityGate.QG03_PROVENANCE
    result: GateResult = GateResult.PENDING
    reason: str = ""
    evidence: dict = field(default_factory=dict)
    evaluated_by: SupervisorLevel = SupervisorLevel.L1_SPECIALIST
    evaluated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def passed(self) -> bool:
        return self.result == GateResult.PASS

    def to_dict(self) -> dict:
        return {
            "evaluation_id": self.evaluation_id,
            "gate": self.gate.value,
            "result": self.result.value,
            "reason": self.reason,
            "evidence": self.evidence,
            "evaluated_by": self.evaluated_by.value,
            "evaluated_at": self.evaluated_at,
        }


@dataclass
class GateReport:
    """Complete quality gate evaluation report."""
    report_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    package_id: str = ""
    evaluations: list[GateEvaluation] = field(default_factory=list)
    passed_count: int = 0
    failed_count: int = 0
    overall_decision: SupervisionDecision = SupervisionDecision.GO
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute_summary(self) -> None:
        self.passed_count = sum(1 for e in self.evaluations if e.passed())
        self.failed_count = len(self.evaluations) - self.passed_count

        if self.failed_count == 0:
            self.overall_decision = SupervisionDecision.GO
        elif any("TERMINATE" in e.reason or "KILL" in e.reason
                 for e in self.evaluations if not e.passed()):
            self.overall_decision = SupervisionDecision.TERMINATE
        elif any("ESCALATE" in e.reason for e in self.evaluations if not e.passed()):
            self.overall_decision = SupervisionDecision.ESCALATE
        elif any("HOLD" in e.reason for e in self.evaluations if not e.passed()):
            self.overall_decision = SupervisionDecision.HOLD
        else:
            self.overall_decision = SupervisionDecision.REVISE

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "mission_id": self.mission_id,
            "package_id": self.package_id,
            "evaluations": [e.to_dict() for e in self.evaluations],
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "overall_decision": self.overall_decision.value,
            "generated_at": self.generated_at,
        }


# ── Artifact Review ──

@dataclass
class ArtifactReview:
    """Review of a single artifact."""
    review_id: str = field(default_factory=lambda: str(uuid4()))
    artifact_name: str = ""
    has_provenance: bool = False
    provenance_complete: bool = False
    has_contradictions: bool = False
    contradictions_preserved: bool = False
    has_uncertainty: bool = False
    uncertainty_quantified: bool = False
    evidence_classes_present: list[str] = field(default_factory=list)
    quality_score: float = 0.0
    decision: SupervisionDecision = SupervisionDecision.GO
    issues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "review_id": self.review_id,
            "artifact_name": self.artifact_name,
            "has_provenance": self.has_provenance,
            "provenance_complete": self.provenance_complete,
            "has_contradictions": self.has_contradictions,
            "contradictions_preserved": self.contradictions_preserved,
            "has_uncertainty": self.has_uncertainty,
            "uncertainty_quantified": self.uncertainty_quantified,
            "evidence_classes_present": self.evidence_classes_present,
            "quality_score": self.quality_score,
            "decision": self.decision.value,
            "issues": self.issues,
        }


# ── Supervisor Decisions ──

@dataclass
class SupervisorDecision:
    """A decision made by a supervisor."""
    decision_id: str = field(default_factory=lambda: str(uuid4()))
    supervisor_level: SupervisorLevel = SupervisorLevel.L1_SPECIALIST
    decision: SupervisionDecision = SupervisionDecision.GO
    reason: str = ""
    confidence: DecisionConfidence = DecisionConfidence.HIGH
    policy_references: list[str] = field(default_factory=list)
    gate_references: list[str] = field(default_factory=list)
    made_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    escalation_target: SupervisorLevel | None = None

    def to_dict(self) -> dict:
        return {
            "decision_id": self.decision_id,
            "supervisor_level": self.supervisor_level.value,
            "decision": self.decision.value,
            "reason": self.reason,
            "confidence": self.confidence.value,
            "policy_references": self.policy_references,
            "gate_references": self.gate_references,
            "escalation_target": self.escalation_target.value if self.escalation_target else None,
            "made_at": self.made_at,
        }


# ── Policy Interface ──

class GovernancePolicy(ABC):
    """Abstract policy — pluggable governance rules.

    New policies are added by implementing this interface.
    No supervision framework modification required.
    """

    @property
    @abstractmethod
    def policy_id(self) -> str:
        ...

    @property
    @abstractmethod
    def version(self) -> str:
        ...

    @abstractmethod
    def evaluate(self, context: dict[str, Any]) -> tuple[bool, str]:
        """Evaluate the policy against execution context.

        Returns:
            (passed, reason) — True if policy is satisfied
        """
        ...


# ── Supervisor Base ──

class Supervisor(ABC):
    """Abstract supervisor — monitors and governs execution.

    Supervisors observe execution events and make decisions.
    They do NOT perform scientific work.
    """

    @property
    @abstractmethod
    def level(self) -> SupervisorLevel:
        ...

    @abstractmethod
    def evaluate(self, context: dict[str, Any]) -> SupervisorDecision:
        """Evaluate the execution context and make a decision."""
        ...

    @abstractmethod
    def intervene(self, decision: SupervisorDecision) -> dict[str, Any]:
        """Execute an intervention based on a decision."""
        ...


# ── Intervention Record ──

@dataclass
class InterventionRecord:
    """Record of a supervisor intervention."""
    intervention_id: str = field(default_factory=lambda: str(uuid4()))
    decision: SupervisorDecision = field(default_factory=SupervisorDecision)
    action_taken: str = ""
    affected_packages: list[str] = field(default_factory=list)
    resulted_in_change: bool = False
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "intervention_id": self.intervention_id,
            "decision": self.decision.to_dict(),
            "action_taken": self.action_taken,
            "affected_packages": self.affected_packages,
            "resulted_in_change": self.resulted_in_change,
            "timestamp": self.timestamp,
        }


# ── Supervision Report ──

@dataclass
class SupervisionReport:
    """Complete supervision report for a mission or package."""
    report_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    package_id: str = ""
    gate_report: GateReport | None = None
    artifact_reviews: list[ArtifactReview] = field(default_factory=list)
    decisions: list[SupervisorDecision] = field(default_factory=list)
    interventions: list[InterventionRecord] = field(default_factory=list)
    governance_violations: int = 0
    escalation_count: int = 0
    final_decision: SupervisionDecision = SupervisionDecision.GO
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute_provenance(self) -> str:
        content = (
            f"{self.report_id}{self.mission_id}"
            f"{len(self.decisions)}{self.governance_violations}"
            f"{self.final_decision.value}{self.generated_at}"
        )
        return hashlib.sha256(content.encode()).hexdigest()

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "mission_id": self.mission_id,
            "package_id": self.package_id,
            "gate_report": self.gate_report.to_dict() if self.gate_report else None,
            "artifact_reviews": [r.to_dict() for r in self.artifact_reviews],
            "decisions": [d.to_dict() for d in self.decisions],
            "interventions": [i.to_dict() for i in self.interventions],
            "governance_violations": self.governance_violations,
            "escalation_count": self.escalation_count,
            "final_decision": self.final_decision.value,
            "generated_at": self.generated_at,
            "provenance_hash": self.compute_provenance(),
        }

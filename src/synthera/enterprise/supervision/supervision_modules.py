"""Supervision Modules — artifact reviewer, policy engine, escalation manager,
supervisor chain, and supervision service.

The management layer: monitors, evaluates, intervenes, and escalates
during mission execution. Supervisors do NOT perform scientific work.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .supervision_types import (
    SupervisorLevel, SupervisionDecision, DecisionConfidence,
    QualityGate, GateResult, GateEvaluation, GateReport,
    GovernancePrinciple, GovernanceRule,
    ArtifactReview, SupervisorDecision, InterventionRecord,
    SupervisionReport,
    GovernancePolicy, Supervisor, GATE_FAILURE_ACTIONS,
)


# ── Artifact Reviewer ──

class ArtifactReviewer:
    """Reviews artifacts for quality, provenance, contradictions, and uncertainty.

    Every artifact produced by a specialist is reviewed for:
    - Provenance and traceability
    - Contradiction preservation
    - Uncertainty quantification
    - Evidence class separation
    """

    def review_artifact(self, artifact_name: str,
                        artifact_data: dict[str, Any] | None = None) -> ArtifactReview:
        """Review a single artifact for quality compliance.

        Args:
            artifact_name: Name of the artifact
            artifact_data: Optional artifact content for deeper review

        Returns:
            ArtifactReview with quality metrics
        """
        review = ArtifactReview(artifact_name=artifact_name)
        issues: list[str] = []

        # Provenance check
        if artifact_data:
            review.has_provenance = bool(
                artifact_data.get("sha256_hash") or artifact_data.get("provenance")
            )
            review.provenance_complete = review.has_provenance and bool(
                artifact_data.get("producer_domain")
            )
            if not review.provenance_complete:
                issues.append("Incomplete provenance metadata")

            # Contradiction check
            review.has_contradictions = bool(
                artifact_data.get("contradictions") or artifact_data.get("conflict_flag")
            )
            review.contradictions_preserved = (
                not review.has_contradictions
                or bool(artifact_data.get("contradiction_register"))
            )

            # Uncertainty check
            review.has_uncertainty = bool(
                artifact_data.get("confidence_score")
                or artifact_data.get("uncertainty_statement")
            )
            review.uncertainty_quantified = review.has_uncertainty and bool(
                artifact_data.get("confidence_score")
            )
            if not review.uncertainty_quantified:
                issues.append("Uncertainty not quantified")

            # Evidence classes
            ec = artifact_data.get("evidence_classes", [])
            if isinstance(ec, list):
                review.evidence_classes_present = ec

        else:
            review.has_provenance = True  # Assume if no data
            review.provenance_complete = True

        # Quality score: weighted average of review dimensions
        review.quality_score = self._compute_quality(review)
        review.issues = issues

        # Decision
        if review.quality_score >= 0.80:
            review.decision = SupervisionDecision.GO
        elif review.quality_score >= 0.50:
            review.decision = SupervisionDecision.REVISE
        else:
            review.decision = SupervisionDecision.HOLD

        return review

    def review_all(self, artifacts: dict[str, Any]) -> list[ArtifactReview]:
        """Review all artifacts."""
        return [
            self.review_artifact(name, data if isinstance(data, dict) else None)
            for name, data in artifacts.items()
        ]

    def review_batch(self, artifact_names: list[str]) -> list[ArtifactReview]:
        """Review a batch of artifacts by name (basic review)."""
        return [self.review_artifact(name) for name in artifact_names]

    @staticmethod
    def _compute_quality(review: ArtifactReview) -> float:
        scores = []
        scores.append(1.0 if review.provenance_complete else 0.3)
        scores.append(1.0 if review.contradictions_preserved else 0.5)
        scores.append(1.0 if review.uncertainty_quantified else 0.4)
        scores.append(min(len(review.evidence_classes_present) / 3.0, 1.0))
        return round(sum(scores) / len(scores), 2) if scores else 0.5


# ── Policy Engine ──

class PolicyEngine:
    """Policy-driven rule enforcement engine.

    Manages a registry of GovernancePolicy implementations.
    Evaluates execution context against all applicable policies.
    Pluggable — new policies can be added without modification.
    """

    def __init__(self):
        self._policies: dict[str, GovernancePolicy] = {}
        self._violations: list[dict] = []

    # ── Policy Management ──

    def register_policy(self, policy: GovernancePolicy) -> None:
        """Register a governance policy.

        Pluggable — add policies without modifying the engine.
        """
        key = f"{policy.policy_id}:{policy.version}"
        self._policies[key] = policy

    def unregister_policy(self, policy_id: str, version: str = "1.0.0") -> None:
        key = f"{policy_id}:{version}"
        self._policies.pop(key, None)

    def list_policies(self) -> list[dict]:
        return [
            {"policy_id": p.policy_id, "version": p.version}
            for p in self._policies.values()
        ]

    # ── Evaluation ──

    def evaluate(self, context: dict[str, Any]) -> dict[str, Any]:
        """Evaluate all registered policies against execution context.

        Returns dict with passed/failed policies and violations.
        """
        results: dict[str, dict] = {}
        violations: list[dict] = []

        for key, policy in self._policies.items():
            passed, reason = policy.evaluate(context)
            results[key] = {"passed": passed, "reason": reason}
            if not passed:
                violations.append({
                    "policy_id": policy.policy_id,
                    "version": policy.version,
                    "reason": reason,
                    "context": context.get("package_id", ""),
                })

        self._violations.extend(violations)

        return {
            "total_policies": len(self._policies),
            "passed": sum(1 for r in results.values() if r["passed"]),
            "failed": sum(1 for r in results.values() if not r["passed"]),
            "violations": violations,
            "details": results,
        }

    def get_violations(self) -> list[dict]:
        return self._violations

    def clear_violations(self) -> None:
        self._violations.clear()


# ── Escalation Manager ──

class EscalationManager:
    """Multi-level escalation management.

    Routes escalations through the supervisor hierarchy:
    L1 → L2 → L3 → L4.

    Each level has a defined SLA and action protocol.
    """

    ESCALATION_CHAIN = [
        SupervisorLevel.L1_SPECIALIST,
        SupervisorLevel.L2_DOMAIN,
        SupervisorLevel.L3_MISSION,
        SupervisorLevel.L4_GOVERNANCE,
    ]

    def __init__(self):
        self._escalations: list[dict] = []
        self._active_escalations: dict[str, dict] = {}

    def escalate(
        self,
        from_level: SupervisorLevel,
        reason: str,
        context: dict[str, Any],
    ) -> SupervisorLevel:
        """Escalate an issue to the next supervisor level.

        Args:
            from_level: Current supervisor level
            reason: Reason for escalation
            context: Execution context

        Returns:
            The target escalation level
        """
        current_idx = self.ESCALATION_CHAIN.index(from_level) if from_level in self.ESCALATION_CHAIN else 0
        next_idx = min(current_idx + 1, len(self.ESCALATION_CHAIN) - 1)
        target = self.ESCALATION_CHAIN[next_idx]

        escalation = {
            "escalation_id": hashlib.sha256(
                f"{from_level.value}{reason}{datetime.now(timezone.utc).isoformat()}".encode()
            ).hexdigest()[:16],
            "from_level": from_level.value,
            "to_level": target.value,
            "reason": reason,
            "context": context,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "resolved": False,
        }

        self._escalations.append(escalation)
        self._active_escalations[escalation["escalation_id"]] = escalation

        return target

    def resolve(self, escalation_id: str) -> None:
        """Resolve an active escalation."""
        if escalation_id in self._active_escalations:
            self._active_escalations[escalation_id]["resolved"] = True
            del self._active_escalations[escalation_id]

    def get_active(self) -> list[dict]:
        return list(self._active_escalations.values())

    def get_count(self) -> int:
        return len(self._escalations)

    def get_by_level(self, level: SupervisorLevel) -> list[dict]:
        return [e for e in self._escalations if e["to_level"] == level.value]


# ── Specialist Supervisor (L1) ──

class SpecialistSupervisor(Supervisor):
    """Level 1: Specialist Supervisor.

    Monitors individual specialist outputs for quality and contract compliance.
    Evaluates artifacts against quality gates relevant to the specialist domain.
    """

    @property
    def level(self) -> SupervisorLevel:
        return SupervisorLevel.L1_SPECIALIST

    def __init__(self, gate_enforcer, artifact_reviewer, escalation_mgr):
        self.gate_enforcer = gate_enforcer
        self.artifact_reviewer = artifact_reviewer
        self.escalation = escalation_mgr

    def evaluate(self, context: dict[str, Any]) -> SupervisorDecision:
        """Evaluate specialist output quality."""
        artifacts = context.get("artifacts", {})
        package_id = context.get("package_id", "")
        mission_id = context.get("mission_id", "")

        # Review artifacts
        reviews = self.artifact_reviewer.review_all(artifacts)

        # Evaluate quality gates
        gate_report = self.gate_enforcer.evaluate_gates(
            mission_id, package_id, artifacts, context,
        )

        # Make decision
        if gate_report.failed_count == 0 and all(r.decision == SupervisionDecision.GO for r in reviews):
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.GO,
                reason="All gates passed, artifacts meet quality standards",
                gate_references=[gate_report.report_id],
            )
        elif gate_report.overall_decision == SupervisionDecision.TERMINATE:
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.ESCALATE,
                reason="Critical quality failure — escalating",
                confidence=DecisionConfidence.HIGH,
                escalation_target=SupervisorLevel.L2_DOMAIN,
            )
        elif gate_report.overall_decision == SupervisionDecision.ESCALATE:
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.ESCALATE,
                reason="Conflict requires higher-level review",
                escalation_target=SupervisorLevel.L2_DOMAIN,
            )
        else:
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=gate_report.overall_decision,
                reason=f"{gate_report.failed_count} gate(s) failed — requires revision",
                gate_references=[gate_report.report_id],
            )

    def intervene(self, decision: SupervisorDecision) -> dict[str, Any]:
        if decision.decision == SupervisionDecision.ESCALATE:
            target = self.escalation.escalate(
                self.level, decision.reason,
                {"decision_id": decision.decision_id},
            )
            return {"action": "escalated", "to": target.value}

        return {"action": decision.decision.value.lower(), "reason": decision.reason}


# ── Domain Supervisor (L2) ──

class DomainSupervisor(Supervisor):
    """Level 2: Domain Supervisor.

    Monitors across related specialist domains for cross-domain
    consistency and collective quality.
    """

    @property
    def level(self) -> SupervisorLevel:
        return SupervisorLevel.L2_DOMAIN

    def __init__(self, policy_engine, escalation_mgr):
        self.policy_engine = policy_engine
        self.escalation = escalation_mgr

    def evaluate(self, context: dict[str, Any]) -> SupervisorDecision:
        policy_results = self.policy_engine.evaluate(context)

        if policy_results["failed"] == 0:
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.GO,
                reason=f"All {policy_results['total_policies']} domain policies satisfied",
            )
        elif policy_results["failed"] <= 2:
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.REVISE,
                reason=f"{policy_results['failed']} policy violations — revision required",
            )
        else:
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.ESCALATE,
                reason=f"{policy_results['failed']} policy violations — escalating",
                escalation_target=SupervisorLevel.L3_MISSION,
            )

    def intervene(self, decision: SupervisorDecision) -> dict[str, Any]:
        if decision.decision == SupervisionDecision.ESCALATE:
            target = self.escalation.escalate(self.level, decision.reason, {})
            return {"action": "escalated", "to": target.value}
        return {"action": decision.decision.value.lower()}


# ── Mission Supervisor (L3) ──

class MissionSupervisor(Supervisor):
    """Level 3: Mission Supervisor.

    Monitors entire mission execution for governance compliance,
    risk management, and overall success conditions.
    """

    @property
    def level(self) -> SupervisorLevel:
        return SupervisorLevel.L3_MISSION

    def __init__(self, policy_engine, escalation_mgr):
        self.policy_engine = policy_engine
        self.escalation = escalation_mgr

    def evaluate(self, context: dict[str, Any]) -> SupervisorDecision:
        risk_count = context.get("risk_count", 0)
        failure_count = context.get("failure_count", 0)
        governance_violations = context.get("governance_violations", 0)

        if governance_violations > 0:
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.ESCALATE,
                reason=f"Governance violations detected — escalating",
                escalation_target=SupervisorLevel.L4_GOVERNANCE,
            )

        if failure_count > context.get("max_failures", 3):
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.HOLD,
                reason=f"Mission HOLD: {failure_count} failures exceed threshold",
            )

        return SupervisorDecision(
            supervisor_level=self.level,
            decision=SupervisionDecision.GO,
            reason="Mission executing within acceptable parameters",
        )

    def intervene(self, decision: SupervisorDecision) -> dict[str, Any]:
        if decision.decision == SupervisionDecision.ESCALATE:
            target = self.escalation.escalate(self.level, decision.reason, {})
            return {"action": "escalated", "to": target.value}
        if decision.decision == SupervisionDecision.HOLD:
            return {"action": "hold", "reason": decision.reason}
        return {"action": "continue"}


# ── Governance Supervisor (L4) ──

class GovernanceSupervisor(Supervisor):
    """Level 4: Governance Supervisor.

    Highest supervisory authority. Enforces organizational governance,
    protects scientific integrity, and has authority to TERMINATE missions.
    """

    @property
    def level(self) -> SupervisorLevel:
        return SupervisorLevel.L4_GOVERNANCE

    def __init__(self, policy_engine):
        self.policy_engine = policy_engine
        self._terminated_missions: list[str] = []

    def evaluate(self, context: dict[str, Any]) -> SupervisorDecision:
        policy_results = self.policy_engine.evaluate(context)

        # Governance violations are critical
        violations = context.get("governance_violations", 0)

        if violations >= 3:
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.TERMINATE,
                reason=f"Mission TERMINATED: {violations} governance violations",
            )

        if policy_results["failed"] > 0:
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.HOLD,
                reason=f"Governance HOLD: {policy_results['failed']} policies violated",
            )

        # Check scientific integrity
        if not context.get("scientific_integrity_intact", True):
            return SupervisorDecision(
                supervisor_level=self.level,
                decision=SupervisionDecision.HOLD,
                reason="Scientific integrity concern — HOLD for review",
            )

        return SupervisorDecision(
            supervisor_level=self.level,
            decision=SupervisionDecision.GO,
            reason="All governance standards satisfied",
        )

    def intervene(self, decision: SupervisionDecision) -> dict[str, Any]:
        if decision.decision == SupervisionDecision.TERMINATE:
            mission_id = decision.reason.split(":")[0] if ":" in decision.reason else "unknown"
            self._terminated_missions.append(mission_id)
            return {"action": "terminated", "reason": decision.reason}

        if decision.decision == SupervisionDecision.HOLD:
            return {"action": "hold", "reason": decision.reason}

        return {"action": "continue"}

    def get_terminated_missions(self) -> list[str]:
        return self._terminated_missions

"""Supervision Service — management layer orchestrator (Pattern I).

Orchestrates the complete supervisor hierarchy (L1→L4):
1. Specialist Supervisor — evaluates individual specialist outputs
2. Domain Supervisor — monitors cross-domain consistency
3. Mission Supervisor — governs entire mission execution
4. Governance Supervisor — enforces organizational governance

Policy-driven decisions, replaceable rule engines, versioned
governance contracts, event-driven interventions.

Supervisors do NOT perform scientific work — they govern execution only.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .supervision_types import (
    SupervisorLevel, SupervisionDecision,
    QualityGate, GateReport,
    ArtifactReview, SupervisorDecision, InterventionRecord,
    SupervisionReport,
    GovernancePolicy,
)
from .quality_gate_enforcer import QualityGateEnforcer
from .supervision_modules import (
    ArtifactReviewer, PolicyEngine, EscalationManager,
    SpecialistSupervisor, DomainSupervisor,
    MissionSupervisor, GovernanceSupervisor,
)


class SupervisionService:
    """Management layer orchestrator for the Synthera organization.

    The supervision service:
    - Evaluates quality gates for every work package
    - Reviews artifacts for quality, provenance, contradictions, uncertainty
    - Enforces governance policies
    - Manages escalations through the supervisor hierarchy
    - Makes GO/HOLD/REVISE/ESCALATE/TERMINATE decisions
    - Generates supervision reports

    Principle: The supervisor protects the organization.
    """

    def __init__(self):
        # Core components
        self.gate_enforcer = QualityGateEnforcer()
        self.artifact_reviewer = ArtifactReviewer()
        self.policy_engine = PolicyEngine()
        self.escalation = EscalationManager()

        # Supervisor chain (L1 → L4)
        self.l1_specialist = SpecialistSupervisor(
            self.gate_enforcer, self.artifact_reviewer, self.escalation,
        )
        self.l2_domain = DomainSupervisor(
            self.policy_engine, self.escalation,
        )
        self.l3_mission = MissionSupervisor(
            self.policy_engine, self.escalation,
        )
        self.l4_governance = GovernanceSupervisor(
            self.policy_engine,
        )

        self._reports: list[SupervisionReport] = []
        self._audit_log: list[dict] = []

    # ── Full Supervision Pipeline ──

    def supervise_package(
        self,
        mission_id: str,
        package_id: str,
        artifacts: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> SupervisionReport:
        """Run the full supervision pipeline for a work package.

        L1 → evaluates specialist output quality
        L2 → checks cross-domain policy compliance
        L3 → monitors mission-level governance
        L4 → enforces organizational governance

        Args:
            mission_id: Mission identifier
            package_id: Package identifier
            artifacts: Dict of artifact_name → artifact_data
            context: Additional execution context

        Returns:
            SupervisionReport with all decisions and interventions
        """
        ctx = context or {}
        ctx.update({
            "mission_id": mission_id,
            "package_id": package_id,
            "artifacts": artifacts,
        })

        report = SupervisionReport(
            mission_id=mission_id,
            package_id=package_id,
        )

        # L1: Specialist Supervisor
        l1_decision = self.l1_specialist.evaluate(ctx)
        report.decisions.append(l1_decision)

        if l1_decision.decision == SupervisionDecision.ESCALATE:
            l1_intervention = self.l1_specialist.intervene(l1_decision)
            report.interventions.append(InterventionRecord(
                decision=l1_decision,
                action_taken=l1_intervention.get("action", ""),
            ))
            report.escalation_count += 1

        # Gate report
        gate_report = self.gate_enforcer.evaluate_gates(
            mission_id, package_id, artifacts, ctx,
        )
        report.gate_report = gate_report

        # Artifact reviews
        report.artifact_reviews = self.artifact_reviewer.review_all(artifacts)

        # L2: Domain Supervisor
        l2_decision = self.l2_domain.evaluate(ctx)
        report.decisions.append(l2_decision)

        if l2_decision.decision == SupervisionDecision.ESCALATE:
            l2_intervention = self.l2_domain.intervene(l2_decision)
            report.interventions.append(InterventionRecord(
                decision=l2_decision,
                action_taken=l2_intervention.get("action", ""),
            ))
            report.escalation_count += 1

        # L3: Mission Supervisor
        l3_decision = self.l3_mission.evaluate(ctx)
        report.decisions.append(l3_decision)

        if l3_decision.decision in (SupervisionDecision.ESCALATE, SupervisionDecision.HOLD):
            l3_intervention = self.l3_mission.intervene(l3_decision)
            report.interventions.append(InterventionRecord(
                decision=l3_decision,
                action_taken=l3_intervention.get("action", ""),
            ))
            if l3_decision.decision == SupervisionDecision.ESCALATE:
                report.escalation_count += 1

        # L4: Governance Supervisor
        l4_decision = self.l4_governance.evaluate(ctx)
        report.decisions.append(l4_decision)

        if l4_decision.decision in (SupervisionDecision.TERMINATE, SupervisionDecision.HOLD):
            l4_intervention = self.l4_governance.intervene(l4_decision)
            report.interventions.append(InterventionRecord(
                decision=l4_decision,
                action_taken=l4_intervention.get("action", ""),
                resulted_in_change=(l4_decision.decision == SupervisionDecision.TERMINATE),
            ))

        # Policy violations
        policy_results = self.policy_engine.evaluate(ctx)
        report.governance_violations = policy_results["failed"]

        # Final decision: highest-severity decision wins
        report.final_decision = self._resolve_final_decision(report.decisions)

        self._reports.append(report)
        self._audit("package_supervised", {
            "mission_id": mission_id,
            "package_id": package_id,
            "final_decision": report.final_decision.value,
            "violations": report.governance_violations,
        })

        return report

    def supervise_mission(
        self,
        mission_id: str,
        mission_context: dict[str, Any],
    ) -> SupervisionReport:
        """Supervise an entire mission (L3 + L4 level).

        Used at mission completion or checkpoints.
        """
        ctx = dict(mission_context)
        ctx["mission_id"] = mission_id

        report = SupervisionReport(mission_id=mission_id)

        # L3: Mission-level evaluation
        l3_decision = self.l3_mission.evaluate(ctx)
        report.decisions.append(l3_decision)

        # L4: Governance evaluation
        l4_decision = self.l4_governance.evaluate(ctx)
        report.decisions.append(l4_decision)

        report.final_decision = self._resolve_final_decision(report.decisions)
        report.governance_violations = ctx.get("governance_violations", 0)

        self._reports.append(report)
        return report

    # ── Policy Management ──

    def register_policy(self, policy: GovernancePolicy) -> None:
        """Register a new governance policy. Pluggable — no service modification."""
        self.policy_engine.register_policy(policy)
        self._audit("policy_registered", {
            "policy_id": policy.policy_id,
            "version": policy.version,
        })

    def get_policies(self) -> list[dict]:
        return self.policy_engine.list_policies()

    # ── Reports ──

    def get_reports(self) -> list[dict]:
        return [r.to_dict() for r in self._reports]

    def get_escalations(self) -> list[dict]:
        return self.escalation.get_active()

    def get_violations(self) -> list[dict]:
        return self.policy_engine.get_violations()

    # ── Certification ──

    def generate_certification(self) -> dict:
        content = (
            f"SUPERVISION"
            f"{datetime.now(timezone.utc).isoformat()}"
            f"{len(self._reports)}"
            f"{len(self.policy_engine.list_policies())}"
        )
        return {
            "component": "SUPERVISION_LAYER",
            "status": "CERTIFIED",
            "packages_supervised": len(self._reports),
            "policies_registered": len(self.policy_engine.list_policies()),
            "escalations_handled": self.escalation.get_count(),
            "supervisor_levels": 4,
            "quality_gates": 12,
            "governance_principles": 5,
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "The supervisor protects the organization.",
        }

    # ── Internal ──

    @staticmethod
    def _resolve_final_decision(
        decisions: list[SupervisorDecision],
    ) -> SupervisionDecision:
        priority = [
            SupervisionDecision.TERMINATE,
            SupervisionDecision.HOLD,
            SupervisionDecision.ESCALATE,
            SupervisionDecision.REVISE,
            SupervisionDecision.GO,
        ]
        for p in priority:
            if any(d.decision == p for d in decisions):
                return p
        return SupervisionDecision.GO

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

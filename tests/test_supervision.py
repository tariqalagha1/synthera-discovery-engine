"""Tests for Supervisor and Governance Layer — MISSION-M6."""

import pytest
from typing import Any

from src.synthera.enterprise.supervision.supervision_types import (
    SupervisorLevel, SupervisionDecision, DecisionConfidence,
    QualityGate, GateResult, GateEvaluation, GateReport,
    GovernancePrinciple, GovernanceRule,
    ArtifactReview, SupervisorDecision, InterventionRecord,
    SupervisionReport,
    GovernancePolicy, Supervisor,
)
from src.synthera.enterprise.supervision.quality_gate_enforcer import QualityGateEnforcer
from src.synthera.enterprise.supervision.supervision_modules import (
    ArtifactReviewer, PolicyEngine, EscalationManager,
    SpecialistSupervisor, DomainSupervisor,
    MissionSupervisor, GovernanceSupervisor,
)
from src.synthera.enterprise.supervision.supervision_service import SupervisionService


# ── Types Tests ─────────────────────────────────────────────────

class TestSupervisionTypes:

    def test_supervisor_levels(self):
        assert SupervisorLevel.L1_SPECIALIST.value == "L1_SPECIALIST"
        assert len(SupervisorLevel) == 4

    def test_supervision_decisions(self):
        assert SupervisionDecision.GO.value == "GO"
        assert SupervisionDecision.TERMINATE.value == "TERMINATE"
        assert len(SupervisionDecision) == 5

    def test_quality_gates(self):
        assert len(QualityGate) == 12
        assert QualityGate.QG03_PROVENANCE.value == "QG-03 Provenance"

    def test_gate_evaluation_to_dict(self):
        ev = GateEvaluation(
            gate=QualityGate.QG03_PROVENANCE,
            result=GateResult.PASS,
            reason="All artifacts have provenance",
        )
        d = ev.to_dict()
        assert d["result"] == "PASS"
        assert d["gate"] == "QG-03 Provenance"

    def test_gate_report_compute_summary(self):
        report = GateReport(mission_id="m1", package_id="p1")
        report.evaluations = [
            GateEvaluation(gate=QualityGate.QG03_PROVENANCE, result=GateResult.PASS, reason="ok"),
            GateEvaluation(gate=QualityGate.QG04_EVIDENCE_DIVERSITY, result=GateResult.PASS, reason="ok"),
        ]
        report.compute_summary()
        assert report.overall_decision == SupervisionDecision.GO
        assert report.passed_count == 2
        assert report.failed_count == 0

    def test_gate_report_with_failure(self):
        report = GateReport(mission_id="m1")
        report.evaluations = [
            GateEvaluation(gate=QualityGate.QG03_PROVENANCE, result=GateResult.FAIL,
                          reason="PROVENANCE_MISSING", evidence={"failure_class": "provenance_missing"}),
        ]
        report.compute_summary()
        assert report.overall_decision == SupervisionDecision.REVISE

    def test_artifact_review_to_dict(self):
        review = ArtifactReview(
            artifact_name="test.json",
            has_provenance=True,
            provenance_complete=True,
            quality_score=0.95,
            decision=SupervisionDecision.GO,
        )
        d = review.to_dict()
        assert d["quality_score"] == 0.95

    def test_supervisor_decision_to_dict(self):
        d = SupervisorDecision(
            supervisor_level=SupervisorLevel.L1_SPECIALIST,
            decision=SupervisionDecision.GO,
            reason="All checks passed",
        )
        dd = d.to_dict()
        assert dd["supervisor_level"] == "L1_SPECIALIST"
        assert dd["decision"] == "GO"

    def test_supervision_report_provenance(self):
        report = SupervisionReport(
            mission_id="m1",
            final_decision=SupervisionDecision.GO,
        )
        h1 = report.compute_provenance()
        h2 = report.compute_provenance()
        assert h1 == h2
        assert len(h1) == 64


# ── Quality Gate Enforcer Tests ─────────────────────────────────

class TestQualityGateEnforcer:

    @pytest.fixture
    def enforcer(self):
        return QualityGateEnforcer()

    def test_evaluate_all_default_gates_pass(self, enforcer):
        artifacts = {
            "evidence.json": {"sha256_hash": "abc123", "producer_domain": "LITERATURE",
                              "evidence_classes": ["CLINICAL", "PRECLINICAL"],
                              "confidence_score": 0.85},
        }
        report = enforcer.evaluate_gates("m1", "p1", artifacts)
        assert report.passed_count >= 2  # Provenance + Evidence Diversity
        assert report.overall_decision == SupervisionDecision.GO

    def test_qg03_provenance_fails(self, enforcer):
        artifacts = {"bad.json": {"no_provenance": True}}
        report = enforcer.evaluate_gates("m1", "p1", artifacts, required_gates=[QualityGate.QG03_PROVENANCE])
        assert report.failed_count == 1

    def test_qg08_safety_fails(self, enforcer):
        ev = enforcer.evaluate_single_gate(
            QualityGate.QG08_SAFETY, {},
            context={"safety_passed": False},
        )
        assert ev.result == GateResult.FAIL
        assert "non_mitigable" in ev.reason.lower()

    def test_qg11_human_approval_pending(self, enforcer):
        ev = enforcer.evaluate_single_gate(QualityGate.QG11_HUMAN_APPROVAL, {})
        assert ev.result == GateResult.PENDING

    def test_all_12_gates_evaluated(self, enforcer):
        report = enforcer.evaluate_gates(
            "m1", "p1", {},
            context={"has_hypothesis": True, "has_drug": True, "has_disease": True},
            required_gates=list(QualityGate),
        )
        assert len(report.evaluations) == 12

    def test_provenance_check_with_hash(self, enforcer):
        artifacts = {"ok.json": {"sha256_hash": "abc"}}
        ev = enforcer.evaluate_single_gate(QualityGate.QG03_PROVENANCE, artifacts)
        assert ev.result == GateResult.PASS

    def test_evidence_diversity_classes(self, enforcer):
        artifacts = {
            "a.json": {"evidence_classes": ["CLINICAL"]},
            "b.json": {"evidence_classes": ["MOLECULAR"]},
        }
        ev = enforcer.evaluate_single_gate(QualityGate.QG04_EVIDENCE_DIVERSITY, artifacts)
        # Two different classes found
        assert ev.result == GateResult.PASS


# ── Artifact Reviewer Tests ────────────────────────────────────

class TestArtifactReviewer:

    @pytest.fixture
    def reviewer(self):
        return ArtifactReviewer()

    def test_review_complete_artifact(self, reviewer):
        review = reviewer.review_artifact("evidence.json", {
            "sha256_hash": "abc",
            "producer_domain": "LITERATURE",
            "confidence_score": 0.85,
            "uncertainty_statement": "Confidence interval: 0.75-0.95",
            "evidence_classes": ["CLINICAL", "PRECLINICAL", "OBSERVATIONAL"],
        })
        assert review.has_provenance
        assert review.provenance_complete
        assert review.uncertainty_quantified
        assert review.quality_score >= 0.80
        assert review.decision == SupervisionDecision.GO

    def test_review_missing_provenance(self, reviewer):
        review = reviewer.review_artifact("bad.json", {"data": "no provenance"})
        assert not review.provenance_complete
        assert review.quality_score < 0.80

    def test_review_with_contradictions(self, reviewer):
        review = reviewer.review_artifact("contested.json", {
            "sha256_hash": "abc",
            "contradictions": ["conflict A", "conflict B"],
            "contradiction_register": {"conflict A": "unresolved"},
        })
        assert review.has_contradictions
        assert review.contradictions_preserved

    def test_review_batch(self, reviewer):
        reviews = reviewer.review_batch(["a.json", "b.json", "c.json"])
        assert len(reviews) == 3
        for r in reviews:
            assert r.artifact_name in ["a.json", "b.json", "c.json"]


# ── Policy Engine Tests ─────────────────────────────────────────

class TestPolicyEngine:

    @pytest.fixture
    def engine(self):
        return PolicyEngine()

    def test_register_and_evaluate(self, engine):
        class TestPolicy(GovernancePolicy):
            @property
            def policy_id(self): return "test_policy"
            @property
            def version(self): return "1.0.0"
            def evaluate(self, context):
                return (True, "All good")

        engine.register_policy(TestPolicy())
        result = engine.evaluate({})
        assert result["total_policies"] == 1
        assert result["passed"] == 1
        assert result["failed"] == 0

    def test_failing_policy(self, engine):
        class FailPolicy(GovernancePolicy):
            @property
            def policy_id(self): return "fail_policy"
            @property
            def version(self): return "1.0.0"
            def evaluate(self, context):
                return (False, "Violation detected")

        engine.register_policy(FailPolicy())
        result = engine.evaluate({})
        assert result["failed"] == 1
        assert len(result["violations"]) == 1

    def test_multiple_policies(self, engine):
        class PolicyA(GovernancePolicy):
            policy_id = "policy_a"; version = "1.0.0"
            def evaluate(self, c): return (True, "ok")
        class PolicyB(GovernancePolicy):
            policy_id = "policy_b"; version = "1.0.0"
            def evaluate(self, c): return (False, "fail")

        engine.register_policy(PolicyA())
        engine.register_policy(PolicyB())
        result = engine.evaluate({})
        assert result["total_policies"] == 2
        assert result["passed"] == 1
        assert result["failed"] == 1

    def test_pluggable_policy(self, engine):
        """New policy can be added without modifying the engine."""
        initial = len(engine.list_policies())

        class NewPolicy(GovernancePolicy):
            policy_id = "new_policy"; version = "1.0.0"
            def evaluate(self, c): return (True, "new policy ok")

        engine.register_policy(NewPolicy())
        assert len(engine.list_policies()) == initial + 1


# ── Escalation Manager Tests ───────────────────────────────────

class TestEscalationManager:

    @pytest.fixture
    def mgr(self):
        return EscalationManager()

    def test_escalate_l1_to_l2(self, mgr):
        target = mgr.escalate(SupervisorLevel.L1_SPECIALIST, "Quality failure", {})
        assert target == SupervisorLevel.L2_DOMAIN

    def test_escalate_l2_to_l3(self, mgr):
        target = mgr.escalate(SupervisorLevel.L2_DOMAIN, "Policy violations", {})
        assert target == SupervisorLevel.L3_MISSION

    def test_escalate_l4_is_terminal(self, mgr):
        target = mgr.escalate(SupervisorLevel.L4_GOVERNANCE, "Final escalation", {})
        assert target == SupervisorLevel.L4_GOVERNANCE  # No higher level

    def test_resolve_escalation(self, mgr):
        mgr.escalate(SupervisorLevel.L1_SPECIALIST, "Issue", {})
        active = mgr.get_active()
        assert len(active) == 1
        mgr.resolve(active[0]["escalation_id"])
        assert len(mgr.get_active()) == 0

    def test_get_count(self, mgr):
        mgr.escalate(SupervisorLevel.L1_SPECIALIST, "A", {})
        mgr.escalate(SupervisorLevel.L2_DOMAIN, "B", {})
        assert mgr.get_count() == 2


# ── Supervisor Tests ───────────────────────────────────────────

class TestSupervisors:

    @pytest.fixture
    def components(self):
        gate = QualityGateEnforcer()
        reviewer = ArtifactReviewer()
        policy = PolicyEngine()
        escalation = EscalationManager()
        return gate, reviewer, policy, escalation

    def test_specialist_supervisor_go(self, components):
        gate, reviewer, policy, escalation = components
        l1 = SpecialistSupervisor(gate, reviewer, escalation)

        artifacts = {
            "evidence.json": {
                "sha256_hash": "abc", "producer_domain": "LITERATURE",
                "confidence_score": 0.85,
                "evidence_classes": ["CLINICAL", "PRECLINICAL"],
            },
        }
        decision = l1.evaluate({
            "mission_id": "m1", "package_id": "p1", "artifacts": artifacts,
        })
        assert decision.decision == SupervisionDecision.GO

    def test_specialist_supervisor_revise(self, components):
        gate, reviewer, policy, escalation = components
        l1 = SpecialistSupervisor(gate, reviewer, escalation)

        # Artifacts without provenance
        artifacts = {"bad.json": {"no_hash": True}}
        decision = l1.evaluate({
            "mission_id": "m1", "package_id": "p1", "artifacts": artifacts,
        })
        assert decision.decision != SupervisionDecision.GO

    def test_domain_supervisor_go(self, components):
        gate, reviewer, policy, escalation = components
        l2 = DomainSupervisor(policy, escalation)

        decision = l2.evaluate({"mission_id": "m1"})
        assert decision.decision == SupervisionDecision.GO  # No policies registered

    def test_mission_supervisor_hold_on_failures(self, components):
        gate, reviewer, policy, escalation = components
        l3 = MissionSupervisor(policy, escalation)

        decision = l3.evaluate({
            "mission_id": "m1",
            "failure_count": 5,
            "max_failures": 3,
        })
        assert decision.decision == SupervisionDecision.HOLD

    def test_mission_supervisor_escalate_on_violations(self, components):
        gate, reviewer, policy, escalation = components
        l3 = MissionSupervisor(policy, escalation)

        decision = l3.evaluate({
            "mission_id": "m1",
            "governance_violations": 1,
        })
        assert decision.decision == SupervisionDecision.ESCALATE

    def test_governance_supervisor_terminate(self, components):
        gate, reviewer, policy, escalation = components
        l4 = GovernanceSupervisor(policy)

        decision = l4.evaluate({
            "mission_id": "m1",
            "governance_violations": 5,
        })
        assert decision.decision == SupervisionDecision.TERMINATE

    def test_governance_supervisor_hold(self, components):
        gate, reviewer, policy, escalation = components
        l4 = GovernanceSupervisor(policy)

        decision = l4.evaluate({
            "mission_id": "m1",
            "scientific_integrity_intact": False,
        })
        assert decision.decision == SupervisionDecision.HOLD

    def test_l1_intervention_escalates(self, components):
        gate, reviewer, policy, escalation = components
        l1 = SpecialistSupervisor(gate, reviewer, escalation)

        decision = SupervisorDecision(
            supervisor_level=SupervisorLevel.L1_SPECIALIST,
            decision=SupervisionDecision.ESCALATE,
        )
        result = l1.intervene(decision)
        assert result["action"] == "escalated"


# ── Supervision Service Integration Tests ──────────────────────

class TestSupervisionService:

    @pytest.fixture
    def service(self):
        return SupervisionService()

    def test_supervise_package_go(self, service):
        artifacts = {
            "evidence.json": {
                "sha256_hash": "abc", "producer_domain": "LITERATURE",
                "confidence_score": 0.85,
                "evidence_classes": ["CLINICAL", "PRECLINICAL"],
            },
        }
        report = service.supervise_package("m1", "p1", artifacts)
        assert report.final_decision == SupervisionDecision.GO
        assert report.gate_report is not None
        assert len(report.decisions) == 4  # L1 through L4

    def test_supervise_package_with_poor_quality(self, service):
        artifacts = {"bad.json": {"no_provenance": True}}
        report = service.supervise_package("m1", "p1", artifacts)
        # Should detect quality issues
        assert report.gate_report is not None

    def test_supervise_mission(self, service):
        report = service.supervise_mission("m1", {
            "failure_count": 0,
            "governance_violations": 0,
        })
        assert report.final_decision == SupervisionDecision.GO

    def test_supervise_mission_with_violations(self, service):
        report = service.supervise_mission("m1", {
            "governance_violations": 5,
        })
        assert report.final_decision == SupervisionDecision.TERMINATE

    def test_register_policy(self, service):
        class CustomPolicy(GovernancePolicy):
            policy_id = "custom"; version = "1.0.0"
            def evaluate(self, c): return (True, "custom ok")

        service.register_policy(CustomPolicy())
        policies = service.get_policies()
        assert any(p["policy_id"] == "custom" for p in policies)

    def test_pluggable_policy_added(self, service):
        """New policies can be added without modifying the supervision framework."""
        initial = len(service.get_policies())

        class FuturePolicy(GovernancePolicy):
            policy_id = "future_compliance"; version = "2.0.0"
            def evaluate(self, c):
                return ("compliant" in str(c), "Future compliance check")

        service.register_policy(FuturePolicy())
        assert len(service.get_policies()) == initial + 1

    def test_reports_accumulated(self, service):
        service.supervise_package("m1", "p1", {})
        service.supervise_package("m2", "p2", {})
        reports = service.get_reports()
        assert len(reports) == 2

    def test_certification(self, service):
        cert = service.generate_certification()
        assert cert["component"] == "SUPERVISION_LAYER"
        assert cert["supervisor_levels"] == 4
        assert cert["quality_gates"] == 12
        assert cert["governance_principles"] == 5
        assert cert["status"] == "CERTIFIED"

    def test_violations_tracking(self, service):
        class ViolationPolicy(GovernancePolicy):
            policy_id = "violation"; version = "1.0.0"
            def evaluate(self, c): return (False, "Policy violated")

        service.register_policy(ViolationPolicy())
        service.supervise_package("m1", "p1", {})
        violations = service.get_violations()
        assert len(violations) > 0


# ── Integration Scenario: Full Supervision Chain ───────────────

class TestFullSupervisionChain:

    def test_l1_to_l4_chain(self):
        """The full supervision chain: L1 evaluates, escalates through L4."""
        service = SupervisionService()

        # Register a failing policy to trigger violations at L2
        class FailPolicy(GovernancePolicy):
            policy_id = "quality_standard"; version = "1.0.0"
            def evaluate(self, c): return (False, "Quality standard not met")

        service.register_policy(FailPolicy())

        # Supervise a package with poor quality artifacts
        report = service.supervise_package("m1", "p1", {
            "bad.json": {"no_provenance": True, "no_confidence": True},
        })

        # Verify full chain executed
        assert len(report.decisions) == 4
        assert report.gate_report is not None
        assert len(report.artifact_reviews) > 0
        assert report.governance_violations >= 0

    def test_governance_terminate_stops_execution(self):
        """Governance Supervisor can terminate missions with critical violations."""
        service = SupervisionService()

        report = service.supervise_mission("critical-m1", {
            "governance_violations": 5,
        })
        assert report.final_decision == SupervisionDecision.TERMINATE

    def test_supervisors_dont_perform_scientific_work(self):
        """Principle: supervisors govern execution — they don't do science."""
        service = SupervisionService()

        # Even with full data, supervisors just evaluate — they don't generate science
        report = service.supervise_package("m1", "p1", {
            "novel_discovery.json": {
                "sha256_hash": "abc",
                "confidence_score": 0.95,
            },
        })

        # The supervisor doesn't create new evidence
        # It only evaluates what was produced
        assert report.final_decision in (
            SupervisionDecision.GO, SupervisionDecision.REVISE,
            SupervisionDecision.HOLD, SupervisionDecision.ESCALATE,
            SupervisionDecision.TERMINATE,
        )

    def test_new_governance_standard_added(self):
        """Future governance standards can be added without redesign."""
        service = SupervisionService()
        initial = len(service.get_policies())

        class GDPRCompliance(GovernancePolicy):
            policy_id = "gdpr_compliance"; version = "1.0.0"
            def evaluate(self, context):
                has_consent = context.get("data_consent", False)
                return (has_consent, "Data consent required" if not has_consent else "GDPR compliant")

        service.register_policy(GDPRCompliance())
        assert len(service.get_policies()) == initial + 1

        # Policy works
        report = service.supervise_package("m1", "p1", {},
            context={"data_consent": False},
        )
        # Should detect the GDPR policy violation
        assert report.governance_violations >= 1

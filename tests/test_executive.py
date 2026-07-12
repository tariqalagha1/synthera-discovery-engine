"""Tests for Executive and Portfolio Layer — MISSION-M8."""

import pytest

from src.synthera.enterprise.executive.executive_types import (
    ExecutiveDecision, StrategicObjective, ResourceType, PortfolioHealth,
    PortfolioItem, ResourcePool, ApprovalDecision,
    PortfolioReport, StrategicPlan,
)
from src.synthera.enterprise.executive.executive_modules import (
    ValueRiskModel, StrategicWeightModel,
    PortfolioManager, ResourceAllocator,
    MissionApprovalBoard, StrategicPlanner, ExecutiveDashboard,
)
from src.synthera.enterprise.executive.executive_service import ExecutiveService


# ── Types Tests ─────────────────────────────────────────────────

class TestExecutiveTypes:

    def test_executive_decisions(self):
        assert len(ExecutiveDecision) == 6
        assert ExecutiveDecision.APPROVE.value == "APPROVE"

    def test_portfolio_item_composite_score(self):
        item = PortfolioItem(
            title="Test Mission",
            strategic_alignment=80.0,
            scientific_value=75.0,
            commercial_value=60.0,
            risk_score=30.0,
        )
        score = item.composite_score()
        assert 50 < score < 100

    def test_resource_pool_allocate_release(self):
        pool = ResourcePool(
            total_compute_units=100,
            total_budget_usd=100000.0,
        )
        reqs = {"compute": 20, "budget_usd": 10000.0}
        assert pool.can_allocate(reqs)
        assert pool.allocate(reqs)
        assert pool.allocated_compute == 20
        assert pool.allocated_budget_usd == 10000.0

        pool.release(reqs)
        assert pool.allocated_compute == 0
        assert pool.allocated_budget_usd == 0

    def test_resource_pool_cannot_overallocate(self):
        pool = ResourcePool(total_compute_units=10)
        reqs = {"compute": 100}  # More than total
        assert not pool.can_allocate(reqs)
        assert not pool.allocate(reqs)

    def test_resource_pool_utilization(self):
        pool = ResourcePool(total_compute_units=100)
        pool.allocate({"compute": 50})
        assert pool.utilization_pct() > 0

    def test_approval_decision_to_dict(self):
        ad = ApprovalDecision(
            mission_id="m1",
            decision=ExecutiveDecision.APPROVE,
            rationale="Strong strategic alignment",
        )
        d = ad.to_dict()
        assert d["decision"] == "APPROVE"

    def test_strategic_plan_provenance(self):
        plan = StrategicPlan()
        h1 = plan.compute_provenance()
        h2 = plan.compute_provenance()
        assert h1 == h2
        assert len(h1) == 64

    def test_portfolio_report_to_dict(self):
        report = PortfolioReport(
            total_items=5,
            portfolio_health=PortfolioHealth.HEALTHY,
        )
        d = report.to_dict()
        assert d["total_items"] == 5
        assert d["portfolio_health"] == "HEALTHY"


# ── Prioritization Model Tests ─────────────────────────────────

class TestPrioritizationModels:

    @pytest.fixture
    def items(self):
        return [
            PortfolioItem(title="A", strategic_alignment=90, scientific_value=80,
                         commercial_value=70, risk_score=20),
            PortfolioItem(title="B", strategic_alignment=50, scientific_value=60,
                         commercial_value=40, risk_score=50),
            PortfolioItem(title="C", strategic_alignment=95, scientific_value=90,
                         commercial_value=85, risk_score=10),
        ]

    def test_value_risk_ranking(self, items):
        model = ValueRiskModel()
        ranked = model.rank(items, {})
        assert ranked[0].title == "C"  # Highest value, lowest risk

    def test_strategic_weight_ranking(self, items):
        model = StrategicWeightModel()
        ranked = model.rank(items, {})
        assert ranked[0].title == "C"  # Highest strategic alignment


# ── Portfolio Manager Tests ────────────────────────────────────

class TestPortfolioManager:

    @pytest.fixture
    def pm(self):
        return PortfolioManager()

    def test_add_and_list(self, pm):
        pm.add_item(PortfolioItem(title="Mission 1"))
        pm.add_item(PortfolioItem(title="Mission 2"))
        assert len(pm.list_items()) == 2

    def test_rank_portfolio(self, pm):
        pm.add_item(PortfolioItem(title="A", strategic_alignment=90, scientific_value=80,
                                   commercial_value=70, risk_score=20))
        pm.add_item(PortfolioItem(title="B", strategic_alignment=50, scientific_value=60,
                                   commercial_value=40, risk_score=50))
        ranked = pm.rank()
        assert ranked[0]["title"] == "A"

    def test_health_healthy(self, pm):
        pm.add_item(PortfolioItem(title="A", status="APPROVED", risk_score=20))
        assert pm.assess_health() == PortfolioHealth.HEALTHY

    def test_health_overloaded(self, pm):
        for i in range(25):
            pm.add_item(PortfolioItem(title=f"Item {i}", status="APPROVED"))
        assert pm.assess_health() == PortfolioHealth.OVERLOADED

    def test_health_at_risk(self, pm):
        pm.add_item(PortfolioItem(title="A", risk_score=80))
        pm.add_item(PortfolioItem(title="B", risk_score=70))
        assert pm.assess_health() == PortfolioHealth.AT_RISK

    def test_generate_report(self, pm):
        pm.add_item(PortfolioItem(title="A", mission_class="DRUG_REPURPOSING", status="APPROVED"))
        pm.add_item(PortfolioItem(title="B", mission_class="MECHANISM_DISCOVERY", status="PROPOSED"))
        report = pm.generate_report()
        assert report.total_items == 2
        assert len(report.recommendations) >= 1

    def test_top_n(self, pm):
        for i in range(10):
            pm.add_item(PortfolioItem(title=f"Item {i}", strategic_alignment=50 + i))
        top = pm.top_n(3)
        assert len(top) == 3


# ── Resource Allocator Tests ───────────────────────────────────

class TestResourceAllocator:

    @pytest.fixture
    def ra(self):
        return ResourceAllocator()

    def test_allocate_success(self, ra):
        reqs = {"compute": 10, "budget_usd": 5000.0}
        assert ra.allocate("m1", reqs)
        assert ra.get_utilization() > 0

    def test_allocate_failure_no_capacity(self, ra):
        reqs = {"compute": 9999}
        assert not ra.allocate("m1", reqs)

    def test_release(self, ra):
        reqs = {"compute": 10}
        ra.allocate("m1", reqs)
        assert ra.release("m1")
        assert ra.get_utilization() == 0.0


# ── Mission Approval Board Tests ───────────────────────────────

class TestMissionApprovalBoard:

    @pytest.fixture
    def board(self):
        pm = PortfolioManager()
        ra = ResourceAllocator(ResourcePool(total_budget_usd=500000.0))
        return MissionApprovalBoard(pm, ra)

    def test_approve_strong_item(self, board):
        item = PortfolioItem(
            mission_id="m1", title="Strong Proposal",
            strategic_alignment=85, scientific_value=80,
            commercial_value=75, risk_score=20,
            resource_requirements={"compute": 5, "budget_usd": 10000},
        )
        decision = board.evaluate_proposal(item)
        assert decision.decision == ExecutiveDecision.APPROVE

    def test_defer_risky_item(self, board):
        item = PortfolioItem(
            mission_id="m2", title="Risky Proposal",
            strategic_alignment=30, scientific_value=40,
            commercial_value=20, risk_score=80,
        )
        decision = board.evaluate_proposal(item)
        assert decision.decision in (ExecutiveDecision.REJECT, ExecutiveDecision.DEFER)

    def test_reject_by_committee(self, board):
        item = PortfolioItem(mission_id="m3", title="Rejected")
        decision = board.evaluate_proposal(item, committee_recommendation="REJECT")
        assert decision.decision == ExecutiveDecision.REJECT

    def test_approve_mission_fast_track(self, board):
        item = PortfolioItem(mission_id="m4", title="Fast Track")
        decision = board.approve_mission(item)
        assert decision.decision == ExecutiveDecision.APPROVE


# ── Strategic Planner Tests ────────────────────────────────────

class TestStrategicPlanner:

    @pytest.fixture
    def sp(self):
        return StrategicPlanner()

    def test_create_plan(self, sp):
        plan = sp.create_plan()
        assert len(plan.objectives) == 3
        assert len(plan.provenance_hash) == 64

    def test_align_portfolio(self, sp):
        plan = sp.create_plan()
        pm = PortfolioManager()
        pm.add_item(PortfolioItem(strategic_alignment=80))
        pm.add_item(PortfolioItem(strategic_alignment=30))
        coverage = sp.align_portfolio(plan, pm)
        assert len(coverage) > 0

    def test_capacity_planning(self, sp):
        plan = sp.create_plan()
        pm = PortfolioManager()
        result = sp.capacity_planning(plan, pm)
        assert result["available_slots"] == 5  # max_concurrent=5, active=0


# ── Executive Dashboard Tests ──────────────────────────────────

class TestExecutiveDashboard:

    @pytest.fixture
    def dashboard(self):
        pm = PortfolioManager()
        pm.add_item(PortfolioItem(title="A", status="APPROVED"))
        pm.add_item(PortfolioItem(title="B", status="EXECUTING"))
        ra = ResourceAllocator()
        ra.allocate("m1", {"compute": 10})
        return ExecutiveDashboard(pm, ra)

    def test_generate_dashboard(self, dashboard):
        d = dashboard.generate_dashboard()
        assert "portfolio" in d
        assert "resources" in d
        assert "summary" in d

    def test_quick_status(self, dashboard):
        status = dashboard.quick_status()
        assert "portfolio_health" in status


# ── Executive Service Integration Tests ────────────────────────

class TestExecutiveService:

    @pytest.fixture
    def service(self):
        return ExecutiveService()

    def test_add_and_rank(self, service):
        service.add_to_portfolio(PortfolioItem(
            mission_id="m1", title="Mission A",
            strategic_alignment=90, scientific_value=85,
            commercial_value=75, risk_score=15,
        ))
        service.add_to_portfolio(PortfolioItem(
            mission_id="m2", title="Mission B",
            strategic_alignment=50, scientific_value=60,
            commercial_value=40, risk_score=50,
        ))
        ranked = service.rank_portfolio()
        assert ranked[0]["title"] == "Mission A"

    def test_evaluate_and_approve(self, service):
        item = PortfolioItem(
            mission_id="m1", title="Strong Mission",
            strategic_alignment=85, scientific_value=80,
            commercial_value=75, risk_score=20,
            resource_requirements={"compute": 5, "budget_usd": 10000},
        )
        decision = service.evaluate_mission(item)
        assert decision.decision == ExecutiveDecision.APPROVE

    def test_evaluate_and_defer(self, service):
        item = PortfolioItem(
            mission_id="m2", title="Weak Mission",
            strategic_alignment=25, scientific_value=30,
            commercial_value=20, risk_score=85,
            resource_requirements={"compute": 500, "budget_usd": 500000},
        )
        decision = service.evaluate_mission(item)
        assert decision.decision in (ExecutiveDecision.REJECT, ExecutiveDecision.DEFER)

    def test_resource_management(self, service):
        assert service.allocate_resources("m1", {"compute": 10, "budget_usd": 5000})
        status = service.get_resource_status()
        assert status["utilization_pct"] > 0

    def test_dashboard(self, service):
        service.add_to_portfolio(PortfolioItem(title="A"))
        dash = service.get_dashboard()
        assert dash is not None

    def test_capacity_planning(self, service):
        plan = service.get_capacity_plan()
        assert "available_slots" in plan

    def test_pluggable_model(self, service):
        # Can swap prioritization model
        service.model = StrategicWeightModel()
        service.portfolio.model = service.model
        ranked = service.rank_portfolio()
        assert isinstance(ranked, list)

    def test_certification(self, service):
        service.add_to_portfolio(PortfolioItem(title="Test"))
        cert = service.generate_certification()
        assert cert["component"] == "EXECUTIVE_LAYER"
        assert cert["principle"] == "Executives decide what the organization should pursue."
        assert cert["portfolio_items"] >= 1


# ── Integration: Full Executive Workflow ──────────────────────

class TestFullExecutiveWorkflow:

    def test_proposal_to_approved_mission(self):
        """Full executive workflow: propose → evaluate → approve → allocate."""
        service = ExecutiveService()

        # Propose mission
        item = PortfolioItem(
            mission_id="wf-1",
            title="Drug Repurposing: Metformin for Cancer",
            mission_class="DRUG_REPURPOSING",
            strategic_alignment=90,
            scientific_value=85,
            commercial_value=80,
            risk_score=15,
            resource_requirements={"compute": 10, "specialist_hours": 40, "budget_usd": 25000},
        )

        # Add to portfolio
        service.add_to_portfolio(item)

        # Evaluate
        decision = service.evaluate_mission(item, "APPROVE")
        assert decision.decision == ExecutiveDecision.APPROVE

        # Resources allocated
        alloc = service.resources.get_allocation(item.mission_id)
        assert alloc is not None

        # Dashboard reflects new item
        dash = service.get_dashboard()
        assert dash["portfolio"]["total_items"] == 1

    def test_portfolio_overload_protection(self):
        """Executive layer prevents portfolio overload."""
        service = ExecutiveService()

        # Fill up portfolio
        for i in range(6):
            item = PortfolioItem(
                mission_id=f"m{i}",
                title=f"Mission {i}",
                strategic_alignment=80,
                scientific_value=70,
                commercial_value=60,
                risk_score=20,
                resource_requirements={"compute": 5},
            )
            service.add_to_portfolio(item)
            service.evaluate_mission(item)

        # Check capacity
        plan = service.get_capacity_plan()
        assert plan["currently_active"] >= 5
        assert plan["recommendation"] == "At capacity — defer new missions until slots open"

    def test_executives_dont_execute_work(self):
        """Principle: executives govern direction — they don't execute."""
        service = ExecutiveService()
        # The executive service has no scientific reasoning, no workflow execution
        # It only manages portfolio, resources, and approvals
        dash = service.get_dashboard()
        assert "portfolio" in dash  # It reports on work, doesn't do it

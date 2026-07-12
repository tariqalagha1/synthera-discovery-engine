"""Executive Modules — portfolio manager, resource allocator, approval board,
strategic planner, executive dashboard.

The leadership layer: determines which work should exist, not how
it is performed. Portfolio management, resource allocation, strategic
prioritization, and organizational visibility.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from .executive_types import (
    ExecutiveDecision, StrategicObjective, ResourceType, PortfolioHealth,
    PortfolioItem, ResourcePool, ApprovalDecision,
    PortfolioReport, StrategicPlan,
    PrioritizationModel,
)


# ── Value-Risk Prioritization Model ──

class ValueRiskModel(PrioritizationModel):
    """Value-to-risk ratio prioritization — higher value, lower risk ranked first."""

    def score(self, item: PortfolioItem, context: dict[str, Any]) -> float:
        value = (item.scientific_value * 0.4 + item.commercial_value * 0.3
                 + item.strategic_alignment * 0.3)
        risk_adjusted = value / max(item.risk_score, 1.0)
        return round(risk_adjusted, 1)

    def rank(self, items: list[PortfolioItem],
             context: dict[str, Any]) -> list[PortfolioItem]:
        return sorted(items, key=lambda i: self.score(i, context), reverse=True)


class StrategicWeightModel(PrioritizationModel):
    """Strategy-weighted scoring — items aligned with strategic objectives score higher."""

    def score(self, item: PortfolioItem, context: dict[str, Any]) -> float:
        weights = context.get("objective_weights", {})
        alignment_bonus = item.strategic_alignment / 100.0
        base = (item.scientific_value + item.commercial_value) / 2.0
        return round(base * (1.0 + alignment_bonus), 1)

    def rank(self, items: list[PortfolioItem],
             context: dict[str, Any]) -> list[PortfolioItem]:
        return sorted(items, key=lambda i: self.score(i, context), reverse=True)


# ── Portfolio Manager ──

class PortfolioManager:
    """Portfolio Board — manages the organizational portfolio of missions.

    Provides portfolio-level visibility, balancing, ranking,
    and health assessment across all missions.
    """

    def __init__(self, prioritization: PrioritizationModel | None = None):
        self.model = prioritization or ValueRiskModel()
        self._items: dict[str, PortfolioItem] = {}

    def add_item(self, item: PortfolioItem) -> None:
        self._items[item.item_id] = item

    def remove_item(self, item_id: str) -> None:
        self._items.pop(item_id, None)

    def get_item(self, item_id: str) -> PortfolioItem:
        if item_id not in self._items:
            raise KeyError(f"Portfolio item '{item_id}' not found")
        return self._items[item_id]

    def list_items(self, status: str | None = None) -> list[dict]:
        items = self._items.values()
        if status:
            items = [i for i in items if i.status == status]
        return [i.to_dict() for i in items]

    def rank(self, context: dict[str, Any] | None = None) -> list[dict]:
        ranked = self.model.rank(list(self._items.values()), context or {})
        return [i.to_dict() for i in ranked]

    def assess_health(self) -> PortfolioHealth:
        items = list(self._items.values())
        if not items:
            return PortfolioHealth.UNDERUTILIZED

        active = sum(1 for i in items if i.status in ("APPROVED", "EXECUTING"))
        total = len(items)

        # Check risk distribution first
        avg_risk = sum(i.risk_score for i in items) / total
        if avg_risk > 50:
            return PortfolioHealth.AT_RISK

        if total > 20:
            return PortfolioHealth.OVERLOADED
        if active == 0:
            return PortfolioHealth.UNDERUTILIZED
        if active > 5:
            return PortfolioHealth.OVERLOADED

        return PortfolioHealth.HEALTHY

    def generate_report(self) -> PortfolioReport:
        items = list(self._items.values())
        report = PortfolioReport(total_items=len(items))

        # By status
        for item in items:
            report.items_by_status[item.status] = report.items_by_status.get(item.status, 0) + 1
            report.items_by_class[item.mission_class] = report.items_by_class.get(item.mission_class, 0) + 1
            report.items_by_priority[item.priority] = report.items_by_priority.get(item.priority, 0) + 1

        report.portfolio_health = self.assess_health()
        report.top_ranked = self.rank()[:5]
        report.recommendations = self._generate_recommendations(report)

        return report

    def top_n(self, n: int = 5) -> list[dict]:
        return self.rank()[:n]

    @staticmethod
    def _generate_recommendations(report: PortfolioReport) -> list[str]:
        recs: list[str] = []
        if report.portfolio_health == PortfolioHealth.OVERLOADED:
            recs.append("Portfolio overloaded — consider deferring lower-priority items")
        if report.portfolio_health == PortfolioHealth.AT_RISK:
            recs.append("Portfolio at risk — review high-risk items for mitigation")
        if report.portfolio_health == PortfolioHealth.UNDERUTILIZED:
            recs.append("Portfolio underutilized — consider accelerating new proposals")
        if not recs:
            recs.append("Portfolio is healthy — maintain current cadence")
        return recs


# ── Resource Allocator ──

class ResourceAllocator:
    """Resource Allocation Office — manages organizational resource pool.

    Allocates and releases resources across portfolio items.
    Tracks utilization and prevents overallocation.
    """

    def __init__(self, pool: ResourcePool | None = None):
        self.pool = pool or ResourcePool()
        self._allocations: dict[str, dict[str, float]] = {}

    def allocate(self, mission_id: str, requirements: dict[str, float]) -> bool:
        """Allocate resources to a mission. Returns success."""
        if self.pool.allocate(requirements):
            self._allocations[mission_id] = requirements
            return True
        return False

    def release(self, mission_id: str) -> bool:
        """Release resources allocated to a mission."""
        reqs = self._allocations.pop(mission_id, None)
        if reqs:
            self.pool.release(reqs)
            return True
        return False

    def can_allocate(self, requirements: dict[str, float]) -> bool:
        return self.pool.can_allocate(requirements)

    def get_utilization(self) -> float:
        return self.pool.utilization_pct()

    def get_status(self) -> dict:
        return self.pool.to_dict()

    def get_allocation(self, mission_id: str) -> dict | None:
        return self._allocations.get(mission_id)


# ── Mission Approval Board ──

class MissionApprovalBoard:
    """Mission Approval Board — approves, rejects, or defers mission proposals.

    Evaluates proposals against strategic objectives, portfolio state,
    resource availability, and committee recommendations.
    """

    def __init__(self, portfolio: PortfolioManager,
                 resources: ResourceAllocator,
                 strategic_plan: StrategicPlan | None = None):
        self.portfolio = portfolio
        self.resources = resources
        self.strategic_plan = strategic_plan or StrategicPlan()
        self._decisions: dict[str, ApprovalDecision] = {}

    def evaluate_proposal(
        self,
        item: PortfolioItem,
        committee_recommendation: str = "",
    ) -> ApprovalDecision:
        """Evaluate a mission proposal and produce an approval decision.

        Decision criteria:
        1. Strategic alignment
        2. Resource availability
        3. Portfolio capacity
        4. Committee recommendation
        5. Risk profile
        """
        # Reject if rejected by committee
        if committee_recommendation == "REJECT":
            return self._decide(item, ExecutiveDecision.REJECT,
                                "Rejected by scientific committee review")

        # Check resource availability
        if not self.resources.can_allocate(item.resource_requirements):
            return self._decide(item, ExecutiveDecision.DEFER,
                                "Insufficient resources — defer until capacity available")

        # Check portfolio capacity
        health = self.portfolio.assess_health()
        if health == PortfolioHealth.OVERLOADED and item.priority != "P0_CRITICAL":
            return self._decide(item, ExecutiveDecision.DEFER,
                                "Portfolio at capacity — defer non-critical items")

        # High risk, low value → reject
        if item.risk_score > 70 and item.composite_score() < 40:
            return self._decide(item, ExecutiveDecision.REJECT,
                                "High risk with insufficient value proposition")

        # High strategic alignment + committee approval → approve
        if item.strategic_alignment >= 70:
            return self._decide(item, ExecutiveDecision.APPROVE,
                                "Strong strategic alignment — approved",
                                priority="P1_HIGH")

        # High scientific + commercial value → approve
        if item.composite_score() >= 65:
            return self._decide(item, ExecutiveDecision.APPROVE,
                                "Strong value proposition — approved")

        # Everything else → defer for more information
        return self._decide(item, ExecutiveDecision.DEFER,
                            "Requires additional evaluation — deferred")

    def approve_mission(self, item: PortfolioItem) -> ApprovalDecision:
        """Fast-track approval for a mission."""
        decision = self._decide(item, ExecutiveDecision.APPROVE,
                                "Executive-approved", priority="P1_HIGH")

        # Attempt resource allocation
        if self.resources.allocate(item.mission_id, item.resource_requirements):
            decision.resources_allocated = dict(item.resource_requirements)

        return decision

    def get_decisions(self) -> list[dict]:
        return [d.to_dict() for d in self._decisions.values()]

    def _decide(self, item: PortfolioItem, decision: ExecutiveDecision,
                rationale: str, priority: str = "") -> ApprovalDecision:
        ad = ApprovalDecision(
            mission_id=item.mission_id,
            decision=decision,
            rationale=rationale,
            priority_assigned=priority or item.priority,
        )
        self._decisions[item.mission_id] = ad
        return ad


# ── Strategic Planner ──

class StrategicPlanner:
    """Strategic Planning Office — long-term organizational planning.

    Defines strategic objectives, weights, capacity targets,
    and review cadences. Aligns the portfolio with strategy.
    """

    def create_plan(
        self,
        objectives: list[StrategicObjective] | None = None,
        weights: dict[str, float] | None = None,
    ) -> StrategicPlan:
        """Create a strategic plan."""
        plan = StrategicPlan(
            objectives=objectives or [
                StrategicObjective.REVENUE_GROWTH,
                StrategicObjective.SCIENTIFIC_LEADERSHIP,
                StrategicObjective.PIPELINE_EXPANSION,
            ],
            objective_weights=weights or {
                "REVENUE_GROWTH": 0.40,
                "SCIENTIFIC_LEADERSHIP": 0.35,
                "PIPELINE_EXPANSION": 0.25,
            },
        )
        plan.compute_provenance()
        return plan

    def align_portfolio(
        self,
        plan: StrategicPlan,
        portfolio: PortfolioManager,
    ) -> dict[str, float]:
        """Score portfolio items against strategic objectives."""
        items = portfolio.list_items()
        coverage: dict[str, float] = {}

        for obj in plan.objectives:
            obj_key = obj.value
            aligned = sum(
                1 for i in items
                if i.get("strategic_alignment", 0) >= 50
            )
            coverage[obj_key] = round(aligned / max(len(items), 1) * 100, 1)

        return coverage

    def capacity_planning(
        self,
        plan: StrategicPlan,
        portfolio: PortfolioManager,
    ) -> dict[str, Any]:
        """Generate capacity planning recommendations."""
        items = portfolio.list_items()
        active = sum(1 for i in items if i.get("status") in ("APPROVED", "EXECUTING"))

        return {
            "max_concurrent": plan.max_concurrent_missions,
            "currently_active": active,
            "available_slots": plan.max_concurrent_missions - active,
            "target_portfolio": plan.target_portfolio_size,
            "current_portfolio": len(items),
            "recommendation": (
                "Capacity available — approve new missions"
                if active < plan.max_concurrent_missions
                else "At capacity — defer new missions until slots open"
            ),
        }


# ── Executive Dashboard ──

class ExecutiveDashboard:
    """Executive Dashboard — organizational visibility and reporting.

    Provides a unified view of portfolio health, resource utilization,
    strategic alignment, and organizational performance.
    """

    def __init__(self, portfolio: PortfolioManager,
                 resources: ResourceAllocator,
                 strategic_plan: StrategicPlan | None = None):
        self.portfolio = portfolio
        self.resources = resources
        self.strategic_plan = strategic_plan or StrategicPlan()

    def generate_dashboard(self) -> dict[str, Any]:
        """Generate the complete executive dashboard."""
        portfolio_report = self.portfolio.generate_report()

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "portfolio": portfolio_report.to_dict(),
            "resources": self.resources.get_status(),
            "strategy": self.strategic_plan.to_dict(),
            "summary": self._generate_summary(portfolio_report),
        }

    def quick_status(self) -> dict[str, Any]:
        """Quick executive status snapshot."""
        return {
            "portfolio_health": self.portfolio.assess_health().value,
            "resource_utilization": self.resources.get_utilization(),
            "total_items": len(self.portfolio.list_items()),
            "top_priority": self.portfolio.top_n(3),
        }

    @staticmethod
    def _generate_summary(report: PortfolioReport) -> str:
        lines = [
            f"Portfolio: {report.total_items} items",
            f"Health: {report.portfolio_health.value}",
            f"Utilization: {report.resource_utilization_pct}%",
        ]
        return " | ".join(lines)

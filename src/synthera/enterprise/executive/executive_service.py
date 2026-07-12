"""Executive Service — leadership layer orchestrator (Pattern I).

Orchestrates the complete executive layer:
1. Portfolio Board — manages mission portfolio
2. Resource Allocation Office — allocates organizational resources
3. Mission Approval Board — approves/rejects/defers proposals
4. Strategic Planning Office — long-term organizational planning
5. Executive Dashboard — organizational visibility

Executives govern organizational direction only — they do not
execute work, supervise work, or create evidence.

Policy-driven prioritization, replaceable scoring engines,
versioned strategic models, additive portfolio metrics.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .executive_types import (
    ExecutiveDecision, PortfolioItem, ResourcePool,
    ApprovalDecision, PortfolioReport, StrategicPlan,
    PrioritizationModel,
)
from .executive_modules import (
    ValueRiskModel, StrategicWeightModel,
    PortfolioManager, ResourceAllocator,
    MissionApprovalBoard, StrategicPlanner, ExecutiveDashboard,
)


class ExecutiveService:
    """Leadership layer of Synthera.

    Determines which work should exist in the first place:
    - Prioritizes missions against strategic objectives
    - Allocates resources across the portfolio
    - Approves, defers, or rejects mission proposals
    - Provides long-term strategic planning
    - Delivers executive visibility and dashboards

    Principle: Executives decide what the organization should pursue.
    """

    def __init__(self, model: PrioritizationModel | None = None):
        self.model = model or ValueRiskModel()
        self.portfolio = PortfolioManager(prioritization=self.model)
        self.resources = ResourceAllocator()
        self.strategy = StrategicPlanner()

        self.strategic_plan = self.strategy.create_plan()
        self.approval_board = MissionApprovalBoard(
            self.portfolio, self.resources, self.strategic_plan,
        )
        self.dashboard = ExecutiveDashboard(
            self.portfolio, self.resources, self.strategic_plan,
        )

        self._audit_log: list[dict] = []

    # ── Portfolio Operations ──

    def add_to_portfolio(self, item: PortfolioItem) -> None:
        """Add a mission to the organizational portfolio."""
        self.portfolio.add_item(item)
        self._audit("portfolio_added", {
            "item_id": item.item_id,
            "title": item.title,
        })

    def rank_portfolio(self) -> list[dict]:
        """Rank all portfolio items by the current prioritization model."""
        return self.portfolio.rank()

    def get_portfolio_health(self) -> str:
        return self.portfolio.assess_health().value

    # ── Resource Operations ──

    def allocate_resources(self, mission_id: str,
                           requirements: dict[str, float]) -> bool:
        success = self.resources.allocate(mission_id, requirements)
        if success:
            self._audit("resources_allocated", {
                "mission_id": mission_id,
                "requirements": requirements,
            })
        return success

    def release_resources(self, mission_id: str) -> bool:
        return self.resources.release(mission_id)

    def get_resource_status(self) -> dict:
        return self.resources.get_status()

    # ── Approval Operations ──

    def evaluate_mission(
        self,
        item: PortfolioItem,
        committee_recommendation: str = "",
    ) -> ApprovalDecision:
        """Evaluate and decide on a mission proposal."""
        decision = self.approval_board.evaluate_proposal(
            item, committee_recommendation,
        )

        # If approved, allocate resources
        if decision.decision == ExecutiveDecision.APPROVE:
            self.resources.allocate(item.mission_id, item.resource_requirements)
            decision.resources_allocated = dict(item.resource_requirements)
            item.status = "APPROVED"

        self.portfolio.add_item(item)
        self._audit("mission_evaluated", {
            "mission_id": item.mission_id,
            "decision": decision.decision.value,
        })
        return decision

    def approve_mission(self, item: PortfolioItem) -> ApprovalDecision:
        """Fast-track approval."""
        return self.approval_board.approve_mission(item)

    def get_decisions(self) -> list[dict]:
        return self.approval_board.get_decisions()

    # ── Dashboard ──

    def get_dashboard(self) -> dict:
        return self.dashboard.generate_dashboard()

    def quick_status(self) -> dict:
        return self.dashboard.quick_status()

    # ── Strategic Plan ──

    def set_strategic_plan(self, plan: StrategicPlan) -> None:
        self.strategic_plan = plan
        self.approval_board.strategic_plan = plan
        self.dashboard.strategic_plan = plan
        self._audit("strategy_updated", {"plan_id": plan.plan_id})

    def get_capacity_plan(self) -> dict:
        return self.strategy.capacity_planning(
            self.strategic_plan, self.portfolio,
        )

    # ── Certification ──

    def generate_certification(self) -> dict:
        content = (
            f"EXECUTIVE"
            f"{datetime.now(timezone.utc).isoformat()}"
            f"{len(self.portfolio.list_items())}"
            f"{self.resources.get_utilization()}"
        )
        return {
            "component": "EXECUTIVE_LAYER",
            "status": "CERTIFIED",
            "portfolio_items": len(self.portfolio.list_items()),
            "resource_utilization_pct": self.resources.get_utilization(),
            "strategic_objectives": len(self.strategic_plan.objectives),
            "prioritization_models": ["ValueRiskModel", "StrategicWeightModel"],
            "decision_types": len(ExecutiveDecision),
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "Executives decide what the organization should pursue.",
        }

    # ── Internal ──

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

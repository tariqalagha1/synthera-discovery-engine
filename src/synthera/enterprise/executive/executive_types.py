"""Executive Types — portfolio, priority, resource, strategic models.

Leadership layer of Synthera: determines which work should exist,
not how work is performed. Portfolio management, strategic prioritization,
resource allocation, organizational steering.

Policy-driven prioritization, replaceable scoring engines,
versioned strategic models, additive portfolio metrics.

Executives govern organizational direction only.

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


# ── Executive Decisions ──

class ExecutiveDecision(str, Enum):
    APPROVE = "APPROVE"
    DEFER = "DEFER"
    REJECT = "REJECT"
    ACCELERATE = "ACCELERATE"
    REPRIORITIZE = "REPRIORITIZE"
    RESCOPE = "RESCOPE"


class StrategicObjective(str, Enum):
    REVENUE_GROWTH = "REVENUE_GROWTH"
    PIPELINE_EXPANSION = "PIPELINE_EXPANSION"
    THERAPEUTIC_DIVERSIFICATION = "THERAPEUTIC_DIVERSIFICATION"
    SCIENTIFIC_LEADERSHIP = "SCIENTIFIC_LEADERSHIP"
    REGULATORY_MOMENTUM = "REGULATORY_MOMENTUM"
    COST_OPTIMIZATION = "COST_OPTIMIZATION"
    PARTNERSHIP_DEVELOPMENT = "PARTNERSHIP_DEVELOPMENT"


class ResourceType(str, Enum):
    COMPUTE = "COMPUTE"
    DATA = "DATA"
    SPECIALIST = "SPECIALIST"
    REVIEWER = "REVIEWER"
    BUDGET = "BUDGET"


class PortfolioHealth(str, Enum):
    HEALTHY = "HEALTHY"
    BALANCED = "BALANCED"
    OVERLOADED = "OVERLOADED"
    UNDERUTILIZED = "UNDERUTILIZED"
    AT_RISK = "AT_RISK"


# ── Portfolio Item ──

@dataclass
class PortfolioItem:
    """A single mission/project in the organizational portfolio."""
    item_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    title: str = ""
    mission_class: str = ""
    status: str = "PROPOSED"
    priority: str = "P2_MEDIUM"
    strategic_alignment: float = 0.0  # 0-100 alignment with strategy
    scientific_value: float = 0.0
    commercial_value: float = 0.0
    risk_score: float = 0.0  # Lower is better
    estimated_cost_usd: float = 0.0
    estimated_duration_days: int = 0
    resource_requirements: dict[str, float] = field(default_factory=dict)
    committee_recommendation: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def composite_score(self) -> float:
        """Weighted composite score for portfolio ranking."""
        return (
            self.strategic_alignment * 0.30
            + self.scientific_value * 0.25
            + self.commercial_value * 0.25
            + (100 - self.risk_score) * 0.20
        )

    def to_dict(self) -> dict:
        return {
            "item_id": self.item_id,
            "mission_id": self.mission_id,
            "title": self.title,
            "mission_class": self.mission_class,
            "status": self.status,
            "priority": self.priority,
            "strategic_alignment": self.strategic_alignment,
            "scientific_value": self.scientific_value,
            "commercial_value": self.commercial_value,
            "risk_score": self.risk_score,
            "composite_score": round(self.composite_score(), 1),
            "estimated_cost_usd": self.estimated_cost_usd,
            "estimated_duration_days": self.estimated_duration_days,
            "resource_requirements": self.resource_requirements,
            "committee_recommendation": self.committee_recommendation,
        }


# ── Resource Pool ──

@dataclass
class ResourcePool:
    """Organizational resource pool with current allocations."""
    pool_id: str = field(default_factory=lambda: str(uuid4()))
    total_compute_units: int = 100
    total_data_budget_gb: float = 500.0
    total_specialist_hours: int = 160
    total_reviewer_hours: int = 40
    total_budget_usd: float = 100000.0

    allocated_compute: int = 0
    allocated_data_gb: float = 0.0
    allocated_specialist_hours: int = 0
    allocated_reviewer_hours: int = 0
    allocated_budget_usd: float = 0.0

    def available(self, resource_type: ResourceType) -> float:
        mapping = {
            ResourceType.COMPUTE: self.total_compute_units - self.allocated_compute,
            ResourceType.DATA: self.total_data_budget_gb - self.allocated_data_gb,
            ResourceType.SPECIALIST: self.total_specialist_hours - self.allocated_specialist_hours,
            ResourceType.REVIEWER: self.total_reviewer_hours - self.allocated_reviewer_hours,
            ResourceType.BUDGET: self.total_budget_usd - self.allocated_budget_usd,
        }
        return mapping.get(resource_type, 0.0)

    def utilization_pct(self) -> float:
        ratios = [
            self.allocated_compute / max(self.total_compute_units, 1),
            self.allocated_data_gb / max(self.total_data_budget_gb, 1),
            self.allocated_specialist_hours / max(self.total_specialist_hours, 1),
            self.allocated_reviewer_hours / max(self.total_reviewer_hours, 1),
            self.allocated_budget_usd / max(self.total_budget_usd, 1),
        ]
        return round(sum(ratios) / len(ratios) * 100, 1)

    def can_allocate(self, requirements: dict[str, float]) -> bool:
        compute = requirements.get("compute", 0)
        data = requirements.get("data_gb", 0)
        specialist = requirements.get("specialist_hours", 0)
        reviewer = requirements.get("reviewer_hours", 0)
        budget = requirements.get("budget_usd", 0)

        return (
            self.available(ResourceType.COMPUTE) >= compute
            and self.available(ResourceType.DATA) >= data
            and self.available(ResourceType.SPECIALIST) >= specialist
            and self.available(ResourceType.REVIEWER) >= reviewer
            and self.available(ResourceType.BUDGET) >= budget
        )

    def allocate(self, requirements: dict[str, float]) -> bool:
        if not self.can_allocate(requirements):
            return False
        self.allocated_compute += int(requirements.get("compute", 0))
        self.allocated_data_gb += requirements.get("data_gb", 0)
        self.allocated_specialist_hours += int(requirements.get("specialist_hours", 0))
        self.allocated_reviewer_hours += int(requirements.get("reviewer_hours", 0))
        self.allocated_budget_usd += requirements.get("budget_usd", 0)
        return True

    def release(self, requirements: dict[str, float]) -> None:
        self.allocated_compute = max(0, self.allocated_compute - int(requirements.get("compute", 0)))
        self.allocated_data_gb = max(0, self.allocated_data_gb - requirements.get("data_gb", 0))
        self.allocated_specialist_hours = max(0, self.allocated_specialist_hours - int(requirements.get("specialist_hours", 0)))
        self.allocated_reviewer_hours = max(0, self.allocated_reviewer_hours - int(requirements.get("reviewer_hours", 0)))
        self.allocated_budget_usd = max(0, self.allocated_budget_usd - requirements.get("budget_usd", 0))

    def to_dict(self) -> dict:
        return {
            "pool_id": self.pool_id,
            "utilization_pct": self.utilization_pct(),
            "resources": {
                "compute": f"{self.allocated_compute}/{self.total_compute_units}",
                "data_gb": f"{self.allocated_data_gb:.1f}/{self.total_data_budget_gb:.1f}",
                "specialist_hours": f"{self.allocated_specialist_hours}/{self.total_specialist_hours}",
                "reviewer_hours": f"{self.allocated_reviewer_hours}/{self.total_reviewer_hours}",
                "budget_usd": f"${self.allocated_budget_usd:,.0f}/${self.total_budget_usd:,.0f}",
            },
            "available": {
                "compute": self.available(ResourceType.COMPUTE),
                "data_gb": self.available(ResourceType.DATA),
                "specialist_hours": self.available(ResourceType.SPECIALIST),
                "reviewer_hours": self.available(ResourceType.REVIEWER),
                "budget_usd": self.available(ResourceType.BUDGET),
            },
        }


# ── Prioritization Model ──

class PrioritizationModel(ABC):
    """Abstract prioritization model — pluggable scoring engine.

    Implementations:
    - ValueRiskModel: value-to-risk ratio ranking
    - StrategicWeightModel: strategy-weighted scoring
    - CostBenefitModel: ROI-based ranking
    """

    @abstractmethod
    def score(self, item: PortfolioItem, context: dict[str, Any]) -> float:
        """Score a portfolio item for ranking."""
        ...

    @abstractmethod
    def rank(self, items: list[PortfolioItem],
             context: dict[str, Any]) -> list[PortfolioItem]:
        """Rank portfolio items by score, highest first."""
        ...


# ── Executive Approval ──

@dataclass
class ApprovalDecision:
    """An executive approval decision."""
    decision_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    decision: ExecutiveDecision = ExecutiveDecision.DEFER
    rationale: str = ""
    conditions: list[str] = field(default_factory=list)
    priority_assigned: str = ""
    resources_allocated: dict[str, float] = field(default_factory=dict)
    made_by: str = "Executive Board"
    made_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "decision_id": self.decision_id,
            "mission_id": self.mission_id,
            "decision": self.decision.value,
            "rationale": self.rationale,
            "conditions": self.conditions,
            "priority_assigned": self.priority_assigned,
            "resources_allocated": self.resources_allocated,
            "made_by": self.made_by,
            "made_at": self.made_at,
        }


# ── Portfolio Report ──

@dataclass
class PortfolioReport:
    """Complete portfolio state report for executive visibility."""
    report_id: str = field(default_factory=lambda: str(uuid4()))
    total_items: int = 0
    items_by_status: dict[str, int] = field(default_factory=dict)
    items_by_class: dict[str, int] = field(default_factory=dict)
    items_by_priority: dict[str, int] = field(default_factory=dict)
    portfolio_health: PortfolioHealth = PortfolioHealth.HEALTHY
    resource_utilization_pct: float = 0.0
    total_budget_allocated: float = 0.0
    top_ranked: list[dict] = field(default_factory=list)
    strategic_coverage: dict[str, float] = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "total_items": self.total_items,
            "items_by_status": self.items_by_status,
            "items_by_class": self.items_by_class,
            "items_by_priority": self.items_by_priority,
            "portfolio_health": self.portfolio_health.value,
            "resource_utilization_pct": self.resource_utilization_pct,
            "total_budget_allocated": self.total_budget_allocated,
            "top_ranked": self.top_ranked,
            "strategic_coverage": self.strategic_coverage,
            "recommendations": self.recommendations,
            "generated_at": self.generated_at,
        }


# ── Strategic Plan ──

@dataclass
class StrategicPlan:
    """Organizational strategic plan."""
    plan_id: str = field(default_factory=lambda: str(uuid4()))
    objectives: list[StrategicObjective] = field(default_factory=list)
    objective_weights: dict[str, float] = field(default_factory=dict)
    target_portfolio_size: int = 20
    max_concurrent_missions: int = 5
    budget_quarterly_usd: float = 250000.0
    review_cadence_days: int = 30
    valid_from: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    provenance_hash: str = ""

    def compute_provenance(self) -> str:
        content = f"{self.plan_id}{self.objectives}{self.valid_from}"
        self.provenance_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.provenance_hash

    def to_dict(self) -> dict:
        return {
            "plan_id": self.plan_id,
            "objectives": [o.value for o in self.objectives],
            "objective_weights": self.objective_weights,
            "target_portfolio_size": self.target_portfolio_size,
            "max_concurrent_missions": self.max_concurrent_missions,
            "budget_quarterly_usd": self.budget_quarterly_usd,
            "review_cadence_days": self.review_cadence_days,
            "valid_from": self.valid_from,
            "provenance_hash": self.provenance_hash,
        }

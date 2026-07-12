"""Commercial Types — pilot, demo, ROI, sales, customer success models.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


# ── Pilot Stages ──

class PilotStage(str, Enum):
    RECRUITMENT = "RECRUITMENT"
    SCOPING = "SCOPING"
    KICKOFF = "KICKOFF"
    ONBOARDING = "ONBOARDING"
    EXECUTION = "EXECUTION"
    EVALUATION = "EVALUATION"
    DECISION = "DECISION"
    CONVERSION = "CONVERSION"
    CLOSED_LOST = "CLOSED_LOST"


class PilotHealth(str, Enum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"


class DemoScenario(str, Enum):
    DRUG_REPURPOSING = "DRUG_REPURPOSING"
    MECHANISM_DISCOVERY = "MECHANISM_DISCOVERY"
    PORTFOLIO_PRIORITIZATION = "PORTFOLIO_PRIORITIZATION"
    EVIDENCE_SYNTHESIS = "EVIDENCE_SYNTHESIS"
    REGULATORY_STRATEGY = "REGULATORY_STRATEGY"
    COMPETITIVE_INTELLIGENCE = "COMPETITIVE_INTELLIGENCE"


class PricingTier(str, Enum):
    TRIAL = "TRIAL"
    ACADEMIC = "ACADEMIC"
    PROFESSIONAL = "PROFESSIONAL"
    ENTERPRISE = "ENTERPRISE"


# ── Demo ──

@dataclass
class DemoConfig:
    """Configuration for a hosted demo environment."""
    demo_id: str = field(default_factory=lambda: str(uuid4()))
    scenario: DemoScenario = DemoScenario.DRUG_REPURPOSING
    target_molecule: str = "Metformin"
    target_indication: str = "Type 2 Diabetes"
    include_live_data: bool = True
    include_synthetic_data: bool = True
    time_limit_minutes: int = 60
    max_viewers: int = 5
    tenant_prefix: str = "demo"
    branding_enabled: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "demo_id": self.demo_id,
            "scenario": self.scenario.value,
            "target_molecule": self.target_molecule,
            "target_indication": self.target_indication,
            "include_live_data": self.include_live_data,
            "include_synthetic_data": self.include_synthetic_data,
            "time_limit_minutes": self.time_limit_minutes,
            "max_viewers": self.max_viewers,
            "tenant_prefix": self.tenant_prefix,
            "branding_enabled": self.branding_enabled,
            "created_at": self.created_at,
        }


@dataclass
class DemoSession:
    """A running demo session."""
    session_id: str = field(default_factory=lambda: str(uuid4()))
    config: DemoConfig = field(default_factory=DemoConfig)
    started_at: str = ""
    expires_at: str = ""
    viewer_count: int = 0
    active: bool = True
    tenant_id: str = ""
    landing_url: str = ""
    admin_credentials: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "config": self.config.to_dict(),
            "started_at": self.started_at,
            "expires_at": self.expires_at,
            "viewer_count": self.viewer_count,
            "active": self.active,
            "tenant_id": self.tenant_id,
            "landing_url": self.landing_url,
        }


# ── Pilot ──

@dataclass
class PilotCustomer:
    """A pilot customer record."""
    customer_id: str = field(default_factory=lambda: str(uuid4()))
    organization_name: str = ""
    industry: str = "Pharmaceutical"
    contact_name: str = ""
    contact_email: str = ""
    target_use_case: str = ""
    expected_users: int = 3
    pilot_duration_weeks: int = 8
    stage: PilotStage = PilotStage.RECRUITMENT
    health: PilotHealth = PilotHealth.GREEN
    pricing_tier: PricingTier = PricingTier.TRIAL
    tenant_id: str = ""
    sso_enabled: bool = False
    billing_setup_complete: bool = False
    onboarding_stage: str = ""
    success_criteria: list[str] = field(default_factory=list)
    notes: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "customer_id": self.customer_id,
            "organization_name": self.organization_name,
            "industry": self.industry,
            "contact_name": self.contact_name,
            "contact_email": self.contact_email,
            "target_use_case": self.target_use_case,
            "expected_users": self.expected_users,
            "pilot_duration_weeks": self.pilot_duration_weeks,
            "stage": self.stage.value,
            "health": self.health.value,
            "pricing_tier": self.pricing_tier.value,
            "tenant_id": self.tenant_id,
            "sso_enabled": self.sso_enabled,
            "billing_setup_complete": self.billing_setup_complete,
            "onboarding_stage": self.onboarding_stage,
            "success_criteria": self.success_criteria,
            "notes": self.notes,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class PilotChecklist:
    """A pilot execution checklist with milestones."""
    checklist_id: str = field(default_factory=lambda: str(uuid4()))
    customer_id: str = ""
    items: list[dict] = field(default_factory=list)
    completed_count: int = 0
    total_count: int = 0
    completion_pct: float = 0.0
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "checklist_id": self.checklist_id,
            "customer_id": self.customer_id,
            "items": self.items,
            "completed_count": self.completed_count,
            "total_count": self.total_count,
            "completion_pct": self.completion_pct,
            "generated_at": self.generated_at,
        }


# ── ROI ──

@dataclass
class ROICalculation:
    """ROI calculation for a prospect or customer."""
    calc_id: str = field(default_factory=lambda: str(uuid4()))
    organization_name: str = ""
    annual_r_and_d_spend_usd: float = 0.0
    avg_discovery_cycle_months: float = 18.0
    avg_cost_per_candidate_usd: float = 500000.0
    candidates_per_year: int = 20
    expected_efficiency_gain_pct: float = 60.0
    expected_time_reduction_months: float = 8.0
    expected_cost_savings_usd: float = 0.0
    expected_revenue_acceleration_usd: float = 0.0
    annual_subscription_cost_usd: float = 0.0
    net_annual_benefit_usd: float = 0.0
    roi_multiple: float = 0.0
    payback_months: float = 0.0
    five_year_npv_usd: float = 0.0
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "calc_id": self.calc_id,
            "organization_name": self.organization_name,
            "annual_r_and_d_spend_usd": self.annual_r_and_d_spend_usd,
            "avg_discovery_cycle_months": self.avg_discovery_cycle_months,
            "avg_cost_per_candidate_usd": self.avg_cost_per_candidate_usd,
            "candidates_per_year": self.candidates_per_year,
            "expected_efficiency_gain_pct": self.expected_efficiency_gain_pct,
            "expected_time_reduction_months": self.expected_time_reduction_months,
            "expected_cost_savings_usd": round(self.expected_cost_savings_usd, 2),
            "expected_revenue_acceleration_usd": round(self.expected_revenue_acceleration_usd, 2),
            "annual_subscription_cost_usd": round(self.annual_subscription_cost_usd, 2),
            "net_annual_benefit_usd": round(self.net_annual_benefit_usd, 2),
            "roi_multiple": round(self.roi_multiple, 1),
            "payback_months": round(self.payback_months, 1),
            "five_year_npv_usd": round(self.five_year_npv_usd, 2),
            "generated_at": self.generated_at,
        }


# ── Sales ──

@dataclass
class BattleCard:
    """Competitive battle card."""
    card_id: str = field(default_factory=lambda: str(uuid4()))
    competitor_name: str = ""
    competitor_strengths: list[str] = field(default_factory=list)
    competitor_weaknesses: list[str] = field(default_factory=list)
    synthera_advantages: list[str] = field(default_factory=list)
    objection_handling: dict[str, str] = field(default_factory=dict)
    win_themes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "card_id": self.card_id,
            "competitor_name": self.competitor_name,
            "competitor_strengths": self.competitor_strengths,
            "competitor_weaknesses": self.competitor_weaknesses,
            "synthera_advantages": self.synthera_advantages,
            "objection_handling": self.objection_handling,
            "win_themes": self.win_themes,
        }


@dataclass
class SalesFAQ:
    """Frequently asked questions with answers."""
    faq_id: str = field(default_factory=lambda: str(uuid4()))
    category: str = ""
    question: str = ""
    answer: str = ""
    target_persona: str = ""

    def to_dict(self) -> dict:
        return {
            "faq_id": self.faq_id,
            "category": self.category,
            "question": self.question,
            "answer": self.answer,
            "target_persona": self.target_persona,
        }


# ── Customer Success ──

@dataclass
class CustomerHealthScore:
    """Customer health scorecard."""
    score_id: str = field(default_factory=lambda: str(uuid4()))
    customer_id: str = ""
    overall_score: float = 100.0
    usage_health: float = 100.0
    engagement_health: float = 100.0
    satisfaction_health: float = 100.0
    technical_health: float = 100.0
    commercial_health: float = 100.0
    risk_factors: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    assessed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "score_id": self.score_id,
            "customer_id": self.customer_id,
            "overall_score": self.overall_score,
            "usage_health": self.usage_health,
            "engagement_health": self.engagement_health,
            "satisfaction_health": self.satisfaction_health,
            "technical_health": self.technical_health,
            "commercial_health": self.commercial_health,
            "risk_factors": self.risk_factors,
            "recommendations": self.recommendations,
            "assessed_at": self.assessed_at,
        }


@dataclass
class QBRTemplate:
    """Quarterly Business Review template."""
    qbr_id: str = field(default_factory=lambda: str(uuid4()))
    customer_id: str = ""
    quarter: str = ""
    year: int = 2026
    executive_summary: str = ""
    usage_metrics: dict = field(default_factory=dict)
    value_delivered: list[str] = field(default_factory=list)
    roi_actual: dict = field(default_factory=dict)
    roadmap_alignment: list[str] = field(default_factory=list)
    expansion_opportunities: list[str] = field(default_factory=list)
    action_items: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "qbr_id": self.qbr_id,
            "customer_id": self.customer_id,
            "quarter": self.quarter,
            "year": self.year,
            "executive_summary": self.executive_summary,
            "usage_metrics": self.usage_metrics,
            "value_delivered": self.value_delivered,
            "roi_actual": self.roi_actual,
            "roadmap_alignment": self.roadmap_alignment,
            "expansion_opportunities": self.expansion_opportunities,
            "action_items": self.action_items,
            "generated_at": self.generated_at,
        }


# ── Commercial Readiness ──

@dataclass
class CommercialReadinessCertification:
    """Commercial readiness certification."""
    cert_id: str = field(default_factory=lambda: str(uuid4()))
    demo_environment_ready: bool = False
    pilot_toolkit_ready: bool = False
    onboarding_flow_ready: bool = False
    sales_materials_ready: bool = False
    roi_package_ready: bool = False
    executive_package_ready: bool = False
    pilot_playbooks_ready: bool = False
    customer_success_ready: bool = False
    support_handoff_ready: bool = False
    overall_ready: bool = False
    readiness_pct: float = 0.0
    blockers: list[str] = field(default_factory=list)
    certification_hash: str = ""
    certified_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute_readiness(self) -> float:
        checks = [
            self.demo_environment_ready,
            self.pilot_toolkit_ready,
            self.onboarding_flow_ready,
            self.sales_materials_ready,
            self.roi_package_ready,
            self.executive_package_ready,
            self.pilot_playbooks_ready,
            self.customer_success_ready,
            self.support_handoff_ready,
        ]
        passed = sum(1 for c in checks if c)
        self.readiness_pct = round(passed / len(checks) * 100, 1) if checks else 0.0
        self.overall_ready = all(checks) and len(self.blockers) == 0
        return self.readiness_pct

    def compute_hash(self) -> str:
        content = (
            f"{self.cert_id}"
            f"{self.demo_environment_ready}"
            f"{self.pilot_toolkit_ready}"
            f"{self.overall_ready}"
            f"{self.certified_at}"
        )
        self.certification_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.certification_hash

    def to_dict(self) -> dict:
        return {
            "cert_id": self.cert_id,
            "checks": {
                "demo_environment": self.demo_environment_ready,
                "pilot_toolkit": self.pilot_toolkit_ready,
                "onboarding_flow": self.onboarding_flow_ready,
                "sales_materials": self.sales_materials_ready,
                "roi_package": self.roi_package_ready,
                "executive_package": self.executive_package_ready,
                "pilot_playbooks": self.pilot_playbooks_ready,
                "customer_success": self.customer_success_ready,
                "support_handoff": self.support_handoff_ready,
            },
            "overall_ready": self.overall_ready,
            "readiness_pct": self.readiness_pct,
            "blockers": self.blockers,
            "certification_hash": self.certification_hash,
            "certified_at": self.certified_at,
        }

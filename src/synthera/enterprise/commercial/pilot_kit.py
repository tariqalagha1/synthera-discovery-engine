"""Pilot Kit — pilot customer toolkit and playbook generator.

Generates customer-specific pilot execution plans, checklists,
success criteria, and milestone tracking. Wraps existing onboarding
and billing modules for zero-engineering pilot execution.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta

from .commercial_types import (
    PilotCustomer, PilotChecklist, PilotStage, PilotHealth,
    PricingTier,
)


# ── Pilot Playbook Templates ──

PILOT_PHASES = {
    PilotStage.RECRUITMENT: {
        "duration_weeks": 2,
        "owner": "Sales",
        "checklist": [
            "Identify target customer profile match",
            "Schedule discovery call",
            "Present Synthera overview deck",
            "Confirm use case alignment",
            "Define pilot success criteria",
            "Send pilot proposal",
            "Obtain signed pilot agreement",
        ],
    },
    PilotStage.SCOPING: {
        "duration_weeks": 1,
        "owner": "Solutions Engineering",
        "checklist": [
            "Document customer data sources",
            "Map existing workflow to Synthera pipeline",
            "Identify integration touchpoints",
            "Define pilot KPIs and metrics",
            "Create pilot project plan",
            "Schedule kickoff meeting",
        ],
    },
    PilotStage.KICKOFF: {
        "duration_weeks": 1,
        "owner": "Customer Success",
        "checklist": [
            "Conduct kickoff meeting with stakeholders",
            "Review pilot timeline and milestones",
            "Set up customer tenant and SSO",
            "Provision admin accounts",
            "Configure billing (trial tier)",
            "Deliver welcome package",
        ],
    },
    PilotStage.ONBOARDING: {
        "duration_weeks": 1,
        "owner": "Customer Success",
        "checklist": [
            "Complete tenant activation verification",
            "Load customer data (if applicable)",
            "Configure custom scoring policies",
            "Set up initial workflow",
            "Train champion users",
            "Verify platform access and permissions",
        ],
    },
    PilotStage.EXECUTION: {
        "duration_weeks": 4,
        "owner": "Customer Success",
        "checklist": [
            "Run first workflow end-to-end",
            "Review initial results with customer",
            "Iterate on configuration based on feedback",
            "Weekly check-in calls",
            "Track usage metrics",
            "Address technical issues within 4 hours",
            "Mid-pilot health check",
        ],
    },
    PilotStage.EVALUATION: {
        "duration_weeks": 1,
        "owner": "Customer Success",
        "checklist": [
            "Compile pilot results against success criteria",
            "Generate ROI calculation from actual usage",
            "Prepare executive summary of pilot outcomes",
            "Schedule results review meeting",
            "Collect customer testimonials",
            "Document lessons learned",
        ],
    },
    PilotStage.DECISION: {
        "duration_weeks": 1,
        "owner": "Sales",
        "checklist": [
            "Present pilot results to decision-makers",
            "Address objections and concerns",
            "Present subscription proposal",
            "Negotiate terms",
            "Close — convert or learn",
        ],
    },
    PilotStage.CONVERSION: {
        "duration_weeks": 1,
        "owner": "Sales / Customer Success",
        "checklist": [
            "Execute subscription agreement",
            "Transition from trial to paid tier",
            "Set up recurring billing",
            "Schedule QBR cadence",
            "Assign dedicated CSM",
            "Create account growth plan",
        ],
    },
}

PILOT_SUCCESS_CRITERIA_TEMPLATES = {
    "drug_repurposing": [
        "Identify >= 3 novel candidates with confidence > 0.6",
        "Reduce evidence synthesis time by >= 50%",
        "Generate regulatory-grade dossier in < 1 hour",
        "Zero data quality issues reported",
    ],
    "mechanism_discovery": [
        "Map >= 5 novel mechanism pathways",
        "Achieve >= 80% pathway enrichment accuracy",
        "Reduce mechanism analysis time by >= 60%",
        "All outputs reproducible on re-run",
    ],
    "portfolio_prioritization": [
        "Rank >= 20 candidates in < 4 hours",
        "Decision committee adopts >= 80% of rankings",
        "Evidence scoring correlation > 0.85 with expert review",
        "Reduce portfolio review cycle by >= 40%",
    ],
    "evidence_synthesis": [
        "Cover >= 10 evidence sources per candidate",
        "Evidence quality score > 0.8 across all sources",
        "Dossier generation time < 30 minutes",
        "Contradiction detection rate >= 95%",
    ],
}

DEFAULT_CRITERIA = [
    "Platform uptime >= 99.5% during pilot",
    "Response time < 2 seconds for all operations",
    "User satisfaction score >= 4.0/5.0",
    "Zero security incidents",
    "All pilot milestones completed on schedule",
]


class PilotKit:
    """Pilot customer toolkit and playbook generator.

    Generates customer-specific pilot execution plans, checklists,
    success criteria, and milestone tracking for zero-engineering
    pilot execution.
    """

    def __init__(self):
        self._customers: dict[str, PilotCustomer] = {}

    # ── Customer Management ──

    def create_pilot_customer(
        self,
        organization_name: str,
        contact_name: str = "",
        contact_email: str = "",
        target_use_case: str = "drug_repurposing",
        expected_users: int = 3,
        pilot_duration_weeks: int = 8,
    ) -> PilotCustomer:
        """Register a new pilot customer."""
        customer = PilotCustomer(
            organization_name=organization_name,
            contact_name=contact_name,
            contact_email=contact_email,
            target_use_case=target_use_case,
            expected_users=expected_users,
            pilot_duration_weeks=pilot_duration_weeks,
            stage=PilotStage.RECRUITMENT,
            success_criteria=PILOT_SUCCESS_CRITERIA_TEMPLATES.get(
                target_use_case, DEFAULT_CRITERIA,
            ),
        )
        self._customers[customer.customer_id] = customer
        return customer

    def get_customer(self, customer_id: str) -> PilotCustomer:
        """Get a pilot customer by ID."""
        if customer_id not in self._customers:
            raise KeyError(f"Customer '{customer_id}' not found")
        return self._customers[customer_id]

    def advance_stage(self, customer_id: str, new_stage: PilotStage) -> PilotCustomer:
        """Advance a customer to the next pilot stage."""
        customer = self.get_customer(customer_id)
        customer.stage = new_stage
        customer.updated_at = datetime.now(timezone.utc).isoformat()
        return customer

    def update_health(self, customer_id: str, health: PilotHealth) -> PilotCustomer:
        """Update pilot health status."""
        customer = self.get_customer(customer_id)
        customer.health = health
        customer.updated_at = datetime.now(timezone.utc).isoformat()
        return customer

    def list_customers(self, stage: PilotStage | None = None) -> list[dict]:
        """List pilot customers, optionally filtered by stage."""
        if stage:
            return [c.to_dict() for c in self._customers.values() if c.stage == stage]
        return [c.to_dict() for c in self._customers.values()]

    # ── Checklists ──

    def generate_checklist(self, customer_id: str) -> PilotChecklist:
        """Generate the current-stage checklist for a pilot customer."""
        customer = self.get_customer(customer_id)
        phase = PILOT_PHASES.get(customer.stage, {})

        items = []
        for task in phase.get("checklist", []):
            items.append({
                "task": task,
                "completed": False,
                "owner": phase.get("owner", ""),
            })

        checklist = PilotChecklist(
            customer_id=customer_id,
            items=items,
            total_count=len(items),
        )
        return checklist

    def generate_full_playbook(self, customer_id: str) -> dict:
        """Generate the complete pilot execution playbook for a customer.

        Returns a structured playbook with all phases, timelines,
        success criteria, and checklists.
        """
        customer = self.get_customer(customer_id)

        phases = {}
        for stage, phase_data in PILOT_PHASES.items():
            phases[stage.value] = {
                "duration_weeks": phase_data["duration_weeks"],
                "owner": phase_data["owner"],
                "checklist": phase_data["checklist"],
            }

        total_weeks = sum(p["duration_weeks"] for p in phases.values())
        start_date = datetime.now(timezone.utc)
        end_date = start_date + timedelta(weeks=total_weeks)

        return {
            "playbook_id": customer.customer_id,
            "organization": customer.organization_name,
            "contact": {
                "name": customer.contact_name,
                "email": customer.contact_email,
            },
            "target_use_case": customer.target_use_case,
            "pilot_duration_weeks": total_weeks,
            "expected_users": customer.expected_users,
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d"),
            "success_criteria": customer.success_criteria,
            "phases": phases,
            "current_stage": customer.stage.value,
            "current_health": customer.health.value,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def generate_executive_summary(self, customer_id: str) -> str:
        """Generate an executive summary of pilot status."""
        customer = self.get_customer(customer_id)
        playbook = self.generate_full_playbook(customer_id)
        completed_phases = [
            s.value for s in PilotStage
            if list(PilotStage).index(s) < list(PilotStage).index(customer.stage)
        ]

        summary = f"""# Pilot Executive Summary: {customer.organization_name}

**Status:** {customer.stage.value} | **Health:** {customer.health.value}
**Contact:** {customer.contact_name} ({customer.contact_email})
**Use Case:** {customer.target_use_case}
**Duration:** {playbook['pilot_duration_weeks']} weeks | **Users:** {customer.expected_users}

## Phases Completed
{chr(10).join(f'- {p}' for p in completed_phases) if completed_phases else '- None yet'}

## Current Phase: {customer.stage.value}
Owner: {PILOT_PHASES.get(customer.stage, {}).get('owner', 'Unassigned')}

## Success Criteria
{chr(10).join(f'- {c}' for c in customer.success_criteria)}

## Key Dates
- Start: {playbook['start_date']}
- Target Completion: {playbook['end_date']}
"""
        return summary

    # ── Pilot Health ──

    def health_check(self, customer_id: str) -> PilotHealth:
        """Assess pilot health based on stage and timeline."""
        customer = self.get_customer(customer_id)

        # Red conditions
        red_stages = {PilotStage.CLOSED_LOST}
        if customer.stage in red_stages:
            return PilotHealth.RED

        # Green if in active stages with billing setup
        if customer.stage in (PilotStage.EXECUTION, PilotStage.EVALUATION):
            if customer.billing_setup_complete:
                return PilotHealth.GREEN
            return PilotHealth.YELLOW

        return PilotHealth.GREEN

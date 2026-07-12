"""Risk Identifier — generates mission risk registers.

Identifies risks across categories: data, execution, scientific,
governance, and operational. Each risk gets a severity, likelihood,
impact description, and mitigation strategy.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .planning_types import (
    Risk, RiskRegister, RiskSeverity, MissionClass, SpecialistDomain,
)


# ── Risk Templates by Category ──

RISK_TEMPLATES: list[dict] = [
    {
        "category": "data",
        "description": "Insufficient evidence available for the target molecule",
        "severity": RiskSeverity.HIGH,
        "likelihood_pct": 40.0,
        "impact": "Reduced confidence scores; fewer candidates identified",
        "mitigation": "Expand search to related molecules and mechanisms; use analog-based inference",
        "triggers": [SpecialistDomain.LITERATURE, SpecialistDomain.REAL_WORLD_EVIDENCE],
    },
    {
        "category": "data",
        "description": "Data quality issues in public databases",
        "severity": RiskSeverity.MEDIUM,
        "likelihood_pct": 30.0,
        "impact": "Inconsistent evidence scoring; false positives",
        "mitigation": "Cross-validate across multiple sources; apply quality filters",
        "triggers": [SpecialistDomain.LITERATURE, SpecialistDomain.REAL_WORLD_EVIDENCE],
    },
    {
        "category": "execution",
        "description": "External API dependency failure (PubMed, ChEMBL, etc.)",
        "severity": RiskSeverity.HIGH,
        "likelihood_pct": 15.0,
        "impact": "Workflow failure or incomplete evidence",
        "mitigation": "Circuit breaker pattern with cached fallback data",
        "triggers": [SpecialistDomain.LITERATURE],
    },
    {
        "category": "execution",
        "description": "Compute resource exhaustion during graph prediction or deep learning",
        "severity": RiskSeverity.MEDIUM,
        "likelihood_pct": 20.0,
        "impact": "Workflow timeout; incomplete computation",
        "mitigation": "Governance limits enforced (max CPU, memory, cost); graceful degradation",
        "triggers": [SpecialistDomain.GRAPH_PREDICTION, SpecialistDomain.DEEP_LEARNING],
    },
    {
        "category": "scientific",
        "description": "Contradictory evidence across sources",
        "severity": RiskSeverity.MEDIUM,
        "likelihood_pct": 50.0,
        "impact": "Ambiguous conclusions; reduced confidence",
        "mitigation": "Contradiction register preserved; uncertainty statements included",
        "triggers": [SpecialistDomain.LITERATURE, SpecialistDomain.REAL_WORLD_EVIDENCE],
    },
    {
        "category": "scientific",
        "description": "Negative evidence suppressed or underrepresented",
        "severity": RiskSeverity.HIGH,
        "likelihood_pct": 25.0,
        "impact": "Publication bias; overconfidence in predictions",
        "mitigation": "Negative evidence explicitly preserved per QG-05; bias detection",
        "triggers": [SpecialistDomain.LITERATURE],
    },
    {
        "category": "scientific",
        "description": "Translational gap — preclinical evidence fails to translate",
        "severity": RiskSeverity.HIGH,
        "likelihood_pct": 60.0,
        "impact": "False positive predictions; wasted development resources",
        "mitigation": "Translational assessment with 9 dimensions; species translatability scoring",
        "triggers": [SpecialistDomain.TRANSLATIONAL],
    },
    {
        "category": "governance",
        "description": "Provenance chain incomplete or broken",
        "severity": RiskSeverity.CRITICAL,
        "likelihood_pct": 5.0,
        "impact": "Non-reproducible results; regulatory rejection",
        "mitigation": "SHA-256 provenance for every artifact; audit trail verification",
        "triggers": [SpecialistDomain.AUDIT],
    },
    {
        "category": "governance",
        "description": "Tenant isolation breach under concurrent workload",
        "severity": RiskSeverity.CRITICAL,
        "likelihood_pct": 2.0,
        "impact": "Data leakage; regulatory violation; loss of trust",
        "mitigation": "Tenant-scoped data stores; circuit breaker isolation; audit monitoring",
        "triggers": [],
    },
    {
        "category": "operational",
        "description": "Mission scope creep — requirements expand during execution",
        "severity": RiskSeverity.MEDIUM,
        "likelihood_pct": 35.0,
        "impact": "Extended timelines; resource overrun",
        "mitigation": "Scope boundaries defined at planning; change control process",
        "triggers": [],
    },
    {
        "category": "operational",
        "description": "Human review bottleneck — committee unavailable within SLA",
        "severity": RiskSeverity.MEDIUM,
        "likelihood_pct": 20.0,
        "impact": "Workflow stalled at review gate",
        "mitigation": "72-hour human review SLA; escalation path after 24 hours",
        "triggers": [SpecialistDomain.COMMITTEE_REVIEW],
    },
    {
        "category": "regulatory",
        "description": "Regulatory pathway uncertainty — guidance changes or is ambiguous",
        "severity": RiskSeverity.MEDIUM,
        "likelihood_pct": 15.0,
        "impact": "Suboptimal regulatory strategy recommendation",
        "mitigation": "Multiple pathway analysis; precedence search; uncertainty documented",
        "triggers": [SpecialistDomain.REGULATORY],
    },
]


class RiskIdentifier:
    """Identifies and catalogs risks for mission planning.

    Generates a risk register based on:
    - Mission class (some carry inherent risks)
    - Required specialist domains (each has domain-specific risks)
    - Pre-built risk templates with severity and mitigation
    """

    def identify_risks(
        self,
        mission_id: str,
        domains: list[SpecialistDomain],
        mission_class: MissionClass = MissionClass.CUSTOM_INVESTIGATION,
    ) -> RiskRegister:
        """Generate a complete risk register for a mission.

        Args:
            mission_id: The mission manifest ID
            domains: Required specialist domains
            mission_class: The mission classification

        Returns:
            RiskRegister with identified risks, severities, and mitigations
        """
        register = RiskRegister(mission_id=mission_id)

        for template in RISK_TEMPLATES:
            triggers = template.get("triggers", [])

            # Include risk if:
            # 1. No specific trigger domains (general risk)
            # 2. At least one trigger domain is in our domain set
            if not triggers or any(d in domains for d in triggers):
                risk = Risk(
                    description=template["description"],
                    category=template["category"],
                    severity=template["severity"],
                    likelihood_pct=template["likelihood_pct"],
                    impact=template["impact"],
                    mitigation=template["mitigation"],
                    affected_packages=[
                        d.value for d in domains
                        if d in triggers
                    ] if triggers else [],
                )
                register.add_risk(risk)

        # Mission-class-specific risks
        class_risks = self._class_specific_risks(mission_class)
        for risk_data in class_risks:
            risk = Risk(**risk_data)
            register.add_risk(risk)

        return register

    @staticmethod
    def _class_specific_risks(mission_class: MissionClass) -> list[dict]:
        """Get mission-class-specific risks."""
        risks_map: dict[MissionClass, list[dict]] = {
            MissionClass.DRUG_REPURPOSING: [
                {
                    "description": "Patent encumbrance on repurposing candidates",
                    "category": "regulatory",
                    "severity": RiskSeverity.MEDIUM,
                    "likelihood_pct": 30.0,
                    "impact": "Commercially non-viable candidates despite scientific merit",
                    "mitigation": "Patent landscape analysis integrated into portfolio phase",
                },
            ],
            MissionClass.MECHANISM_DISCOVERY: [
                {
                    "description": "Incomplete or incorrect pathway annotations",
                    "category": "scientific",
                    "severity": RiskSeverity.MEDIUM,
                    "likelihood_pct": 25.0,
                    "impact": "Misleading mechanism hypotheses",
                    "mitigation": "Cross-validate across multiple pathway databases",
                },
            ],
            MissionClass.SAFETY_ASSESSMENT: [
                {
                    "description": "Underreporting bias in adverse event databases",
                    "category": "scientific",
                    "severity": RiskSeverity.HIGH,
                    "likelihood_pct": 40.0,
                    "impact": "Underestimated safety risk",
                    "mitigation": "Use multiple safety databases; statistical correction for underreporting",
                },
            ],
        }
        return risks_map.get(mission_class, [])

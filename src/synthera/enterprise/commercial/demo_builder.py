"""Demo Builder — one-command hosted demonstration environment.

Creates ephemeral demo tenants with pre-loaded scientific scenarios,
sample data, and guided walkthrough paths. Zero engineering required.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from .commercial_types import (
    DemoConfig, DemoSession, DemoScenario,
)

# ── Pre-built demo datasets ──

DEMO_SCENARIOS: dict[DemoScenario, dict] = {
    DemoScenario.DRUG_REPURPOSING: {
        "title": "Drug Repurposing Discovery",
        "description": "Discover novel indications for existing approved drugs using AI-driven evidence synthesis across 15+ biomedical databases.",
        "target_molecule": "Metformin",
        "target_indication": "Type 2 Diabetes",
        "workflow_steps": [
            "Target intake and normalization",
            "Multi-source literature mining (PubMed, ChEMBL, ClinicalTrials.gov)",
            "Molecular mechanism analysis (TDC, TxGNN, DeepChem)",
            "Real-world evidence synthesis",
            "Translational assessment",
            "Portfolio prioritization",
            "Executive summary report generation",
        ],
        "expected_outputs": [
            "Prioritized list of 5-10 repurposing candidates",
            "Confidence-scored evidence package per candidate",
            "Mechanism-of-action maps",
            "Regulatory strategy assessment",
            "Board-ready executive dossier (PDF)",
        ],
        "demo_duration_minutes": 25,
        "key_talking_points": [
            "15+ integrated biomedical databases in a single workflow",
            "AI-driven evidence synthesis with confidence scoring",
            "Full audit trail and provenance chain",
            "Board-ready reports in minutes, not weeks",
            "FDA/EMA regulatory strategy alignment",
        ],
    },
    DemoScenario.MECHANISM_DISCOVERY: {
        "title": "Mechanism of Action Discovery",
        "description": "Uncover molecular mechanisms using graph neural networks and deep learning across drug-target-disease networks.",
        "target_molecule": "Aspirin",
        "target_indication": "Colorectal Cancer Prevention",
        "workflow_steps": [
            "Molecular target identification",
            "Pathway enrichment analysis",
            "Drug-target interaction prediction (TxGNN)",
            "Deep learning property prediction (DeepChem)",
            "Cross-species translational mapping",
            "Mechanism evidence compilation",
        ],
        "expected_outputs": [
            "Mechanism-of-action map with confidence scores",
            "Novel target identification",
            "Pathway-level insights",
            "Comparative analysis against known mechanisms",
        ],
        "demo_duration_minutes": 20,
        "key_talking_points": [
            "Graph neural networks for drug-target prediction",
            "Deep learning molecular property prediction",
            "Cross-species translational evidence",
            "Full reproducibility and audit trail",
        ],
    },
    DemoScenario.PORTFOLIO_PRIORITIZATION: {
        "title": "R&D Portfolio Prioritization",
        "description": "Rank and prioritize your entire drug candidate portfolio using multi-dimensional evidence scoring across 9 scientific dimensions.",
        "target_molecule": "Portfolio (5 candidates)",
        "target_indication": "Oncology",
        "workflow_steps": [
            "Batch candidate intake",
            "Multi-dimensional evidence scoring",
            "Comparative ranking generation",
            "Risk-adjusted portfolio analysis",
            "Resource allocation optimization",
            "Executive portfolio dashboard",
        ],
        "expected_outputs": [
            "Ranked portfolio with confidence intervals",
            "Risk-adjusted NPV estimates per candidate",
            "Resource allocation recommendations",
            "Go/no-go decision support",
        ],
        "demo_duration_minutes": 20,
        "key_talking_points": [
            "Evidence-based portfolio decisions in hours",
            "9 scientific dimensions scored per candidate",
            "Risk-adjusted NPV built in",
            "Audit-ready decision documentation",
        ],
    },
    DemoScenario.EVIDENCE_SYNTHESIS: {
        "title": "Comprehensive Evidence Synthesis",
        "description": "Synthesize evidence across clinical trials, real-world data, preclinical studies, and molecular data into a unified scientific dossier.",
        "target_molecule": "Semaglutide",
        "target_indication": "Obesity",
        "workflow_steps": [
            "Systematic literature search",
            "Clinical trial evidence extraction",
            "Real-world evidence integration",
            "Preclinical-to-clinical translational mapping",
            "Contradiction detection and resolution",
            "Evidence dossier generation",
        ],
        "expected_outputs": [
            "Comprehensive evidence dossier (PDF/DOCX/JSON)",
            "Evidence quality scoring per source",
            "Contradiction register with resolution status",
            "Uncertainty quantification",
        ],
        "demo_duration_minutes": 25,
        "key_talking_points": [
            "Evidence from 15+ databases synthesized automatically",
            "Contradictions preserved, not hidden",
            "Uncertainty quantified at every step",
            "Regulator-ready output format",
        ],
    },
    DemoScenario.REGULATORY_STRATEGY: {
        "title": "Regulatory Strategy Assessment",
        "description": "Generate FDA/EMA-aligned regulatory strategy assessments with evidence packages formatted for submission readiness.",
        "target_molecule": "Novel Candidate X",
        "target_indication": "Rare Disease",
        "workflow_steps": [
            "Regulatory pathway mapping (FDA, EMA, PMDA)",
            "Evidence gap analysis",
            "Precedence search (approved drugs in class)",
            "Orphan drug designation assessment",
            "Regulatory strategy report generation",
        ],
        "expected_outputs": [
            "Regulatory pathway recommendation",
            "Evidence gap report with remediation plan",
            "Orphan designation eligibility assessment",
            "Submission-ready evidence package structure",
        ],
        "demo_duration_minutes": 20,
        "key_talking_points": [
            "FDA/EMA/PMDA pathway analysis built in",
            "Evidence gap detection — find what's missing",
            "Precedent analysis from approved drugs",
            "Submission-ready formatting",
        ],
    },
    DemoScenario.COMPETITIVE_INTELLIGENCE: {
        "title": "Competitive Intelligence Dashboard",
        "description": "Monitor competitor pipelines, clinical trial progress, patent landscapes, and emerging science in your therapeutic area.",
        "target_molecule": "Therapeutic Area Scan",
        "target_indication": "Alzheimer's Disease",
        "workflow_steps": [
            "Competitor pipeline discovery",
            "Clinical trial progress tracking",
            "Patent landscape analysis",
            "Emerging science monitoring",
            "Competitive positioning report",
        ],
        "expected_outputs": [
            "Competitor landscape map",
            "Clinical trial timeline comparison",
            "Patent expiration / opportunity analysis",
            "Strategic positioning recommendations",
        ],
        "demo_duration_minutes": 15,
        "key_talking_points": [
            "Full competitive landscape in one view",
            "Real-time clinical trial tracking",
            "Patent strategy intelligence",
            "Always current — continuously updated data",
        ],
    },
}


class DemoBuilder:
    """Builds and manages hosted demonstration environments.

    Creates ephemeral, branded demo tenants with pre-loaded datasets
    and guided walkthrough scenarios. One-command launch, zero
    engineering intervention required.
    """

    def __init__(self):
        self._active_sessions: dict[str, DemoSession] = {}

    # ── Demo Creation ──

    def create_demo(
        self,
        scenario: DemoScenario = DemoScenario.DRUG_REPURPOSING,
        custom_config: DemoConfig | None = None,
    ) -> DemoSession:
        """Create a new demo session and tenant.

        Args:
            scenario: Which demo scenario to use
            custom_config: Optional custom configuration

        Returns:
            Active DemoSession ready for the customer
        """
        if custom_config:
            config = custom_config
        else:
            scenario_data = DEMO_SCENARIOS.get(scenario, DEMO_SCENARIOS[DemoScenario.DRUG_REPURPOSING])
            config = DemoConfig(
                scenario=scenario,
                target_molecule=scenario_data["target_molecule"],
                target_indication=scenario_data["target_indication"],
            )

        now = datetime.now(timezone.utc)
        session = DemoSession(
            config=config,
            started_at=now.isoformat(),
            expires_at=(now + timedelta(minutes=config.time_limit_minutes)).isoformat(),
            tenant_id=f"{config.tenant_prefix}-{uuid4().hex[:8]}",
            landing_url=f"https://demo.synthera.ai/{config.tenant_prefix}-{uuid4().hex[:8]}",
            admin_credentials={
                "username": f"demo-admin-{uuid4().hex[:4]}",
                "password": uuid4().hex[:16],
            },
        )

        self._active_sessions[session.session_id] = session
        return session

    def create_branded_demo(
        self,
        organization_name: str,
        logo_url: str = "",
        primary_color: str = "#2563EB",
        scenario: DemoScenario = DemoScenario.DRUG_REPURPOSING,
    ) -> DemoSession:
        """Create a branded demo for a specific prospect.

        The demo environment is customized with the prospect's branding,
        making it feel like their own platform.
        """
        config = DemoConfig(
            scenario=scenario,
            branding_enabled=True,
            tenant_prefix=organization_name.lower().replace(" ", "-")[:20],
        )
        session = self.create_demo(scenario=scenario, custom_config=config)
        session.config.target_molecule = DEMO_SCENARIOS.get(
            scenario, DEMO_SCENARIOS[DemoScenario.DRUG_REPURPOSING]
        )["target_molecule"]
        return session

    # ── Demo Management ──

    def get_session(self, session_id: str) -> DemoSession:
        """Get an active demo session."""
        if session_id not in self._active_sessions:
            raise KeyError(f"Demo session '{session_id}' not found")
        return self._active_sessions[session_id]

    def end_demo(self, session_id: str) -> None:
        """End and clean up a demo session."""
        session = self._active_sessions.pop(session_id, None)
        if session:
            session.active = False

    def extend_demo(self, session_id: str, additional_minutes: int = 30) -> DemoSession:
        """Extend a demo session."""
        session = self.get_session(session_id)
        current_expiry = datetime.fromisoformat(session.expires_at)
        session.expires_at = (current_expiry + timedelta(minutes=additional_minutes)).isoformat()
        return session

    def get_active_demos(self) -> list[dict]:
        """List all active demo sessions."""
        return [s.to_dict() for s in self._active_sessions.values() if s.active]

    def cleanup_expired(self) -> int:
        """Clean up expired demo sessions. Returns count of cleaned sessions."""
        now = datetime.now(timezone.utc)
        expired = []
        for sid, session in self._active_sessions.items():
            try:
                expiry = datetime.fromisoformat(session.expires_at)
                if expiry < now:
                    expired.append(sid)
            except (ValueError, TypeError):
                expired.append(sid)

        for sid in expired:
            self._active_sessions.pop(sid, None)
        return len(expired)

    # ── Scenario Data ──

    def get_scenario_metadata(self, scenario: DemoScenario) -> dict:
        """Get metadata and talking points for a demo scenario."""
        return DEMO_SCENARIOS.get(scenario, DEMO_SCENARIOS[DemoScenario.DRUG_REPURPOSING])

    def list_scenarios(self) -> list[dict]:
        """List all available demo scenarios."""
        return [
            {
                "scenario": s.value,
                "title": data["title"],
                "duration_minutes": data["demo_duration_minutes"],
                "description": data["description"],
            }
            for s, data in DEMO_SCENARIOS.items()
        ]

    def get_demo_script(self, scenario: DemoScenario) -> str:
        """Generate a guided demo script for a scenario."""
        data = DEMO_SCENARIOS.get(scenario, DEMO_SCENARIOS[DemoScenario.DRUG_REPURPOSING])
        steps = data["workflow_steps"]
        talking = data["key_talking_points"]

        script_lines = [
            f"# Demo Script: {data['title']}",
            f"**Duration:** {data['demo_duration_minutes']} minutes",
            f"**Scenario:** {data['target_molecule']} → {data['target_indication']}",
            "",
            "## Walkthrough",
        ]
        for i, step in enumerate(steps, 1):
            script_lines.append(f"{i}. {step}")

        script_lines.append("")
        script_lines.append("## Key Talking Points")
        for tp in talking:
            script_lines.append(f"- {tp}")

        script_lines.append("")
        script_lines.append("## Expected Outputs")
        for output in data["expected_outputs"]:
            script_lines.append(f"- {output}")

        return "\n".join(script_lines)

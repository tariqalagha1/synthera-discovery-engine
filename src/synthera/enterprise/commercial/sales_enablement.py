"""Sales Enablement — battle cards, FAQs, competitive positioning.

Generates sales-ready materials: battle cards against competitors,
FAQ responses for common objections, and competitive positioning
for Synthera's target market.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .commercial_types import BattleCard, SalesFAQ


# ── Pre-built Battle Cards ──

BATTLE_CARDS: dict[str, BattleCard] = {
    "manual_consulting": BattleCard(
        competitor_name="Manual Consulting / In-House Teams",
        competitor_strengths=[
            "Established processes",
            "Deep domain expertise",
            "Full control over methodology",
        ],
        competitor_weaknesses=[
            "6-18 month cycle times",
            "High cost per candidate ($2M+)",
            "Limited evidence breadth (3-5 sources)",
            "Inconsistent methodology across teams",
            "No audit trail or reproducibility",
        ],
        synthera_advantages=[
            "15+ databases integrated in a single workflow",
            "Results in hours, not months",
            "Complete audit trail and provenance chain",
            "Reproducible, consistent methodology every time",
            "Board-ready reports generated automatically",
        ],
        objection_handling={
            "We already have a team for this": "Synthera amplifies your team — they focus on strategic decisions while the platform handles evidence gathering and synthesis. Your scientists become 3x more productive.",
            "Our methodology is proprietary": "Synthera is configurable, not opinionated. Your scoring policies, evidence weights, and decision criteria are fully customizable. The platform enforces your methodology.",
            "We need control over the process": "Synthera provides full control — custom scoring, configurable gates, human review checkpoints. You define the rules; the platform executes them.",
        },
        win_themes=[
            "Speed-to-insight: 60-80% faster than manual processes",
            "Evidence breadth: 15+ sources vs. 3-5 manually",
            "Reproducibility: every result is traceable and repeatable",
            "Cost efficiency: 50-70% reduction in cost per candidate",
        ],
    ),
    "benevolent_ai": BattleCard(
        competitor_name="BenevolentAI",
        competitor_strengths=[
            "Strong brand in AI drug discovery",
            "Proprietary knowledge graph",
            "Internal drug pipeline validates approach",
        ],
        competitor_weaknesses=[
            "Focused primarily on internal pipeline",
            "Platform access is limited/opaque",
            "No multi-tenant SaaS offering",
            "Limited to their curated data sources",
            "No regulatory strategy module",
        ],
        synthera_advantages=[
            "Multi-tenant SaaS — your data stays yours",
            "15+ public and licensable data sources",
            "Full regulatory strategy assessment built in",
            "Configurable to your therapeutic area and methodology",
            "Evidence provenance and audit trail for every result",
        ],
        objection_handling={
            "BenevolentAI has a validated pipeline": "Validation is great — for their pipeline. Synthera validates YOUR candidates using YOUR methodology. We don't compete with our customers.",
            "Their knowledge graph is proprietary": "Synthera integrates more data sources (15+) and lets you add your own. No black boxes — every evidence source is traceable.",
        },
        win_themes=[
            "Customer-first: we don't compete with our own pipeline",
            "Data sovereignty: your data, your models, your results",
            "Regulatory readiness: built-in FDA/EMA strategy assessment",
        ],
    ),
    "atomwise": BattleCard(
        competitor_name="Atomwise",
        competitor_strengths=[
            "Strong computational chemistry focus",
            "Structure-based drug design capability",
            "Large pharma partnerships validate approach",
        ],
        competitor_weaknesses=[
            "Narrow focus on structure-based screening",
            "No real-world evidence integration",
            "No regulatory strategy module",
            "Limited to molecular docking paradigm",
            "Service model, not self-service SaaS",
        ],
        synthera_advantages=[
            "Multi-modal evidence: molecular + clinical + real-world",
            "Full translational assessment pipeline",
            "Self-service platform — no wait for results",
            "Evidence synthesis across all modalities",
            "Portfolio-level analysis, not just single-target",
        ],
        objection_handling={
            "Atomwise has big pharma deals": "Large pharma partnerships validate the AI approach — but Synthera makes the same capabilities accessible to every organization, not just the top 10.",
            "We need structure-based screening": "Synthera integrates molecular docking and property prediction (DeepChem, TDC) alongside clinical evidence, RWE, and literature — multi-modal is more predictive than any single approach.",
        },
        win_themes=[
            "Multi-modal: molecular + clinical + real-world in one platform",
            "Self-service: results in hours, not weeks of waiting",
            "Enterprise SaaS: deploy to your whole team, not per-project",
        ],
    ),
    "schrodinger": BattleCard(
        competitor_name="Schrödinger",
        competitor_strengths=[
            "Gold-standard physics-based modeling",
            "Deep computational chemistry expertise",
            "Enterprise-grade software maturity",
        ],
        competitor_weaknesses=[
            "Physics-only approach misses clinical/RWE signals",
            "Very high cost per seat ($100K+)",
            "Requires specialized computational chemists",
            "No evidence synthesis or literature integration",
            "No regulatory strategy assessment",
        ],
        synthera_advantages=[
            "Multi-modal evidence beyond just physics",
            "Accessible to domain scientists, not just computational experts",
            "10-50x lower cost per seat",
            "Full workflow from evidence to regulatory strategy",
            "Automated report generation for stakeholders",
        ],
        objection_handling={
            "Our scientists trust physics-based methods": "Physics is essential — and Synthera integrates molecular docking and property prediction. But the strongest evidence comes from multiple modalities: molecular + clinical + real-world. Synthera layers them all.",
            "Schrdinger is the industry standard": "For computational chemistry, yes. For end-to-end drug discovery decision support, Synthera is the standard — combining physics with clinical evidence, RWE, and regulatory strategy.",
        },
        win_themes=[
            "Accessible AI: usable by domain scientists, not just computational experts",
            "Complete workflow: evidence-to-decision in one platform",
            "Cost-effective: 10-50x lower cost per seat",
        ],
    ),
    "excel_manual": BattleCard(
        competitor_name="Excel / Manual Spreadsheet Analysis",
        competitor_strengths=[
            "Familiar tool — no training needed",
            "No additional cost",
            "Full flexibility in methodology",
        ],
        competitor_weaknesses=[
            "Cannot integrate 15+ data sources automatically",
            "No reproducibility or audit trail",
            "Human error and bias risks",
            "Cannot scale beyond a few candidates",
            "Weeks to produce a single dossier",
            "No AI/ML-driven evidence synthesis",
        ],
        synthera_advantages=[
            "Automated evidence integration from 15+ sources",
            "Complete reproducibility and audit trail",
            "AI-driven evidence scoring with confidence intervals",
            "Scale to hundreds of candidates simultaneously",
            "Dossier generation in minutes, not weeks",
        ],
        objection_handling={
            "We've always done it this way": "Your scientists' expertise is invaluable — but gathering and synthesizing evidence manually is not the best use of their time. Synthera automates the gathering so they can focus on the strategic decisions only they can make.",
            "It's free": "Excel is free, but the hidden costs are enormous: weeks of scientist time per candidate, inconsistent methodology, and missed opportunities from limited evidence coverage. Synthera pays for itself in the first month.",
        },
        win_themes=[
            "Scale: analyze hundreds of candidates, not a handful",
            "Speed: dossiers in minutes, not weeks",
            "Quality: AI-driven scoring with full audit trail",
            "ROI: pays for itself in the first month of usage",
        ],
    ),
}


SALES_FAQS: list[SalesFAQ] = [
    SalesFAQ(
        category="product",
        question="How is Synthera different from other AI drug discovery platforms?",
        answer="Synthera is the only platform that combines 15+ biomedical databases, AI-driven evidence synthesis, regulatory strategy assessment, and board-ready report generation in a single, self-service SaaS platform. Unlike competitors who focus on a single modality (molecular docking, knowledge graphs, or literature), Synthera integrates all evidence types and produces auditable, reproducible outputs.",
        target_persona="VP R&D",
    ),
    SalesFAQ(
        category="product",
        question="What data sources does Synthera integrate?",
        answer="Synthera integrates PubMed, ChEMBL, ClinicalTrials.gov, DrugBank, FAERS, UniProt, OpenTargets, and 8+ additional biomedical databases. You can also add proprietary internal data sources. All data integrations are documented with provenance metadata.",
        target_persona="Data Scientist",
    ),
    SalesFAQ(
        category="security",
        question="How do you ensure data security and compliance?",
        answer="Synthera provides complete tenant isolation — your data never mixes with other customers. We support SSO (Okta, Azure AD, Ping Identity, Google Workspace, OneLogin, JumpCloud), role-based access control, full audit trails, and SHA-256 provenance chains. The platform is certified production-resilient with circuit breakers, auto-recovery, and SLA compliance verification.",
        target_persona="CISO",
    ),
    SalesFAQ(
        category="pricing",
        question="How much does Synthera cost?",
        answer="Synthera offers four tiers: Trial (free, 500 units), Academic ($2,500/yr, 5,000 units), Professional ($50,000/yr, 10,000 units), and Enterprise (custom pricing, 50,000+ units). Most customers start with a free 8-week pilot that demonstrates clear ROI — typically 10-50x return on investment.",
        target_persona="VP Finance",
    ),
    SalesFAQ(
        category="pilot",
        question="What does the pilot program involve?",
        answer="Our 8-week pilot program includes: dedicated tenant provisioning, SSO setup, 3-5 user accounts, data loading support, workflow configuration, weekly check-ins, and an executive results presentation. The pilot is designed to demonstrate measurable ROI within the pilot period, with zero engineering effort required from your team.",
        target_persona="VP R&D",
    ),
    SalesFAQ(
        category="technical",
        question="Can we integrate Synthera with our existing tools?",
        answer="Yes. Synthera provides a full REST API, JSON export, PDF/DOCX report generation, and SSO integration with major identity providers. Data can be imported in standard formats and exported for downstream analysis. We also support custom scoring policies and configurable data retention rules.",
        target_persona="IT Director",
    ),
    SalesFAQ(
        category="scientific",
        question="How do you handle scientific uncertainty?",
        answer="Synthera preserves uncertainty rather than hiding it. Every result includes confidence scores, uncertainty statements, contradiction registers, and provenance references. Negative evidence is preserved alongside positive findings. This is a core governance principle — we believe scientists need the full picture, not a black-box answer.",
        target_persona="Chief Scientific Officer",
    ),
    SalesFAQ(
        category="compliance",
        question="Is Synthera suitable for regulatory submissions?",
        answer="Synthera generates evidence packages and dossiers formatted for FDA/EMA regulatory strategy assessment. All outputs include complete provenance chains, audit references, and reproducibility metadata. While Synthera does not replace regulatory expertise, it dramatically accelerates evidence compilation and ensures every claim is traceable to its source.",
        target_persona="Regulatory Affairs",
    ),
    SalesFAQ(
        category="implementation",
        question="How long does implementation take?",
        answer="Standard tenant provisioning and SSO setup takes less than 1 business day. Most customers are running their first workflow within the first week. The self-service onboarding wizard guides administrators through the complete setup process with no engineering support required.",
        target_persona="IT Director",
    ),
    SalesFAQ(
        category="support",
        question="What support do you provide?",
        answer="All plans include documentation, onboarding tutorials, and operational runbooks. Professional and Enterprise plans include dedicated customer success management, quarterly business reviews, and SLA-backed support with 4-hour response times for critical issues.",
        target_persona="VP R&D",
    ),
]


class SalesEnablement:
    """Sales enablement materials generator.

    Provides pre-built battle cards, FAQ responses, competitive
    positioning, and objection handling for the Synthera sales
    process.
    """

    def __init__(self):
        self._battle_cards = dict(BATTLE_CARDS)
        self._faqs = list(SALES_FAQS)

    # ── Battle Cards ──

    def get_battle_card(self, competitor_key: str) -> BattleCard:
        """Get a pre-built battle card for a competitor."""
        if competitor_key not in self._battle_cards:
            raise KeyError(f"Battle card for '{competitor_key}' not found. "
                           f"Available: {list(self._battle_cards.keys())}")
        return self._battle_cards[competitor_key]

    def list_battle_cards(self) -> list[dict]:
        """List all available battle cards."""
        return [
            {"key": key, "competitor": card.competitor_name}
            for key, card in self._battle_cards.items()
        ]

    def get_objection_response(self, competitor_key: str, objection: str) -> str | None:
        """Get the response to a specific objection for a competitor."""
        card = self.get_battle_card(competitor_key)
        return card.objection_handling.get(objection)

    def add_custom_battle_card(self, key: str, card: BattleCard) -> None:
        """Add a custom battle card for a new competitor."""
        self._battle_cards[key] = card

    # ── FAQs ──

    def get_faqs(self, category: str | None = None, persona: str | None = None) -> list[dict]:
        """Get FAQs, optionally filtered by category or persona."""
        result = self._faqs
        if category:
            result = [f for f in result if f.category == category]
        if persona:
            result = [f for f in result if f.target_persona == persona]
        return [f.to_dict() for f in result]

    def search_faqs(self, query: str) -> list[dict]:
        """Search FAQs by keyword."""
        q = query.lower()
        return [
            f.to_dict() for f in self._faqs
            if q in f.question.lower() or q in f.answer.lower()
        ]

    def add_faq(self, faq: SalesFAQ) -> None:
        """Add a custom FAQ entry."""
        self._faqs.append(faq)

    # ── Sales Collateral ──

    def generate_sales_one_pager(self) -> str:
        """Generate a one-page sales summary."""
        return """# Synthera: AI-Powered Drug Discovery Decision Support

## What We Do
Synthera transforms drug discovery decision-making by integrating 15+ biomedical databases, AI-driven evidence synthesis, and regulatory strategy assessment into a single self-service platform.

## Key Capabilities
- **Multi-Source Evidence Integration:** PubMed, ChEMBL, ClinicalTrials.gov, DrugBank, FAERS, and more
- **AI-Driven Analysis:** Graph neural networks, deep learning, and statistical evidence scoring
- **Regulatory Strategy:** FDA/EMA pathway mapping and evidence gap analysis
- **Board-Ready Reports:** PDF/DOCX/JSON dossiers generated in minutes
- **Complete Audit Trail:** SHA-256 provenance chain for every result

## Why Synthera
- **60-80% faster** evidence synthesis than manual processes
- **15+ data sources** integrated vs. 3-5 manually
- **10-50x ROI** typically demonstrated within the first quarter
- **Zero engineering required** for deployment and onboarding

## Pilot Program
Free 8-week pilot with dedicated tenant, SSO, and full platform access. Demonstrate measurable ROI before committing.

## Pricing
- Trial: Free (500 units)
- Academic: $2,500/yr
- Professional: $50,000/yr
- Enterprise: Custom pricing

**Contact:** pilot@synthera.ai | **Demo:** demo.synthera.ai
"""

    def generate_positioning_statement(self) -> str:
        """Generate the Synthera positioning statement."""
        return (
            "For pharmaceutical R&D and biotech organizations struggling with "
            "slow, inconsistent, and expensive drug discovery decision-making, "
            "Synthera is the AI-powered evidence synthesis platform that "
            "integrates 15+ biomedical databases into a single workflow, "
            "producing board-ready scientific dossiers with complete audit trails "
            "in minutes instead of months. Unlike narrow AI drug discovery tools "
            "that focus on a single modality, Synthera combines molecular, clinical, "
            "and real-world evidence with regulatory strategy assessment — "
            "all in a self-service SaaS platform that requires zero engineering."
        )

    @staticmethod
    def generate_value_proposition(use_case: str = "drug_repurposing") -> str:
        """Generate a use-case-specific value proposition."""
        propositions = {
            "drug_repurposing": "Identify 5-10 high-confidence repurposing candidates from 15+ databases in under 30 minutes — a process that typically takes 3-6 months and costs $500K+ per candidate manually.",
            "mechanism_discovery": "Map complete mechanism-of-action pathways using graph neural networks across drug-target-disease networks — discover what your competitors miss.",
            "portfolio_prioritization": "Rank your entire portfolio of 20+ candidates with evidence-based, risk-adjusted scoring in hours — make go/no-go decisions with confidence and auditability.",
            "evidence_synthesis": "Generate regulator-ready evidence dossiers with complete provenance chains from 15+ databases — reduce evidence compilation time by 75%.",
            "regulatory_strategy": "Map FDA/EMA regulatory pathways, identify evidence gaps, and assess orphan drug eligibility — all before your next regulatory meeting.",
            "competitive_intelligence": "Monitor competitor pipelines, clinical trial progress, and patent landscapes in real-time — stay ahead of the competitive curve.",
        }
        return propositions.get(use_case, propositions["drug_repurposing"])

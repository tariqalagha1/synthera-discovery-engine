"""Scope Definer — defines mission objectives, boundaries, and success criteria.

Translates classified missions into scoped execution boundaries.
Every mission gets: objectives, scope boundaries, success criteria,
expected artifacts, committee reviews, and governance gates.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from typing import Any

from .planning_types import (
    MissionClass, SpecialistDomain, CommitteeType,
)


# ── Scope Templates per Mission Class ──

SCOPE_TEMPLATES: dict[MissionClass, dict] = {
    MissionClass.DRUG_REPURPOSING: {
        "objectives": [
            "Identify novel therapeutic indications for the target molecule",
            "Compile evidence from 15+ biomedical databases",
            "Score and rank repurposing candidates by confidence",
            "Generate regulatory-grade evidence dossier",
        ],
        "scope_boundaries": [
            "Focused on approved/existing drugs only",
            "Evidence from public biomedical databases",
            "No de novo drug design or synthesis",
            "Computational prediction only — no wet lab validation",
        ],
        "success_criteria": [
            "Identify >= 3 novel repurposing candidates with confidence > 0.6",
            "Evidence diversity >= 3 source classes",
            "Reproducibility score >= 0.70",
            "Complete audit trail with SHA-256 provenance",
        ],
        "expected_artifacts": [
            "evidence_map.json",
            "repurposing_candidates.json",
            "mechanism_summary.json",
            "translational_assessment.json",
            "regulatory_strategy.json",
            "executive_dossier.pdf",
        ],
        "committee_reviews": [CommitteeType.SCIENTIFIC_REVIEW],
        "governance_gates": [
            "QG-03 Provenance",
            "QG-04 Evidence Diversity",
            "QG-05 Negative Evidence",
            "QG-08 Scientific Review",
        ],
    },
    MissionClass.MECHANISM_DISCOVERY: {
        "objectives": [
            "Elucidate molecular mechanism of action for the target",
            "Map drug-target-disease interaction networks",
            "Identify novel pathway connections",
            "Generate mechanism evidence package",
        ],
        "scope_boundaries": [
            "Computational prediction only",
            "Public biomedical databases",
            "No experimental validation",
        ],
        "success_criteria": [
            "Map >= 5 mechanism pathways with confidence > 0.6",
            "Pathway enrichment accuracy >= 80%",
            "Cross-validation across >= 3 modalities",
            "Complete provenance chain",
        ],
        "expected_artifacts": [
            "mechanism_map.json",
            "pathway_analysis.json",
            "target_prediction.json",
            "mechanism_dossier.pdf",
        ],
        "committee_reviews": [CommitteeType.SCIENTIFIC_REVIEW],
        "governance_gates": [
            "QG-03 Provenance",
            "QG-05 Negative Evidence",
            "QG-07 Mechanism Validation",
            "QG-08 Scientific Review",
        ],
    },
    MissionClass.PORTFOLIO_PRIORITIZATION: {
        "objectives": [
            "Rank drug candidates by multi-dimensional evidence score",
            "Generate risk-adjusted portfolio analysis",
            "Provide go/no-go decision support",
            "Optimize resource allocation across candidates",
        ],
        "scope_boundaries": [
            "Existing candidate portfolio only",
            "Evidence from completed workflows",
            "No new data generation",
        ],
        "success_criteria": [
            "Rank >= 10 candidates with confidence intervals",
            "Evidence-scoring correlation >= 0.85 with expert review",
            "Risk-adjusted NPV estimates per candidate",
            "Complete audit trail for all decisions",
        ],
        "expected_artifacts": [
            "portfolio_ranking.json",
            "risk_adjusted_analysis.json",
            "resource_allocation.json",
            "portfolio_dashboard.pdf",
        ],
        "committee_reviews": [CommitteeType.PORTFOLIO_REVIEW],
        "governance_gates": [
            "QG-03 Provenance",
            "QG-06 Reproducibility",
            "QG-09 Portfolio Review",
        ],
    },
    MissionClass.EVIDENCE_SYNTHESIS: {
        "objectives": [
            "Synthesize all available evidence for the target",
            "Compile evidence from clinical, preclinical, and molecular sources",
            "Detect and preserve contradictions",
            "Generate comprehensive evidence dossier",
        ],
        "scope_boundaries": [
            "Public biomedical databases",
            "Published literature and clinical trial records",
            "No proprietary data unless uploaded by customer",
        ],
        "success_criteria": [
            "Cover >= 10 evidence sources",
            "Evidence quality score >= 0.8 across sources",
            "Contradiction detection rate >= 95%",
            "Complete provenance for every evidence item",
        ],
        "expected_artifacts": [
            "evidence_map.json",
            "contradiction_register.json",
            "evidence_quality_report.json",
            "evidence_dossier.pdf",
        ],
        "committee_reviews": [],
        "governance_gates": [
            "QG-03 Provenance",
            "QG-04 Evidence Diversity",
            "QG-05 Negative Evidence",
            "QG-06 Reproducibility",
        ],
    },
    MissionClass.REGULATORY_STRATEGY: {
        "objectives": [
            "Map regulatory pathways (FDA, EMA, PMDA)",
            "Identify evidence gaps for submission readiness",
            "Assess orphan drug and expedited pathway eligibility",
            "Generate regulatory strategy report",
        ],
        "scope_boundaries": [
            "Regulatory guidance documents and precedents",
            "No legal advice — strategic assessment only",
            "Based on publicly available regulatory data",
        ],
        "success_criteria": [
            "Regulatory pathway recommendation with rationale",
            "Evidence gap analysis with remediation timeline",
            "Orphan designation eligibility assessment",
            "All assessments traceable to regulatory guidance",
        ],
        "expected_artifacts": [
            "regulatory_pathway.json",
            "evidence_gaps.json",
            "orphan_assessment.json",
            "regulatory_strategy_report.pdf",
        ],
        "committee_reviews": [CommitteeType.REGULATORY_REVIEW],
        "governance_gates": [
            "QG-03 Provenance",
            "QG-08 Scientific Review",
            "QG-10 Regulatory Readiness",
        ],
    },
    MissionClass.COMPETITIVE_INTELLIGENCE: {
        "objectives": [
            "Map competitor pipelines in the target therapeutic area",
            "Track clinical trial progress and milestones",
            "Analyze patent landscape and IP opportunities",
            "Generate competitive positioning report",
        ],
        "scope_boundaries": [
            "Public information only",
            "No proprietary competitor data",
            "Based on published clinical trials and patents",
        ],
        "success_criteria": [
            "Competitor landscape covering >= 10 organizations",
            "Clinical trial timeline comparison for top 5 competitors",
            "Patent expiration and opportunity analysis",
            "All data traceable to public sources",
        ],
        "expected_artifacts": [
            "competitor_landscape.json",
            "clinical_trial_tracker.json",
            "patent_analysis.json",
            "competitive_positioning_report.pdf",
        ],
        "committee_reviews": [],
        "governance_gates": [
            "QG-03 Provenance",
            "QG-04 Evidence Diversity",
        ],
    },
    MissionClass.TARGET_IDENTIFICATION: {
        "objectives": [
            "Identify novel druggable targets for the indication",
            "Score targets by novelty, druggability, and evidence",
            "Generate target shortlist with mechanism hypotheses",
        ],
        "scope_boundaries": [
            "Computational prediction only",
            "Public databases and literature",
        ],
        "success_criteria": [
            "Identify >= 5 novel targets",
            "Druggability assessment for each target",
            "Evidence support from >= 3 modalities",
        ],
        "expected_artifacts": [
            "target_candidates.json",
            "druggability_assessment.json",
            "target_dossier.pdf",
        ],
        "committee_reviews": [CommitteeType.SCIENTIFIC_REVIEW],
        "governance_gates": [
            "QG-03 Provenance",
            "QG-08 Scientific Review",
        ],
    },
    MissionClass.BIOMARKER_DISCOVERY: {
        "objectives": [
            "Identify candidate biomarkers for the target indication",
            "Assess prognostic, diagnostic, and predictive value",
            "Generate biomarker evidence package",
        ],
        "scope_boundaries": [
            "Computational prediction only",
            "Public omics and clinical databases",
        ],
        "success_criteria": [
            "Identify >= 3 candidate biomarkers",
            "Evidence support from >= 2 modalities",
            "Clinical relevance assessment for each biomarker",
        ],
        "expected_artifacts": [
            "biomarker_candidates.json",
            "clinical_relevance.json",
            "biomarker_dossier.pdf",
        ],
        "committee_reviews": [CommitteeType.SCIENTIFIC_REVIEW],
        "governance_gates": [
            "QG-03 Provenance",
            "QG-08 Scientific Review",
        ],
    },
    MissionClass.SAFETY_ASSESSMENT: {
        "objectives": [
            "Compile safety signals for the target molecule",
            "Analyze adverse event patterns from real-world data",
            "Identify potential drug-drug interactions",
            "Generate safety evidence package",
        ],
        "scope_boundaries": [
            "Public safety databases (FAERS, VigiBase)",
            "Published literature on adverse events",
            "No clinical trial data analysis",
        ],
        "success_criteria": [
            "Safety signal detection for >= 5 AE categories",
            "Disproportionality analysis with statistical significance",
            "Drug-drug interaction screening for common co-prescriptions",
            "Complete provenance for all safety signals",
        ],
        "expected_artifacts": [
            "safety_signals.json",
            "ae_analysis.json",
            "drug_interaction_screen.json",
            "safety_dossier.pdf",
        ],
        "committee_reviews": [CommitteeType.SAFETY_REVIEW],
        "governance_gates": [
            "QG-03 Provenance",
            "QG-05 Negative Evidence",
            "QG-08 Scientific Review",
        ],
    },
    MissionClass.CUSTOM_INVESTIGATION: {
        "objectives": [
            "Execute the defined scientific investigation",
            "Compile evidence from relevant domains",
            "Generate a complete evidence package",
        ],
        "scope_boundaries": [
            "As defined by the requesting party",
            "Evidence from available data sources",
        ],
        "success_criteria": [
            "All requested domains executed",
            "Complete provenance chain",
            "Evidence quality meets threshold",
        ],
        "expected_artifacts": [
            "custom_investigation_report.json",
            "evidence_package.pdf",
        ],
        "committee_reviews": [],
        "governance_gates": [
            "QG-03 Provenance",
        ],
    },
}


class ScopeDefiner:
    """Defines mission scope: objectives, boundaries, success criteria.

    Uses pre-built scope templates per mission class, customized
    with the specific molecule and indication from the query.
    """

    def define_scope(
        self,
        mission_class: MissionClass,
        molecule: str = "",
        indication: str = "",
        custom_objectives: list[str] | None = None,
        custom_boundaries: list[str] | None = None,
    ) -> dict:
        """Define the complete scope for a mission.

        Args:
            mission_class: The classified mission type
            molecule: Target molecule name
            indication: Target indication/disease
            custom_objectives: Override objectives
            custom_boundaries: Override scope boundaries

        Returns:
            Dict with objectives, boundaries, success_criteria,
            expected_artifacts, committee_reviews, governance_gates
        """
        template = SCOPE_TEMPLATES.get(
            mission_class,
            SCOPE_TEMPLATES[MissionClass.CUSTOM_INVESTIGATION],
        )

        # Customize objectives with molecule/indication
        objectives = custom_objectives or list(template["objectives"])
        if molecule and not custom_objectives:
            objectives = [
                obj.replace("the target molecule", molecule)
                    .replace("the target", molecule)
                for obj in objectives
            ]
        if indication and not custom_objectives:
            objectives = [
                obj.replace("the target indication", indication)
                    .replace("the indication", indication)
                for obj in objectives
            ]

        scope_boundaries = custom_boundaries or list(template["scope_boundaries"])
        success_criteria = list(template["success_criteria"])
        expected_artifacts = list(template["expected_artifacts"])
        committee_reviews = list(template["committee_reviews"])
        governance_gates = list(template["governance_gates"])

        return {
            "objectives": objectives,
            "scope_boundaries": scope_boundaries,
            "success_criteria": success_criteria,
            "expected_artifacts": expected_artifacts,
            "committee_reviews": committee_reviews,
            "governance_gates": governance_gates,
        }

    def get_template(self, mission_class: MissionClass) -> dict:
        """Get the raw scope template for a mission class."""
        return SCOPE_TEMPLATES.get(
            mission_class,
            SCOPE_TEMPLATES[MissionClass.CUSTOM_INVESTIGATION],
        )

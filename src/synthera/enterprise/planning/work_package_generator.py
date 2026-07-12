"""Work Package Generator — creates discrete work packages with I/O contracts.

Generates concrete, executable work packages for each specialist domain
with defined inputs, outputs, governance gates, and execution parameters.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .planning_types import (
    WorkPackage, InputContract, OutputContract,
    SpecialistDomain, MissionClass,
)


# ── Work Package Templates per Specialist Domain ──

PACKAGE_TEMPLATES: dict[SpecialistDomain, dict] = {
    SpecialistDomain.LITERATURE: {
        "name": "Literature Evidence Mining",
        "description": "Systematic literature search and evidence extraction across PubMed, clinical trials, and biomedical databases.",
        "inputs": InputContract(
            data_sources=["PubMed", "ClinicalTrials.gov", "ChEMBL"],
            parameters={"search_depth": "comprehensive", "max_results": 500},
        ),
        "outputs": OutputContract(
            artifacts=["literature_evidence.json", "publication_corpus.json"],
            evidence_classes=["CLINICAL", "PRECLINICAL", "OBSERVATIONAL"],
        ),
        "estimated_duration_minutes": 15,
        "estimated_compute_units": 2,
        "governance_gates": ["QG-03 Provenance", "QG-04 Evidence Diversity"],
        "parallel_group": 1,
    },
    SpecialistDomain.ETHNOMEDICINE: {
        "name": "Ethnomedicine & Traditional Knowledge",
        "description": "Extract traditional medicine knowledge, ethnopharmacology data, and historical usage patterns.",
        "inputs": InputContract(
            data_sources=["ethnopharmacology_corpus", "traditional_medicine_db"],
            parameters={"regions": ["global"], "traditions": ["all"]},
        ),
        "outputs": OutputContract(
            artifacts=["traditional_evidence.json", "ethnopharmacology_data.json"],
            evidence_classes=["TRADITIONAL", "ETHNOPHARMACOLOGY"],
        ),
        "estimated_duration_minutes": 10,
        "estimated_compute_units": 1,
        "governance_gates": ["QG-03 Provenance"],
        "parallel_group": 1,
    },
    SpecialistDomain.REAL_WORLD_EVIDENCE: {
        "name": "Real-World Evidence Analysis",
        "description": "Analyze real-world data from EHRs, claims databases, and patient registries for safety and effectiveness signals.",
        "inputs": InputContract(
            data_sources=["FAERS", "OpenTargets", "claims_databases"],
            parameters={"min_patient_count": 100, "time_window_years": 5},
        ),
        "outputs": OutputContract(
            artifacts=["rwe_signals.json", "clinical_evidence.json", "safety_signals.json"],
            evidence_classes=["RWE", "OBSERVATIONAL"],
        ),
        "estimated_duration_minutes": 15,
        "estimated_compute_units": 2,
        "governance_gates": ["QG-03 Provenance", "QG-05 Negative Evidence"],
        "parallel_group": 1,
    },
    SpecialistDomain.SERENDIPITY: {
        "name": "Serendipity & Cross-Domain Discovery",
        "description": "Discover unexpected connections across domains using cross-domain pattern mining and anomaly detection.",
        "inputs": InputContract(
            data_sources=["cross_domain_graph", "literature_embeddings"],
            parameters={"similarity_threshold": 0.7, "max_discoveries": 50},
        ),
        "outputs": OutputContract(
            artifacts=["serendipity_signals.json", "cross_domain_insights.json"],
            evidence_classes=["IN_SILICO", "MOLECULAR"],
        ),
        "estimated_duration_minutes": 10,
        "estimated_compute_units": 2,
        "governance_gates": ["QG-03 Provenance"],
        "parallel_group": 1,
    },
    SpecialistDomain.MECHANISM: {
        "name": "Mechanism of Action Analysis",
        "description": "Map molecular mechanisms, drug-target interactions, and pathway-level insights using graph neural networks.",
        "inputs": InputContract(
            data_sources=["DrugBank", "UniProt", "STRING", "literature_evidence"],
            upstream_packages=["literature_evidence"],
            parameters={"graph_depth": 3, "min_confidence": 0.6},
        ),
        "outputs": OutputContract(
            artifacts=["mechanism_map.json", "pathway_analysis.json", "target_prediction.json"],
            evidence_classes=["MOLECULAR", "IN_SILICO"],
        ),
        "estimated_duration_minutes": 20,
        "estimated_compute_units": 4,
        "governance_gates": ["QG-03 Provenance", "QG-07 Mechanism Validation"],
        "parallel_group": 2,
    },
    SpecialistDomain.OMICS: {
        "name": "Multi-Omics Integration",
        "description": "Integrate genomic, proteomic, transcriptomic, and metabolomic data for target and biomarker discovery.",
        "inputs": InputContract(
            data_sources=["genomics_db", "proteomics_db", "transcriptomics_db"],
            parameters={"p_value_threshold": 0.05, "fold_change_min": 2.0},
        ),
        "outputs": OutputContract(
            artifacts=["genomic_evidence.json", "proteomic_evidence.json", "transcriptomic_evidence.json"],
            evidence_classes=["MOLECULAR", "IN_SILICO"],
        ),
        "estimated_duration_minutes": 20,
        "estimated_compute_units": 3,
        "governance_gates": ["QG-03 Provenance"],
        "parallel_group": 2,
    },
    SpecialistDomain.TRANSLATIONAL: {
        "name": "Translational Evidence Assessment",
        "description": "Assess translational potential from preclinical to clinical across 9 dimensions including species translatability, biomarker availability, and clinical feasibility.",
        "inputs": InputContract(
            data_sources=["mechanism_map", "literature_evidence", "rwe_signals"],
            upstream_packages=["mechanism_map", "literature_evidence"],
        ),
        "outputs": OutputContract(
            artifacts=["translational_assessment.json"],
            evidence_classes=["TRANSLATIONAL"],
        ),
        "estimated_duration_minutes": 15,
        "estimated_compute_units": 2,
        "governance_gates": ["QG-03 Provenance", "QG-08 Scientific Review"],
        "parallel_group": 3,
    },
    SpecialistDomain.PORTFOLIO: {
        "name": "Portfolio Prioritization & Ranking",
        "description": "Rank candidates by multi-dimensional evidence scoring across all domains with risk-adjusted NPV estimates.",
        "inputs": InputContract(
            data_sources=["translational_assessment", "mechanism_map", "evidence_map"],
            upstream_packages=["translational_assessment"],
        ),
        "outputs": OutputContract(
            artifacts=["portfolio_ranking.json", "risk_adjusted_analysis.json"],
            evidence_classes=["TRANSLATIONAL"],
        ),
        "estimated_duration_minutes": 15,
        "estimated_compute_units": 2,
        "governance_gates": ["QG-03 Provenance", "QG-06 Reproducibility", "QG-09 Portfolio Review"],
        "parallel_group": 4,
    },
    SpecialistDomain.REGULATORY: {
        "name": "Regulatory Strategy Assessment",
        "description": "Map regulatory pathways (FDA, EMA, PMDA), identify evidence gaps, and assess expedited pathway eligibility.",
        "inputs": InputContract(
            data_sources=["translational_assessment", "literature_evidence", "regulatory_guidance"],
            upstream_packages=["translational_assessment"],
        ),
        "outputs": OutputContract(
            artifacts=["regulatory_strategy.json", "evidence_gaps.json"],
            evidence_classes=["REGULATORY"],
        ),
        "estimated_duration_minutes": 10,
        "estimated_compute_units": 1,
        "governance_gates": ["QG-03 Provenance", "QG-10 Regulatory Readiness"],
        "parallel_group": 4,
    },
    SpecialistDomain.POST_MARKET: {
        "name": "Post-Market Safety Monitoring",
        "description": "Monitor real-world safety signals, adverse event patterns, and drug utilization trends.",
        "inputs": InputContract(
            data_sources=["FAERS", "VigiBase", "claims_databases"],
            upstream_packages=["rwe_signals"],
        ),
        "outputs": OutputContract(
            artifacts=["post_market_signals.json", "safety_report.json"],
            evidence_classes=["RWE", "OBSERVATIONAL"],
        ),
        "estimated_duration_minutes": 10,
        "estimated_compute_units": 1,
        "governance_gates": ["QG-03 Provenance", "QG-05 Negative Evidence"],
        "parallel_group": 4,
    },
    SpecialistDomain.MOLECULAR_DOCKING: {
        "name": "Molecular Docking & Structure Analysis",
        "description": "Compute binding affinities, docking scores, and structure-based drug-target predictions.",
        "inputs": InputContract(
            data_sources=["PDB", "DrugBank", "ChEMBL"],
            parameters={"docking_engine": "TDC", "conformations": 10},
        ),
        "outputs": OutputContract(
            artifacts=["docking_scores.json", "binding_affinities.json"],
            evidence_classes=["MOLECULAR", "IN_SILICO"],
        ),
        "estimated_duration_minutes": 20,
        "estimated_compute_units": 4,
        "governance_gates": ["QG-03 Provenance"],
        "parallel_group": 1,
    },
    SpecialistDomain.GRAPH_PREDICTION: {
        "name": "Graph Neural Network Prediction",
        "description": "Predict drug-target interactions using graph neural networks (TxGNN) across the drug-target-disease knowledge graph.",
        "inputs": InputContract(
            data_sources=["DrugBank", "UniProt", "STRING"],
            parameters={"model": "TxGNN", "prediction_threshold": 0.5},
        ),
        "outputs": OutputContract(
            artifacts=["graph_predictions.json", "drug_target_scores.json"],
            evidence_classes=["IN_SILICO", "MOLECULAR"],
        ),
        "estimated_duration_minutes": 15,
        "estimated_compute_units": 3,
        "governance_gates": ["QG-03 Provenance"],
        "parallel_group": 1,
    },
    SpecialistDomain.DEEP_LEARNING: {
        "name": "Deep Learning Property Prediction",
        "description": "Predict molecular properties, ADMET profiles, and toxicity using deep learning models (DeepChem).",
        "inputs": InputContract(
            data_sources=["ChEMBL", "DrugBank", "TDC"],
            parameters={"model": "DeepChem", "properties": ["solubility", "toxicity", "permeability"]},
        ),
        "outputs": OutputContract(
            artifacts=["property_predictions.json", "toxicity_scores.json"],
            evidence_classes=["IN_SILICO", "MOLECULAR"],
        ),
        "estimated_duration_minutes": 15,
        "estimated_compute_units": 3,
        "governance_gates": ["QG-03 Provenance"],
        "parallel_group": 1,
    },
    SpecialistDomain.COMMITTEE_REVIEW: {
        "name": "Scientific Committee Review",
        "description": "Human review gate: committee evaluates evidence package and issues GO/REVISE/HOLD/KILL decision.",
        "inputs": InputContract(
            data_sources=["translational_assessment", "portfolio_ranking", "evidence_map"],
            upstream_packages=["translational_assessment"],
        ),
        "outputs": OutputContract(
            artifacts=["committee_decision.json", "review_minutes.json"],
            evidence_classes=[],
        ),
        "estimated_duration_minutes": 30,
        "estimated_compute_units": 0,
        "governance_gates": ["QG-08 Scientific Review"],
        "parallel_group": 5,
    },
    SpecialistDomain.AUDIT: {
        "name": "Audit & Provenance Verification",
        "description": "Generate SHA-256 provenance chain and verify audit trail completeness across all packages.",
        "inputs": InputContract(
            data_sources=["all_artifacts"],
        ),
        "outputs": OutputContract(
            artifacts=["audit_trail.json", "provenance_chain.json"],
            evidence_classes=[],
        ),
        "estimated_duration_minutes": 5,
        "estimated_compute_units": 1,
        "governance_gates": ["QG-03 Provenance"],
        "parallel_group": 1,
    },
}


class WorkPackageGenerator:
    """Generates discrete, executable work packages for specialist domains.

    Each work package has:
    - Defined inputs (data sources, upstream packages, parameters)
    - Defined outputs (artifacts, evidence classes)
    - Governance gates to pass
    - Execution parameters (duration, compute, retry)
    - Parallel group assignment
    """

    def generate_packages(
        self,
        domains: list[SpecialistDomain],
        molecule: str = "",
        indication: str = "",
    ) -> list[WorkPackage]:
        """Generate work packages for a list of specialist domains.

        Args:
            domains: Required specialist domains
            molecule: Target molecule name
            indication: Target indication

        Returns:
            List of WorkPackage objects ready for execution
        """
        packages: list[WorkPackage] = []

        for domain in domains:
            template = PACKAGE_TEMPLATES.get(domain)
            if template is None:
                continue

            pkg = WorkPackage(
                name=template["name"],
                domain=domain,
                description=self._customize_description(
                    template["description"], molecule, indication,
                ),
                inputs=InputContract(
                    data_sources=list(template["inputs"].data_sources),
                    upstream_packages=list(template["inputs"].upstream_packages),
                    parameters=dict(template["inputs"].parameters),
                ),
                outputs=OutputContract(
                    artifacts=list(template["outputs"].artifacts),
                    evidence_classes=list(template["outputs"].evidence_classes),
                ),
                estimated_duration_minutes=template["estimated_duration_minutes"],
                estimated_compute_units=template["estimated_compute_units"],
                governance_gates=list(template["governance_gates"]),
                parallel_group=template["parallel_group"],
            )
            packages.append(pkg)

        return packages

    def get_package_template(self, domain: SpecialistDomain) -> dict | None:
        """Get the raw template for a specialist domain."""
        template = PACKAGE_TEMPLATES.get(domain)
        if template is None:
            return None

        return {
            "name": template["name"],
            "description": template["description"],
            "inputs": template["inputs"].to_dict(),
            "outputs": template["outputs"].to_dict(),
            "estimated_duration_minutes": template["estimated_duration_minutes"],
            "estimated_compute_units": template["estimated_compute_units"],
            "governance_gates": template["governance_gates"],
            "parallel_group": template["parallel_group"],
        }

    @staticmethod
    def _customize_description(desc: str, molecule: str,
                               indication: str) -> str:
        if molecule:
            desc = desc.replace("the target", molecule)
        if indication:
            desc = desc.replace("the indication", indication)
        return desc

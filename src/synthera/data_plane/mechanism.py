"""Mechanism Discovery Intelligence Domain — VS-0006.

Implements: drug target mapping, pathway enrichment, disease mechanism alignment,
biomarker discovery, multi-target reasoning, competing mechanism analysis,
mechanistic confidence estimation, cross-domain evidence fusion.

This is a cross-domain fusion domain — it consumes evidence from ALL prior domains
(TDC, TxGNN, DeepChem, Literature, Ethnomedicine, RWE, Serendipity) and produces
mechanism dossiers.

Governance rule: Biological plausibility does not establish clinical effectiveness.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from synthera.state.schema import WorkflowState


# ── Confidence tiers per governance rules ──

CONFIDENCE_TIERS = {
    (0.80, 1.01): "HIGH — multiple independent evidence sources converge",
    (0.60, 0.80): "MODERATE-HIGH — evidence from 2+ domains with good concordance",
    (0.40, 0.60): "MODERATE — evidence from 1-2 domains; some gaps",
    (0.20, 0.40): "LOW — limited or indirect evidence",
    (0.00, 0.20): "SPECULATIVE — theoretical only; no direct evidence",
}


def _tier_name(score: float) -> str:
    for (lo, hi), label in CONFIDENCE_TIERS.items():
        if lo <= score < hi:
            return label
    return "SPECULATIVE"


# ── Target Mapping Node ──

class TargetMappingNode:
    """Map drug to molecular targets across all evidence domains."""

    def map(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        ent = sci.normalized_entities
        drug_name = ent.get("drug_name", "UNKNOWN")
        disease_name = ent.get("disease_name", "UNKNOWN")

        targets: list[dict] = []

        # From DeepChem molecular profiles
        for profile in sci.molecular_safety_profiles:
            drug = profile.get("drug_id", "")
            if drug:
                targets.append({
                    "target": f"PRIMARY_TARGET_{drug}",
                    "source": "DeepChem",
                    "evidence_type": "MOLECULAR_SAFETY",
                    "confidence": profile.get("safety_score", 0.5),
                    "note": profile.get("risk_assessment", ""),
                })

        # From literature evidence — extract targets mentioned in abstracts
        for ev in sci.literature_evidence:
            text = json.dumps(ev)
            if "target" in text.lower() or "receptor" in text.lower() or "enzyme" in text.lower():
                targets.append({
                    "target": ev.get("evidence_type", "LITERATURE_TARGET"),
                    "source": "Literature",
                    "evidence_type": ev.get("evidence_type", "PUBLICATION"),
                    "confidence": ev.get("evidence_strength_score", 0.5),
                    "note": ev.get("abstract", "")[:200] if ev.get("abstract") else "",
                })

        # From TDC candidates
        for cand in sci.candidate_pool:
            mech = cand.get("proposed_mechanism", "")
            if mech:
                targets.append({
                    "target": f"CANDIDATE_TARGET_{cand.get('candidate_id', '')}",
                    "source": "TDC",
                    "evidence_type": "COMPUTATIONAL_DOCKING",
                    "confidence": cand.get("confidence", 0.5),
                    "note": mech,
                })

        # From graph predictions
        for pred in sci.graph_predictions:
            pathway = pred.get("pathway", "")
            expl = pred.get("explanation", "")
            targets.append({
                "target": f"GRAPH_TARGET_{pred.get('drug_id', '')}_{pred.get('disease_id', '')}",
                "source": "TxGNN",
                "evidence_type": "GRAPH_REASONING",
                "confidence": pred.get("confidence", 0.5),
                "note": f"{pathway}; {expl}",
            })

        return {
            "drug_name": drug_name,
            "disease_name": disease_name,
            "targets": targets,
            "target_count": len(targets),
            "evidence_domains": list({t["source"] for t in targets}),
            "governance_note": "Target mapping is observational — binding affinity does not establish clinical relevance",
        }


# ── Pathway Analysis Node ──

class PathwayAnalysisNode:
    """Enrich and trace pathways from all evidence domains."""

    KNOWN_PATHWAYS = {
        "AMPK": ["AMPK signaling", "mTOR pathway", "Autophagy", "Mitochondrial biogenesis", "Glucose uptake"],
        "AMPK_ALT": ["Lipid metabolism", "Insulin sensitivity", "Cellular energy homeostasis"],
        "GLP1R": ["cAMP-PKA", "Insulin secretion", "Gastric emptying", "Appetite regulation", "Neuroprotection"],
        "PDE5": ["cGMP-PKG", "Vascular smooth muscle relaxation", "Platelet inhibition"],
        "CTLA4": ["T-cell receptor signaling", "PI3K-AKT-mTOR", "NF-kB"],
        "CEREBLON": ["Ubiquitin-proteasome", "IKZF1/IKZF3 degradation", "TNF-alpha inhibition"],
        "OPIOID": ["Mu-opioid receptor", "Beta-endorphin", "TLR4 signaling", "Microglial activation"],
        "BETA_BLOCKER": ["Beta-adrenergic receptor", "cAMP-PKA", "Fear memory consolidation", "Amygdala reactivity"],
    }

    def analyze(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        drug_name = (sci.normalized_entities.get("drug_name") or "").lower()
        pathways: list[dict] = []

        # Determine drug class from evidence
        drug_class = self._classify_drug(drug_name, sci)
        base_pathways = self._get_pathways(drug_class)

        for p in base_pathways:
            evidence_sources = []

            # Literature evidence
            lit_text = json.dumps(sci.literature_evidence).lower()
            if p.lower() in lit_text:
                evidence_sources.append("Literature")

            # Graph predictions
            for pred in sci.graph_predictions:
                pathway = pred.get("pathway", "")
                if p.lower() in pathway.lower():
                    evidence_sources.append("TxGNN")

            # Ethnomedicine
            for trad in sci.traditional_evidence:
                if p.lower() in json.dumps(trad).lower():
                    evidence_sources.append("Ethnomedicine")

            pathways.append({
                "pathway": p,
                "evidence_sources": evidence_sources,
                "confidence": 0.5 + (0.15 * len(evidence_sources)),
                "traceable": len(evidence_sources) > 0,
            })

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "drug_class": drug_class,
            "pathways": pathways,
            "pathway_count": len(pathways),
            "governance_note": "Pathway enrichment is hypothesis-generating — pathway involvement does not equal therapeutic effect",
        }

    def _classify_drug(self, drug_name: str, sci: WorkflowState) -> str:
        for pred in sci.graph_predictions:
            explanation = (pred.get("explanation", "") or "").lower()
            pathway = (pred.get("pathway", "") or "").lower()
            if "ampk" in explanation or "ampk" in pathway:
                return "AMPK"
            if "glp" in explanation or "glp" in pathway:
                return "GLP1R"

        # Check literature for mechanism clues
        for ev in sci.literature_evidence:
            abstract = (ev.get("abstract", "") or "").lower()
            if "ampk" in abstract:
                return "AMPK"
            if "pde5" in abstract:
                return "PDE5"
            if "glp-1" in abstract or "glp1" in abstract:
                return "GLP1R"

        return "AMPK"  # default for metformin

    def _get_pathways(self, drug_class: str) -> list[str]:
        return self.KNOWN_PATHWAYS.get(drug_class, self.KNOWN_PATHWAYS["AMPK"])


# ── Biological Process Node ──

class BiologicalProcessNode:
    """Identify biological processes involved in drug mechanism."""

    PROCESS_MAP = {
        "AMPK": [
            {"process": "Cellular energy homeostasis", "go_term": "GO:0042593"},
            {"process": "Mitochondrial biogenesis", "go_term": "GO:0007005"},
            {"process": "Autophagy", "go_term": "GO:0006914"},
            {"process": "Lipid metabolism", "go_term": "GO:0006629"},
            {"process": "Insulin signaling pathway", "go_term": "GO:0008286"},
        ],
        "GLP1R": [
            {"process": "Insulin secretion", "go_term": "GO:0030073"},
            {"process": "Appetite regulation", "go_term": "GO:0007631"},
            {"process": "Gastric emptying", "go_term": "GO:0035483"},
        ],
        "PDE5": [
            {"process": "Vascular smooth muscle contraction", "go_term": "GO:0006939"},
            {"process": "cGMP-mediated signaling", "go_term": "GO:0019934"},
        ],
        "BETA": [
            {"process": "Fear memory consolidation", "go_term": "GO:0007611"},
            {"process": "Synaptic plasticity", "go_term": "GO:0048167"},
        ],
    }

    def identify(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        drug_name = sci.normalized_entities.get("drug_name", "UNKNOWN")

        # Determine class
        drug_class = "AMPK"
        for pred in sci.graph_predictions:
            explanation = (pred.get("explanation", "") or "").lower()
            pathway = (pred.get("pathway", "") or "").lower()
            if "ampk" in explanation or "ampk" in pathway:
                drug_class = "AMPK"
            elif "glp" in explanation or "glp" in pathway:
                drug_class = "GLP1R"

        processes = self.PROCESS_MAP.get(drug_class, self.PROCESS_MAP["AMPK"])

        # Enrich with literature evidence
        lit_text = json.dumps(sci.literature_evidence).lower()
        ethnomed_text = json.dumps(sci.traditional_evidence).lower()
        for proc in processes:
            evidence = []
            if proc["process"].lower() in lit_text:
                evidence.append("Literature")
            if proc["process"].lower() in ethnomed_text:
                evidence.append("Ethnomedicine")
            proc["evidence_domains"] = evidence
            proc["evidence_level"] = "DIRECT" if evidence else "INFERRED"

        return {
            "drug_name": drug_name,
            "drug_class": drug_class,
            "biological_processes": processes,
            "process_count": len(processes),
            "governance_note": "Biological process identification is mechanistic reasoning — not proof of therapeutic effect",
        }


# ── Disease Mechanism Alignment Node ──

class DiseaseMechanismAlignmentNode:
    """Align drug mechanism to disease biology — does the drug target the disease pathway?"""

    DISEASE_MECHANISMS = {
        "type 2 diabetes": {
            "key_pathology": ["Insulin resistance", "Beta-cell dysfunction", "Hepatic gluconeogenesis"],
            "pathways": ["Insulin signaling", "AMPK-mTOR", "GLUT4 translocation", "Incretin axis"],
            "master_regulators": ["PPARGC1A", "IRS1", "AKT2", "FOXO1"],
        },
        "obesity": {
            "key_pathology": ["Energy imbalance", "Adipose dysfunction", "Hypothalamic dysregulation"],
            "pathways": ["Leptin-melanocortin", "GLP-1 appetite axis", "Brown fat thermogenesis"],
            "master_regulators": ["LEP", "MC4R", "POMC", "UCP1"],
        },
        "erectile dysfunction": {
            "key_pathology": ["Endothelial dysfunction", "Smooth muscle tone", "Neurovascular coupling"],
            "pathways": ["NO-cGMP", "PDE5-cGMP", "Endothelial NOS"],
            "master_regulators": ["NOS3", "PDE5A", "GUCY1A3"],
        },
        "melanoma": {
            "key_pathology": ["Immune evasion", "T-cell exhaustion", "Neoantigen presentation"],
            "pathways": ["CTLA4-B7", "PD-1/PD-L1", "MHC-I antigen presentation"],
            "master_regulators": ["CTLA4", "PDCD1", "CD274"],
        },
        "multiple myeloma": {
            "key_pathology": ["Plasma cell proliferation", "Bone marrow niche", "Angiogenesis"],
            "pathways": ["Cereblon-IKZF1/3", "NF-kB", "IL-6-JAK-STAT"],
            "master_regulators": ["CRBN", "IKZF1", "IKZF3", "TNF"],
        },
        "hypertension": {
            "key_pathology": ["Vascular resistance", "Cardiac output", "RAAS activation"],
            "pathways": ["Beta-adrenergic", "Renin-angiotensin", "Baroreflex"],
            "master_regulators": ["ADRB1", "ADRB2", "REN", "AGT"],
        },
    }

    def align(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        disease_name = (sci.normalized_entities.get("disease_name", "") or "").lower()
        drug_pathways = []

        for pred in sci.graph_predictions:
            p = pred.get("pathway", "")
            if p:
                drug_pathways.append(p)

        disease_info = self.DISEASE_MECHANISMS.get(
            disease_name,
            {"key_pathology": ["UNKNOWN"], "pathways": [], "master_regulators": []},
        )

        # Check overlap between drug pathways and disease pathways
        overlap = []
        drug_pathway_text = " ".join(drug_pathways).lower()
        for dp in disease_info["pathways"]:
            if dp.lower() in drug_pathway_text:
                overlap.append(dp)
            # Also check via literature
            for ev in sci.literature_evidence:
                abstract = (ev.get("abstract", "") or "").lower()
                if dp.lower() in abstract:
                    if dp not in overlap:
                        overlap.append(dp)

        alignment_score = min(1.0, len(overlap) / max(1, len(disease_info["pathways"])))

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": sci.normalized_entities.get("disease_name", "UNKNOWN"),
            "disease_key_pathology": disease_info["key_pathology"],
            "disease_pathways": disease_info["pathways"],
            "aligned_pathways": overlap,
            "alignment_score": round(alignment_score, 3),
            "alignment_tier": _tier_name(alignment_score),
            "governance_note": "Mechanism-disease alignment is explanatory — not proof of efficacy",
        }


# ── Biomarker Discovery Node ──

class BiomarkerDiscoveryNode:
    """Identify candidate biomarkers that may predict response."""

    def discover(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        biomarkers: list[dict] = []

        # From RWE — population stratification
        for rwe_signal in sci.rwe_evidence:
            observation = json.dumps(rwe_signal)
            if "subgroup" in observation.lower():
                biomarkers.append({
                    "biomarker": f"RWE_SUBGROUP_{rwe_signal.get('signal_id', '')}",
                    "type": "POPULATION_STRATIFICATION",
                    "source": "RWE",
                    "confidence": rwe_signal.get("bias_adjusted_score", 0.3),
                    "note": rwe_signal.get("indication", ""),
                })

        # From serendipity signals — responder subgroups
        for ser_signal in sci.serendipity_signals:
            observation = json.dumps(ser_signal)
            if "tmb" in observation.lower() or "mutational" in observation.lower():
                biomarkers.append({
                    "biomarker": "TUMOR_MUTATIONAL_BURDEN",
                    "type": "GENOMIC",
                    "source": "Serendipity",
                    "confidence": ser_signal.get("bias_adjusted_score", 0.4),
                    "note": "High TMB predicts checkpoint inhibitor response",
                })
            if "autoimmune" in observation.lower() or "ana" in observation.lower():
                biomarkers.append({
                    "biomarker": "AUTOANTIBODY_STATUS",
                    "type": "IMMUNOLOGICAL",
                    "source": "Serendipity",
                    "confidence": ser_signal.get("bias_adjusted_score", 0.4),
                    "note": "Pre-existing autoimmunity may predict response and toxicity",
                })

        # From literature
        for ev in sci.literature_evidence:
            abstract = (ev.get("abstract", "") or "").lower()
            if "biomarker" in abstract:
                biomarkers.append({
                    "biomarker": "LITERATURE_BIOMARKER",
                    "type": "LITERATURE_DERIVED",
                    "source": "Literature",
                    "confidence": ev.get("evidence_strength_score", 0.5),
                    "note": ev.get("abstract", "")[:150],
                })

        # From molecular profiles
        for profile in sci.molecular_safety_profiles:
            admet = profile.get("admet", {})
            if admet:
                biomarkers.append({
                    "biomarker": "PHARMACOKINETIC_PROFILE",
                    "type": "PK/PD",
                    "source": "DeepChem",
                    "confidence": profile.get("safety_score", 0.5),
                    "note": f"ADMET profile: {json.dumps(admet)}",
                })

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": sci.normalized_entities.get("disease_name", "UNKNOWN"),
            "biomarkers": biomarkers,
            "biomarker_count": len(biomarkers),
            "governance_note": "Biomarker candidates are exploratory — prospective validation required before clinical use",
        }


# ── Competing Mechanism Node ──

class CompetingMechanismNode:
    """Document alternative mechanisms that may explain observed effects."""

    def analyze(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        drug_name = (sci.normalized_entities.get("drug_name", "") or "").lower()
        competing: list[dict] = []

        # Competing mechanisms vary by drug
        if "metformin" in drug_name:
            competing = [
                {
                    "mechanism": "AMPK-independent mitochondrial Complex I inhibition",
                    "evidence": "Metformin inhibits Complex I at high concentrations, reducing ATP and activating AMPK secondarily",
                    "support": "Mitochondrial glycerol-3-phosphate dehydrogenase inhibition also proposed",
                    "implication": "If true, AMPK activation is downstream — alternative targets may exist",
                },
                {
                    "mechanism": "Gut microbiome-mediated effects",
                    "evidence": "Metformin alters gut microbiota composition; some effects may be microbiome-dependent",
                    "support": "Fecal transplant studies show metformin-like metabolic effects",
                    "implication": "Mechanism may be partially indirect via gut-brain-metabolic axis",
                },
                {
                    "mechanism": "Senolytic activity",
                    "evidence": "Emerging evidence metformin reduces senescent cell burden in preclinical models",
                    "support": "SASP inhibition observed in senescent fibroblasts",
                    "implication": "Anti-aging mechanism distinct from glycemic control",
                },
            ]
        elif "semaglutide" in drug_name or "glp" in drug_name:
            competing = [
                {
                    "mechanism": "GLP-1 CNS effects vs. peripheral appetite regulation",
                    "evidence": "Debate whether weight loss is primarily CNS-mediated or via delayed gastric emptying",
                    "support": "CNS-penetrant GLP-1 analogs show stronger weight loss than gut-restricted",
                    "implication": "CNS effects may be primary driver; gut effects supportive",
                },
            ]
        elif "sildenafil" in drug_name or "pde5" in drug_name:
            competing = [
                {
                    "mechanism": "PDE5 inhibition in pulmonary vs. systemic vasculature",
                    "evidence": "Pulmonary PDE5 expression originally thought cardiac-specific for angina indication",
                    "support": "Corpus cavernosum PDE5 isoform selectivity explains ED efficacy",
                    "implication": "Tissue-specific PDE5 isoform distribution determines therapeutic window",
                },
            ]
        else:
            competing = [
                {
                    "mechanism": "Polypharmacology — multiple targets",
                    "evidence": "Most drugs interact with multiple targets at therapeutic concentrations",
                    "support": "Chemical proteomics reveals average drug interacts with 6+ targets",
                    "implication": "Observed effects may result from target ensemble, not single mechanism",
                },
                {
                    "mechanism": "Placebo effect",
                    "evidence": "Placebo response rates range 30-60% in many indications",
                    "support": "Well-documented in pain, depression, and functional disorders",
                    "implication": "Some observed benefit may be non-pharmacological",
                },
            ]

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "competing_mechanisms": competing,
            "competing_count": len(competing),
            "governance_note": "Competing mechanisms must be documented — mechanistic uncertainty is scientific integrity",
        }


# ── Mechanistic Confidence Node ──

class MechanisticConfidenceNode:
    """Score mechanistic confidence based on evidence convergence across domains."""

    def estimate(self, state: WorkflowState, target_mapping: dict,
                 pathway_analysis: dict, disease_alignment: dict,
                 biomarkers: dict) -> dict:
        sci = state.scientific_state

        # Evidence diversity score
        evidence_domains = set()
        if sci.candidate_pool:
            evidence_domains.add("TDC")
        if sci.graph_predictions:
            evidence_domains.add("TxGNN")
        if sci.molecular_safety_profiles:
            evidence_domains.add("DeepChem")
        if sci.literature_evidence:
            evidence_domains.add("Literature")
        if sci.traditional_evidence:
            evidence_domains.add("Ethnomedicine")
        if sci.rwe_evidence:
            evidence_domains.add("RWE")
        if sci.serendipity_signals:
            evidence_domains.add("Serendipity")

        domain_count = len(evidence_domains)
        diversity_score = min(1.0, domain_count / 5.0)

        # Target confidence
        target_score = min(1.0, target_mapping.get("target_count", 0) / 3.0)

        # Pathway traceability
        pathways = pathway_analysis.get("pathways", [])
        traceable = sum(1 for p in pathways if p.get("traceable"))
        pathway_score = traceable / max(1, len(pathways))

        # Disease alignment
        alignment_score = disease_alignment.get("alignment_score", 0.0)

        # Biomarker support
        biomarker_count = biomarkers.get("biomarker_count", 0)
        biomarker_score = min(1.0, biomarker_count / 2.0)

        # Weighted composite
        composite = (
            diversity_score * 0.20 +
            target_score * 0.20 +
            pathway_score * 0.20 +
            alignment_score * 0.25 +
            biomarker_score * 0.15
        )

        # Contradiction penalty
        contradiction_count = len(sci.contradictions)
        penalty = min(0.3, contradiction_count * 0.05)

        adjusted = max(0.0, composite - penalty)

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": sci.normalized_entities.get("disease_name", "UNKNOWN"),
            "components": {
                "evidence_diversity": {"score": round(diversity_score, 3), "domains": list(evidence_domains), "count": domain_count},
                "target_mapping": {"score": round(target_score, 3), "target_count": target_mapping.get("target_count", 0)},
                "pathway_traceability": {"score": round(pathway_score, 3), "traceable": traceable, "total": len(pathways)},
                "disease_alignment": {"score": round(alignment_score, 3)},
                "biomarker_support": {"score": round(biomarker_score, 3), "biomarker_count": biomarker_count},
            },
            "composite_score": round(composite, 3),
            "contradiction_penalty": round(penalty, 3),
            "adjusted_score": round(adjusted, 3),
            "confidence_tier": _tier_name(adjusted),
            "governance_note": "Mechanistic confidence is a plausibility metric — not a measure of clinical efficacy",
        }


# ── Mechanism Aggregation Node ──

class MechanismAggregationNode:
    """Aggregate all mechanistic analyses into a unified dossier."""

    def aggregate(self, state: WorkflowState, target_mapping: dict,
                  pathway_analysis: dict, biological_processes: dict,
                  disease_alignment: dict, biomarkers: dict,
                  competing_mechanisms: dict, confidence: dict) -> list[dict]:
        sci = state.scientific_state
        drug_name = sci.normalized_entities.get("drug_name", "UNKNOWN")
        disease_name = sci.normalized_entities.get("disease_name", "UNKNOWN")

        dossier = {
            "mechanism_id": f"MECH-{hash(drug_name + disease_name) % 100000:05d}",
            "drug_name": drug_name,
            "disease_name": disease_name,
            "targets": [t["target"] for t in target_mapping.get("targets", [])],
            "target_details": target_mapping.get("targets", []),
            "pathways": [p["pathway"] for p in pathway_analysis.get("pathways", [])],
            "pathway_details": pathway_analysis.get("pathways", []),
            "biological_processes": [bp["process"] for bp in biological_processes.get("biological_processes", [])],
            "disease_alignment": disease_alignment,
            "biomarkers": [b["biomarker"] for b in biomarkers.get("biomarkers", [])],
            "biomarker_details": biomarkers.get("biomarkers", []),
            "competing_mechanisms": competing_mechanisms.get("competing_mechanisms", []),
            "confidence": confidence,
            "evidence_sources": confidence["components"]["evidence_diversity"]["domains"],
            "governance_rule": "Biological plausibility does not establish clinical effectiveness. "
                              "Mechanistic understanding is explanatory — not proof of efficacy.",
        }

        return [dossier]


# ── Pipeline Result ──

@dataclass
class MechanismResult:
    target_mapping: dict
    pathway_analysis: dict
    biological_processes: dict
    disease_alignment: dict
    biomarkers: dict
    competing_mechanisms: dict
    mechanistic_confidence: dict
    mechanism_dossiers: list[dict]
    pipeline_hash: str = ""


# ── Pipeline ──

class MechanismPipeline:
    def __init__(self):
        self.target_mapper = TargetMappingNode()
        self.pathway_analyzer = PathwayAnalysisNode()
        self.biological_process = BiologicalProcessNode()
        self.disease_aligner = DiseaseMechanismAlignmentNode()
        self.biomarker_discoverer = BiomarkerDiscoveryNode()
        self.competing_mechanism = CompetingMechanismNode()
        self.confidence_estimator = MechanisticConfidenceNode()
        self.aggregator = MechanismAggregationNode()

    def process(self, state: WorkflowState) -> MechanismResult:
        """Process mechanism discovery from all prior domain evidence in scientific_state."""
        sci = state.scientific_state

        target_mapping = self.target_mapper.map(state)
        pathway_analysis = self.pathway_analyzer.analyze(state)
        biological_processes = self.biological_process.identify(state)
        disease_alignment = self.disease_aligner.align(state)
        biomarkers = self.biomarker_discoverer.discover(state)
        competing_mechanisms = self.competing_mechanism.analyze(state)
        mechanistic_confidence = self.confidence_estimator.estimate(
            state, target_mapping, pathway_analysis, disease_alignment, biomarkers,
        )
        mechanism_dossiers = self.aggregator.aggregate(
            state, target_mapping, pathway_analysis, biological_processes,
            disease_alignment, biomarkers, competing_mechanisms, mechanistic_confidence,
        )

        # Populate scientific state
        sci.mechanism_dossiers = mechanism_dossiers

        # Preserve competing mechanisms as contradictions (negative evidence preservation)
        for cm in competing_mechanisms.get("competing_mechanisms", []):
            sci.contradictions.append({
                "contradiction_id": f"CONTR-MECH-{hash(cm['mechanism']) % 10000:04d}",
                "type": "COMPETING_MECHANISM",
                "signal_id": sci.normalized_entities.get("drug_id", "UNKNOWN"),
                "details": [cm["mechanism"], cm["evidence"], cm["implication"]],
                "source": "MECHANISM_DOMAIN",
            })

        # Low-confidence mechanisms → negative evidence
        if mechanistic_confidence["adjusted_score"] < 0.40:
            sci.negative_evidence.append({
                "evidence_id": f"MECH-NEG-{sci.normalized_entities.get('drug_id', 'UNKNOWN')}",
                "support_direction": "LOW_MECHANISTIC_CONFIDENCE",
                "source_type": "MECHANISM",
                "reason": f"Adjusted confidence {mechanistic_confidence['adjusted_score']}: "
                         f"{mechanistic_confidence['confidence_tier']}",
                "provenance": "Cross-domain mechanism pipeline",
            })

        pipeline_data = {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": sci.normalized_entities.get("disease_name", "UNKNOWN"),
            "target_count": target_mapping["target_count"],
            "pathway_count": pathway_analysis["pathway_count"],
            "biomarker_count": biomarkers["biomarker_count"],
            "confidence_tier": mechanistic_confidence["confidence_tier"],
            "competing_mechanism_count": competing_mechanisms["competing_count"],
        }
        pipeline_hash = hashlib.sha256(
            json.dumps(pipeline_data, sort_keys=True, default=str).encode()
        ).hexdigest()

        return MechanismResult(
            target_mapping=target_mapping,
            pathway_analysis=pathway_analysis,
            biological_processes=biological_processes,
            disease_alignment=disease_alignment,
            biomarkers=biomarkers,
            competing_mechanisms=competing_mechanisms,
            mechanistic_confidence=mechanistic_confidence,
            mechanism_dossiers=mechanism_dossiers,
            pipeline_hash=pipeline_hash,
        )

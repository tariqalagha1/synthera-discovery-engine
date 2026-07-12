"""Multi-Omics Intelligence Domain — VS-0012.

Integrates genomics, transcriptomics, proteomics, metabolomics, and
epigenomics evidence into Synthera's mechanism and biomarker intelligence.

Omics evidence supports prioritization, stratification, and mechanism
validation — it does not establish efficacy.

Governance: Association does not establish treatment response.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from synthera.state.schema import WorkflowState


class OmicsDomain(str):
    GENOMICS = "GENOMICS"
    TRANSCRIPTOMICS = "TRANSCRIPTOMICS"
    PROTEOMICS = "PROTEOMICS"
    METABOLOMICS = "METABOLOMICS"
    EPIGENOMICS = "EPIGENOMICS"


@dataclass
class OmicsProfile:
    profile_id: str
    domain: str
    drug_name: str
    target_gene: str
    variant_type: str = ""          # genomics
    expression_change: str = ""     # transcriptomics
    fold_change: float = 1.0
    p_value: str = ""
    protein_name: str = ""          # proteomics
    abundance_change: str = ""
    metabolite_name: str = ""       # metabolomics
    concentration_change: str = ""
    epigenetic_mark: str = ""       # epigenomics
    methylation_change: str = ""
    cohort_id: str = ""
    cohort_size: int = 0
    assay_platform: str = ""
    normalization_method: str = ""
    batch_corrected: bool = False
    provenance: str = ""
    confidence: float = 0.5

    @classmethod
    def from_dict(cls, d: dict) -> "OmicsProfile":
        fdefs = cls.__dataclass_fields__
        kwargs = {}
        for k in fdefs:
            v = d.get(k)
            if v is None:
                if isinstance(fdefs[k].default, float):
                    v = 0.0
                elif isinstance(fdefs[k].default, int):
                    v = 0
                elif isinstance(fdefs[k].default, bool):
                    v = False
                else:
                    v = ""
            kwargs[k] = v
        return cls(**kwargs)


VALID_OMICS_DOMAINS = {"GENOMICS", "TRANSCRIPTOMICS", "PROTEOMICS", "METABOLOMICS", "EPIGENOMICS"}


# ── Genomics Adapter ──

class GenomicsAdapter:
    """Interpret genomic variants (SNPs, CNVs, indels) relevant to drug targets."""

    def analyze(self, profiles: list[OmicsProfile]) -> list[dict]:
        results = []
        for p in profiles:
            if p.domain != "GENOMICS":
                continue
            significance = "PATHOGENIC" if p.p_value and float(p.p_value.replace("p<", "").strip() or "0.5") < 0.01 else \
                          "LIKELY_PATHOGENIC" if p.confidence >= 0.7 else "UNCERTAIN"
            results.append({
                "profile_id": p.profile_id,
                "drug_name": p.drug_name,
                "target_gene": p.target_gene,
                "variant_type": p.variant_type,
                "significance": significance,
                "cohort_id": p.cohort_id,
                "cohort_size": p.cohort_size,
                "platform": p.assay_platform,
                "confidence": p.confidence,
                "provenance": p.provenance,
            })
        return results


# ── Transcriptomics Adapter ──

class TranscriptomicsAdapter:
    """Analyze gene expression changes relevant to drug mechanism."""

    def analyze(self, profiles: list[OmicsProfile]) -> list[dict]:
        results = []
        for p in profiles:
            if p.domain != "TRANSCRIPTOMICS":
                continue
            direction = "UPREGULATED" if p.fold_change > 1.0 else "DOWNREGULATED" if p.fold_change < 1.0 else "UNCHANGED"
            significance = "SIGNIFICANT" if p.p_value and "0.05" not in p.p_value.replace("p>", "") else "TRENDING" if p.confidence >= 0.5 else "NOT_SIGNIFICANT"
            results.append({
                "profile_id": p.profile_id,
                "drug_name": p.drug_name,
                "target_gene": p.target_gene,
                "expression_change": p.expression_change,
                "fold_change": p.fold_change,
                "direction": direction,
                "significance": significance,
                "platform": p.assay_platform,
                "normalization": p.normalization_method,
                "batch_corrected": p.batch_corrected,
                "confidence": p.confidence,
                "provenance": p.provenance,
            })
        return results


# ── Proteomics Adapter ──

class ProteomicsAdapter:
    """Analyze protein abundance changes relevant to drug targets/pathways."""

    def analyze(self, profiles: list[OmicsProfile]) -> list[dict]:
        results = []
        for p in profiles:
            if p.domain != "PROTEOMICS":
                continue
            results.append({
                "profile_id": p.profile_id,
                "drug_name": p.drug_name,
                "protein_name": p.protein_name,
                "target_gene": p.target_gene,
                "abundance_change": p.abundance_change,
                "confidence": p.confidence,
                "platform": p.assay_platform,
                "normalization": p.normalization_method,
                "provenance": p.provenance,
            })
        return results


# ── Metabolomics Adapter ──

class MetabolomicsAdapter:
    """Analyze metabolite concentration changes in drug response."""

    def analyze(self, profiles: list[OmicsProfile]) -> list[dict]:
        results = []
        for p in profiles:
            if p.domain != "METABOLOMICS":
                continue
            results.append({
                "profile_id": p.profile_id,
                "drug_name": p.drug_name,
                "metabolite_name": p.metabolite_name,
                "concentration_change": p.concentration_change,
                "platform": p.assay_platform,
                "normalization": p.normalization_method,
                "confidence": p.confidence,
                "provenance": p.provenance,
            })
        return results


# ── Epigenomics Adapter ──

class EpigenomicsAdapter:
    """Analyze epigenetic modifications (methylation, histone marks) at drug target loci."""

    def analyze(self, profiles: list[OmicsProfile]) -> list[dict]:
        results = []
        for p in profiles:
            if p.domain != "EPIGENOMICS":
                continue
            results.append({
                "profile_id": p.profile_id,
                "drug_name": p.drug_name,
                "target_gene": p.target_gene,
                "epigenetic_mark": p.epigenetic_mark,
                "methylation_change": p.methylation_change,
                "platform": p.assay_platform,
                "confidence": p.confidence,
                "provenance": p.provenance,
            })
        return results


# ── Biomarker Fusion Engine ──

class BiomarkerFusionEngine:
    """Fuse biomarker evidence across omics domains — cross-omics integration."""

    def fuse(self, state: WorkflowState,
             genomics: list[dict], transcriptomics: list[dict],
             proteomics: list[dict], metabolomics: list[dict],
             epigenomics: list[dict]) -> list[dict]:

        biomarkers = []
        all_genes: dict[str, list[dict]] = {}

        # Collect evidence per gene across omics domains
        for g in genomics:
            gene = g["target_gene"]
            all_genes.setdefault(gene, []).append({"domain": "GENOMICS", "evidence": g})
        for t in transcriptomics:
            gene = t["target_gene"]
            all_genes.setdefault(gene, []).append({"domain": "TRANSCRIPTOMICS", "evidence": t})
        for p in proteomics:
            gene = p["target_gene"]
            all_genes.setdefault(gene, []).append({"domain": "PROTEOMICS", "evidence": p})
        for e in epigenomics:
            gene = e["target_gene"]
            all_genes.setdefault(gene, []).append({"domain": "EPIGENOMICS", "evidence": e})

        for gene, evidence_list in all_genes.items():
            domain_count = len({e["domain"] for e in evidence_list})
            avg_confidence = sum(e["evidence"].get("confidence", 0.5) for e in evidence_list) / max(len(evidence_list), 1)
            # Multi-omics concordance bonus
            concordance_bonus = 0.15 * (domain_count - 1)

            biomarkers.append({
                "biomarker_id": f"BIO-{gene}-{hash(gene) % 10000:04d}",
                "gene": gene,
                "omics_domains": list({e["domain"] for e in evidence_list}),
                "domain_count": domain_count,
                "evidence_count": len(evidence_list),
                "confidence": round(min(1.0, avg_confidence + concordance_bonus), 3),
                "priority": "HIGH" if domain_count >= 2 else "MODERATE" if domain_count >= 1 else "LOW",
                "governance_note": "Multi-omics biomarker is hypothesis-generating — prospective validation required",
            })

        return sorted(biomarkers, key=lambda b: b["confidence"], reverse=True)


# ── Molecular Stratification Engine ──

class MolecularStratificationEngine:
    """Identify molecular subtypes and responder populations from omics signatures."""

    def stratify(self, genomics: list[dict], transcriptomics: list[dict]) -> list[dict]:
        subtypes = []

        # Check for variant-based subtypes
        pathogenic_variants = [g for g in genomics if g.get("significance") == "PATHOGENIC"]
        if pathogenic_variants:
            subtypes.append({
                "subtype_id": "SUB-GEN-001",
                "subtype_name": "Pathogenic Variant Carrier",
                "source": "GENOMICS",
                "gene_count": len(pathogenic_variants),
                "genes": [g["target_gene"] for g in pathogenic_variants],
                "estimated_prevalence": f"{max(1, len(pathogenic_variants) * 5)}%",
                "therapeutic_implication": "May show enhanced target engagement",
            })

        # Expression-based subtypes
        upregulated = [t for t in transcriptomics if t.get("direction") == "UPREGULATED"]
        downregulated = [t for t in transcriptomics if t.get("direction") == "DOWNREGULATED"]
        if upregulated:
            subtypes.append({
                "subtype_id": "SUB-EXP-001",
                "subtype_name": "Target Overexpression",
                "source": "TRANSCRIPTOMICS",
                "gene_count": len(upregulated),
                "genes": [t["target_gene"] for t in upregulated],
                "estimated_prevalence": f"{len(upregulated) * 8}%",
                "therapeutic_implication": "Higher target expression may predict better response",
            })
        if downregulated:
            subtypes.append({
                "subtype_id": "SUB-EXP-002",
                "subtype_name": "Target Underexpression",
                "source": "TRANSCRIPTOMICS",
                "gene_count": len(downregulated),
                "genes": [t["target_gene"] for t in downregulated],
                "estimated_prevalence": f"{len(downregulated) * 10}%",
                "therapeutic_implication": "May show reduced target-mediated effects",
            })

        return subtypes


# ── Omics Confidence Engine ──

class OmicsConfidenceEngine:
    """Score confidence in omics-derived findings across domains."""

    def score(self, genomics: list[dict], transcriptomics: list[dict],
              proteomics: list[dict], metabolomics: list[dict],
              epigenomics: list[dict], biomarkers: list[dict]) -> dict:

        domain_scores = {}
        for name, data in [("GENOMICS", genomics), ("TRANSCRIPTOMICS", transcriptomics),
                           ("PROTEOMICS", proteomics), ("METABOLOMICS", metabolomics),
                           ("EPIGENOMICS", epigenomics)]:
            if data:
                avg = sum(d.get("confidence", 0.5) for d in data) / len(data)
                domain_scores[name] = round(avg, 3)
            else:
                domain_scores[name] = 0.0

        # Cross-omics concordance
        bio_domain_counts = [b["domain_count"] for b in biomarkers]
        concordance = sum(bio_domain_counts) / max(len(bio_domain_counts), 1)

        # Cohort quality
        cohort_sizes = []
        for data_list in [genomics, transcriptomics, proteomics, metabolomics, epigenomics]:
            for d in data_list:
                cs = d.get("cohort_size", 0)
                if cs:
                    cohort_sizes.append(cs)

        avg_cohort = sum(cohort_sizes) / max(len(cohort_sizes), 1) if cohort_sizes else 0
        cohort_score = min(1.0, avg_cohort / 500)

        composite = (
            sum(domain_scores.values()) / 5 * 0.40 +
            concordance / 3.0 * 0.35 +
            cohort_score * 0.25
        )

        return {
            "domain_scores": domain_scores,
            "cross_omics_concordance": round(concordance, 3),
            "average_cohort_size": int(avg_cohort),
            "cohort_quality_score": round(cohort_score, 3),
            "composite_confidence": round(min(1.0, composite), 3),
            "confidence_tier": "HIGH" if composite >= 0.70 else "MODERATE" if composite >= 0.45 else "LOW",
            "governance_note": "Omics confidence reflects data quality and concordance — not clinical validity",
        }


# ── Pipeline Result ──

@dataclass
class OmicsResult:
    profiles: list[OmicsProfile]
    genomics: list[dict]
    transcriptomics: list[dict]
    proteomics: list[dict]
    metabolomics: list[dict]
    epigenomics: list[dict]
    biomarkers: list[dict]
    subtypes: list[dict]
    confidence: dict
    pipeline_hash: str = ""


# ── Pipeline ──

class OmicsPipeline:
    def __init__(self):
        self.genomics = GenomicsAdapter()
        self.transcriptomics = TranscriptomicsAdapter()
        self.proteomics = ProteomicsAdapter()
        self.metabolomics = MetabolomicsAdapter()
        self.epigenomics = EpigenomicsAdapter()
        self.biomarker_fusion = BiomarkerFusionEngine()
        self.stratification = MolecularStratificationEngine()
        self.confidence = OmicsConfidenceEngine()

    def _ingest(self, records: list[dict]) -> list[OmicsProfile]:
        results = []
        for r in records:
            try:
                p = OmicsProfile.from_dict(r)
                if p.domain not in VALID_OMICS_DOMAINS:
                    continue
                if not p.profile_id or not p.provenance:
                    continue
                results.append(p)
            except Exception:
                continue
        return results

    def process(self, records: list[dict], state: WorkflowState) -> OmicsResult:
        profiles = self._ingest(records)

        # Run domain adapters
        genomics = self.genomics.analyze(profiles)
        transcriptomics = self.transcriptomics.analyze(profiles)
        proteomics = self.proteomics.analyze(profiles)
        metabolomics = self.metabolomics.analyze(profiles)
        epigenomics = self.epigenomics.analyze(profiles)

        # Fuse biomarkers
        biomarkers = self.biomarker_fusion.fuse(
            state, genomics, transcriptomics, proteomics, metabolomics, epigenomics,
        )

        # Stratify molecular subtypes
        subtypes = self.stratification.stratify(genomics, transcriptomics)

        # Score confidence
        confidence = self.confidence.score(
            genomics, transcriptomics, proteomics, metabolomics, epigenomics, biomarkers,
        )

        # ── Populate scientific state ──
        sci = state.scientific_state

        # Enrich mechanism dossiers with omics biomarkers
        if sci.mechanism_dossiers:
            dossier = sci.mechanism_dossiers[0]
            existing_biomarkers = dossier.get("biomarkers", [])
            new_biomarkers = [b["biomarker_id"] for b in biomarkers]
            dossier["biomarkers"] = list(set(existing_biomarkers + new_biomarkers))
            dossier["omics_evidence"] = {
                "genomic_variants": len(genomics),
                "transcriptomic_signatures": len(transcriptomics),
                "proteomic_signatures": len(proteomics),
                "metabolomic_signatures": len(metabolomics),
                "epigenomic_marks": len(epigenomics),
                "fused_biomarkers": len(biomarkers),
                "molecular_subtypes": len(subtypes),
                "omics_confidence": confidence["confidence_tier"],
            }

        # Negative evidence: low-confidence biomarkers
        sci.negative_evidence.extend([
            {
                "evidence_id": f"OMICS-NEG-{b['biomarker_id']}",
                "support_direction": "LOW_OMICS_CONFIDENCE",
                "source_type": "OMICS",
                "reason": f"Biomarker confidence {b['confidence']}: single-domain evidence only",
                "provenance": "Multi-omics fusion engine",
            }
            for b in biomarkers if b["domain_count"] < 2
        ])

        # Contradictions: conflicting omics signals
        for b in biomarkers:
            if b["domain_count"] >= 2:
                sci.contradictions.append({
                    "contradiction_id": f"CONTR-OMICS-{b['biomarker_id']}",
                    "type": "MULTI_OMICS_CONCORDANCE",
                    "signal_id": b["gene"],
                    "details": [f"Evidence from {b['domain_count']} omics domains: {b['omics_domains']}"],
                    "source": "OMICS_DOMAIN",
                })

        pipeline_data = {
            "profile_count": len(profiles),
            "domains_covered": list({p.domain for p in profiles}),
            "biomarker_count": len(biomarkers),
            "subtype_count": len(subtypes),
            "confidence": confidence["composite_confidence"],
        }
        pipeline_hash = hashlib.sha256(
            json.dumps(pipeline_data, sort_keys=True, default=str).encode()
        ).hexdigest()

        return OmicsResult(
            profiles=profiles,
            genomics=genomics,
            transcriptomics=transcriptomics,
            proteomics=proteomics,
            metabolomics=metabolomics,
            epigenomics=epigenomics,
            biomarkers=biomarkers,
            subtypes=subtypes,
            confidence=confidence,
            pipeline_hash=pipeline_hash,
        )

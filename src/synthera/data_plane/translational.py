"""Translational Evidence Domain — VS-0013.

Bridges discovery evidence and real-world development decisions.
Evaluates translational readiness, risk, and feasibility across
10 assessment dimensions while preserving uncertainty and
scientific integrity.

This is a cross-domain fusion domain — it consumes evidence from ALL
prior domains and produces translational readiness assessments.

Governance rules:
- Does NOT claim efficacy
- Does NOT predict regulatory outcomes
- Preserves uncertainty statements explicitly
- Preserves contradictions and competing explanations
- Identifies evidence gaps as findings (not failures)
- Negative evidence is preserved and highlighted as risk
- All provenance chains remain intact

Pattern B: Fusion Domain — reads from WorkflowState, no test dataset needed.
"""

from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from synthera.state.schema import WorkflowState


# ── Governance ──

GOVERNANCE_STATEMENT = (
    "Translational evidence is an assessment of readiness, not a prediction of success. "
    "It does not claim efficacy, predict regulatory outcomes, or guarantee clinical translation. "
    "All uncertainty is preserved. All contradictions are preserved. "
    "Evidence gaps are identified explicitly. "
    "Business does not override science. Science does not override safety."
)

# ── Readiness Tiers ──

READINESS_TIERS = {
    (0.80, 1.01): "DEVELOPMENT_READY — Multiple converging evidence lines; minimal gaps",
    (0.60, 0.80): "ADVANCED — Strong evidence in most domains; some gaps addressable",
    (0.40, 0.60): "MODERATE — Evidence exists but significant gaps remain",
    (0.20, 0.40): "EARLY — Limited translational evidence; substantial gaps",
    (0.00, 0.20): "SPECULATIVE — Theoretical basis only; no translational evidence",
}


def _readiness_tier(score: float) -> str:
    for (lo, hi), label in READINESS_TIERS.items():
        if lo <= score < hi:
            return label
    return "SPECULATIVE"


# ── Assessment Dimensions ──

class EvidenceMaturityAssessor:
    """Assess the maturity and quality of supporting evidence."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state

        # Count evidence across domains
        literature_count = len(sci.literature_evidence)
        traditional_count = len(sci.traditional_evidence)
        rwe_count = len(sci.rwe_evidence)
        serendipity_count = len(sci.serendipity_signals)
        mechanism_count = len(sci.mechanism_dossiers)
        graph_count = len(sci.graph_predictions)

        total_evidence = (
            literature_count + traditional_count + rwe_count
            + serendipity_count + mechanism_count + graph_count
        )

        # Domain diversity score
        domains_with_evidence = sum(1 for c in [
            literature_count, traditional_count, rwe_count,
            serendipity_count, mechanism_count, graph_count,
        ] if c > 0)
        diversity_score = min(1.0, domains_with_evidence / 6.0)

        # Evidence quality (weighted by domain confidence)
        all_confidences = self._collect_confidences(sci)
        mean_confidence = (
            sum(all_confidences) / len(all_confidences)
        ) if all_confidences else 0.0

        # Maturity score: combination of volume, diversity, and quality
        volume_score = min(1.0, total_evidence / 20.0)
        maturity_score = round(
            volume_score * 0.30 + diversity_score * 0.30 + mean_confidence * 0.40, 3
        )

        gaps = []
        if literature_count == 0:
            gaps.append("No literature evidence")
        if rwe_count == 0:
            gaps.append("No real-world evidence")
        if mechanism_count == 0:
            gaps.append("No mechanism dossiers")
        if domains_with_evidence < 3:
            gaps.append(f"Only {domains_with_evidence}/6 evidence domains populated")

        return {
            "dimension": "evidence_maturity",
            "score": maturity_score,
            "tier": _readiness_tier(maturity_score),
            "total_evidence_items": total_evidence,
            "domain_diversity": domains_with_evidence,
            "mean_confidence": round(mean_confidence, 3),
            "gaps": gaps,
            "uncertainty": (
                "Evidence maturity does not guarantee translational validity. "
                "Small sample sizes and domain gaps reduce confidence."
            ),
        }

    def _collect_confidences(self, sci) -> list[float]:
        confidences = []
        for domain in [
            sci.literature_evidence, sci.traditional_evidence,
            sci.rwe_evidence, sci.serendipity_signals,
            sci.mechanism_dossiers, sci.graph_predictions,
        ]:
            for item in domain:
                c = item.get("confidence", 0.0)
                if isinstance(c, (int, float)):
                    confidences.append(float(c))
        return confidences


class BiomarkerReadinessAssessor:
    """Assess whether biomarkers are identified and validated for translation."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state

        biomarkers: list[dict] = []
        for mech in sci.mechanism_dossiers:
            for bm in mech.get("biomarkers", []):
                if bm not in biomarkers:
                    biomarkers.append(bm)

        # Check safety profiles for biomarker mentions
        safety_bm_count = sum(
            1 for sf in sci.molecular_safety_profiles
            if sf.get("biomarkers")
        )

        biomarker_count = len(biomarkers) + safety_bm_count
        score = min(1.0, biomarker_count / 5.0) if biomarker_count > 0 else 0.1

        return {
            "dimension": "biomarker_readiness",
            "score": round(score, 3),
            "tier": _readiness_tier(score),
            "biomarkers_identified": biomarker_count,
            "biomarker_sources": {
                "mechanism_dossiers": len(biomarkers),
                "safety_profiles": safety_bm_count,
            },
            "gaps": (
                ["No biomarkers identified — translational bridging not possible"]
                if biomarker_count == 0 else []
            ),
            "uncertainty": (
                "Biomarker identification does not guarantee clinical validation. "
                "Biomarkers require independent analytical and clinical validation."
            ),
        }


class EndpointReadinessAssessor:
    """Assess whether clinical endpoints are defined and validated."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state

        # Endpoints from literature and RWE
        endpoint_hints = 0
        for lit in sci.literature_evidence:
            if lit.get("endpoint") or lit.get("outcome"):
                endpoint_hints += 1

        for rwe in sci.rwe_evidence:
            if rwe.get("endpoint") or rwe.get("outcome"):
                endpoint_hints += 1

        # Endpoints from mechanisms (pathway-based surrogate endpoints)
        mechanism_endpoints = sum(
            1 for m in sci.mechanism_dossiers
            if m.get("pathways") and len(m.get("pathways", [])) > 0
        )

        total_hints = endpoint_hints + mechanism_endpoints
        score = min(1.0, total_hints / 8.0) if total_hints > 0 else 0.05

        return {
            "dimension": "endpoint_readiness",
            "score": round(score, 3),
            "tier": _readiness_tier(score),
            "endpoint_leads": total_hints,
            "from_literature_rwe": endpoint_hints,
            "from_mechanisms": mechanism_endpoints,
            "gaps": (
                ["No clinical endpoints identified — endpoint strategy not assessable"]
                if total_hints == 0 else []
            ),
            "uncertainty": (
                "Endpoint leads are hypotheses, not validated clinical endpoints. "
                "Regulatory endpoint qualification is a separate process."
            ),
        }


class PatientStratificationAssessor:
    """Assess readiness for patient stratification and subpopulation targeting."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state

        # Population signals from RWE
        populations = set()
        for rwe in sci.rwe_evidence:
            pop = rwe.get("population", "")
            if pop:
                populations.add(pop)

        # Biomarker-based stratification from mechanisms
        stratification_hints = sum(
            1 for m in sci.mechanism_dossiers
            if m.get("biomarkers") and len(m.get("biomarkers", [])) > 0
        )

        score = 0.0
        if populations or stratification_hints > 0:
            score = min(1.0, (len(populations) + stratification_hints) / 6.0)
        else:
            score = 0.05

        return {
            "dimension": "patient_stratification",
            "score": round(score, 3),
            "tier": _readiness_tier(score),
            "population_signals": len(populations),
            "biomarker_stratification_hints": stratification_hints,
            "populations_identified": sorted(populations) if populations else [],
            "gaps": (
                ["No population signals or stratification biomarkers identified"]
                if not populations and stratification_hints == 0 else []
            ),
            "uncertainty": (
                "Population signals are observational, not stratified trial evidence. "
                "Subpopulation hypotheses require prospective validation."
            ),
        }


class PopulationTransferabilityAssessor:
    """Assess evidence transferability across populations."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state

        # Count distinct populations from all evidence
        populations = set()
        for domain in [
            sci.literature_evidence, sci.rwe_evidence,
            sci.traditional_evidence, sci.natural_product_evidence,
        ]:
            for item in domain:
                pop = item.get("population", "")
                if pop:
                    populations.add(pop)

        transferability_score = min(1.0, len(populations) / 4.0) if populations else 0.1

        return {
            "dimension": "population_transferability",
            "score": round(transferability_score, 3),
            "tier": _readiness_tier(transferability_score),
            "distinct_populations": len(populations),
            "populations": sorted(populations) if populations else [],
            "gaps": (
                ["Single-population evidence — transferability to other populations unknown"]
                if len(populations) <= 1 else []
            ),
            "uncertainty": (
                "Population transferability requires bridging studies. "
                "Pharmacokinetic, pharmacodynamic, and genetic differences "
                "may affect efficacy and safety across populations."
            ),
        }


class OperationalFeasibilityAssessor:
    """Assess operational feasibility of translation."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state

        # Operational signals from safety and mechanism data
        safety_items = len(sci.molecular_safety_profiles)
        mechanism_items = len(sci.mechanism_dossiers)
        graph_items = len(sci.graph_predictions)

        # More data = more operational feasibility (targets understood, safety profiled)
        data_coverage = safety_items + mechanism_items + graph_items
        score = min(1.0, data_coverage / 10.0) if data_coverage > 0 else 0.05

        return {
            "dimension": "operational_feasibility",
            "score": round(score, 3),
            "tier": _readiness_tier(score),
            "safety_profiles": safety_items,
            "mechanism_dossiers": mechanism_items,
            "computational_predictions": graph_items,
            "gaps": (
                ["Insufficient data to assess operational feasibility"]
                if data_coverage == 0 else []
            ),
            "uncertainty": (
                "Operational feasibility is an assessment of data readiness, "
                "not a guarantee of trial operational success."
            ),
        }


class ImplementationFeasibilityAssessor:
    """Assess practical implementation feasibility."""

    def assess(self, state: WorkflowState) -> dict:
        # Implementation feasibility builds on operational + mechanism data
        sci = state.scientific_state
        mechanism_count = len(sci.mechanism_dossiers)
        safety_count = len(sci.molecular_safety_profiles)

        # Implementation is feasible when mechanisms AND safety are understood
        if mechanism_count > 0 and safety_count > 0:
            score = min(1.0, (mechanism_count + safety_count) / 8.0)
        elif mechanism_count > 0 or safety_count > 0:
            score = 0.3  # Partial
        else:
            score = 0.05

        return {
            "dimension": "implementation_feasibility",
            "score": round(score, 3),
            "tier": _readiness_tier(score),
            "mechanisms_available": mechanism_count > 0,
            "safety_profiled": safety_count > 0,
            "gaps": (
                ["Mechanism understanding required for implementation planning"]
                if mechanism_count == 0 else []
            ) + (
                ["Safety profiling required for implementation planning"]
                if safety_count == 0 else []
            ),
            "uncertainty": (
                "Implementation feasibility is an operational assessment. "
                "Actual implementation requires detailed project planning, "
                "resource allocation, and regulatory engagement."
            ),
        }


class TranslationalRiskAssessor:
    """Assess translational risks across all dimensions."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state

        risks = []

        # Evidence gap risk
        evidence_count = (
            len(sci.literature_evidence) + len(sci.rwe_evidence)
            + len(sci.mechanism_dossiers)
        )
        if evidence_count < 5:
            risks.append({
                "risk": "EVIDENCE_GAP",
                "severity": "HIGH" if evidence_count < 3 else "MEDIUM",
                "detail": f"Only {evidence_count} primary evidence items",
            })

        # Contradiction risk
        contradiction_count = len(sci.contradictions)
        if contradiction_count > 0:
            risks.append({
                "risk": "EVIDENCE_CONTRADICTION",
                "severity": "MEDIUM",
                "detail": f"{contradiction_count} contradictions preserved in evidence",
            })

        # Negative evidence risk
        neg_count = len(sci.negative_evidence)
        if neg_count > 0:
            risks.append({
                "risk": "NEGATIVE_EVIDENCE",
                "severity": "LOW" if neg_count <= 2 else "MEDIUM",
                "detail": f"{neg_count} negative evidence findings",
            })

        # Safety risk
        safety_count = len(sci.molecular_safety_profiles)
        if safety_count == 0:
            risks.append({
                "risk": "SAFETY_UNKNOWN",
                "severity": "HIGH",
                "detail": "No molecular safety profiles — translational risk elevated",
            })

        # Mechanism risk
        if len(sci.mechanism_dossiers) == 0:
            risks.append({
                "risk": "MECHANISM_UNKNOWN",
                "severity": "HIGH",
                "detail": "No mechanism dossiers — biological plausibility unassessed",
            })

        risk_score = max(0.0, 1.0 - len(risks) * 0.15)

        return {
            "dimension": "translational_risk",
            "score": round(risk_score, 3),
            "tier": _readiness_tier(risk_score),
            "risks_identified": len(risks),
            "risks": risks,
            "uncertainty": (
                "Translational risk assessment identifies known risks only. "
                "Unknown risks (including off-target effects, rare adverse events, "
                "and long-term outcomes) are not captured."
            ),
        }


class EvidenceGapAssessor:
    """Systematically identify evidence gaps across all dimensions."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        gaps = []

        domain_checks = [
            ("literature_evidence", "Literature evidence"),
            ("traditional_evidence", "Traditional/natural product evidence"),
            ("rwe_evidence", "Real-world evidence"),
            ("serendipity_signals", "Serendipity signals"),
            ("mechanism_dossiers", "Mechanism of action"),
            ("graph_predictions", "Computational target predictions"),
            ("molecular_safety_profiles", "Molecular safety profiles"),
        ]

        for field, label in domain_checks:
            items = getattr(sci, field, [])
            if len(items) == 0:
                gaps.append({
                    "domain": field,
                    "label": label,
                    "status": "MISSING",
                    "impact": "Reduces confidence in translational readiness",
                })
            elif len(items) < 3:
                gaps.append({
                    "domain": field,
                    "label": label,
                    "status": "SPARSE",
                    "count": len(items),
                    "impact": "Limited evidence — confidence reduced",
                })

        # Translational-specific gaps
        if len(sci.translational_assessments) == 0:
            gaps.append({
                "domain": "translational_assessments",
                "label": "Translational assessment",
                "status": "MISSING",
                "impact": "No prior translational evaluation exists — this is the first",
            })

        has_gaps = len(gaps) > 0
        score = max(0.1, 1.0 - len(gaps) * 0.10)

        return {
            "dimension": "evidence_gaps",
            "score": round(score, 3),
            "tier": _readiness_tier(score),
            "total_gaps": len(gaps),
            "gaps": gaps,
            "uncertainty": (
                "Evidence gap identification is systematic but not exhaustive. "
                "Gaps may exist in areas not yet evaluated. "
                "All gaps are findings — not failures."
            ),
        }


class DevelopmentReadinessAssessor:
    """Aggregate all dimensions into an overall development readiness score."""

    def assess(self, assessments: list[dict]) -> dict:
        scores = [a["score"] for a in assessments]
        if not scores:
            return {
                "dimension": "development_readiness",
                "score": 0.0,
                "tier": "SPECULATIVE",
                "overall_confidence": 0.0,
                "contributing_dimensions": 0,
                "uncertainty": "No assessments available",
            }

        # Weighted average — core dimensions weight more
        weights = {
            "evidence_maturity": 0.20,
            "biomarker_readiness": 0.10,
            "endpoint_readiness": 0.10,
            "patient_stratification": 0.10,
            "population_transferability": 0.10,
            "operational_feasibility": 0.10,
            "implementation_feasibility": 0.10,
            "translational_risk": 0.10,
            "evidence_gaps": 0.10,
        }

        weighted_sum = 0.0
        total_weight = 0.0
        for a in assessments:
            dim = a.get("dimension", "")
            w = weights.get(dim, 0.10)
            weighted_sum += a["score"] * w
            total_weight += w

        overall = round(weighted_sum / total_weight, 3) if total_weight > 0 else 0.0

        return {
            "dimension": "development_readiness",
            "score": overall,
            "tier": _readiness_tier(overall),
            "contributing_dimensions": len(assessments),
            "dimension_scores": {
                a["dimension"]: a["score"] for a in assessments
            },
            "uncertainty": (
                "Development readiness is a multi-dimensional assessment, "
                "not a prediction of development success. "
                "All component uncertainties are preserved in individual assessments."
            ),
        }


# ── Translational Pipeline ──

@dataclass
class TranslationalResult:
    """Complete translational evidence result."""
    assessments: list[dict] = field(default_factory=list)
    development_readiness: dict = field(default_factory=dict)
    evidence_gaps: list[dict] = field(default_factory=list)
    risks: list[dict] = field(default_factory=list)
    governance: str = GOVERNANCE_STATEMENT
    pipeline_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "assessments": self.assessments,
            "development_readiness": self.development_readiness,
            "evidence_gaps": self.evidence_gaps,
            "risks": self.risks,
            "governance": self.governance,
            "pipeline_hash": self.pipeline_hash,
        }


class TranslationalPipeline:
    """Translational evidence pipeline — bridges discovery to development.

    Evaluates 10 assessment dimensions and produces a governed
    translational readiness assessment. All uncertainties are
    explicitly preserved. Contradictions and negative evidence
    are surfaced as risks, never suppressed.

    Governance:
    - Does NOT claim efficacy
    - Does NOT predict regulatory outcomes
    - Preserves all uncertainty statements
    - Identifies evidence gaps explicitly
    - Maintains complete provenance
    """

    def __init__(self):
        self.evidence_maturity = EvidenceMaturityAssessor()
        self.biomarker_readiness = BiomarkerReadinessAssessor()
        self.endpoint_readiness = EndpointReadinessAssessor()
        self.patient_stratification = PatientStratificationAssessor()
        self.population_transferability = PopulationTransferabilityAssessor()
        self.operational_feasibility = OperationalFeasibilityAssessor()
        self.implementation_feasibility = ImplementationFeasibilityAssessor()
        self.translational_risk = TranslationalRiskAssessor()
        self.evidence_gaps = EvidenceGapAssessor()
        self.development_readiness = DevelopmentReadinessAssessor()

    def process(self, state: WorkflowState) -> TranslationalResult:
        """Run the full translational evidence pipeline."""
        assessments = [
            self.evidence_maturity.assess(state),
            self.biomarker_readiness.assess(state),
            self.endpoint_readiness.assess(state),
            self.patient_stratification.assess(state),
            self.population_transferability.assess(state),
            self.operational_feasibility.assess(state),
            self.implementation_feasibility.assess(state),
            self.translational_risk.assess(state),
            self.evidence_gaps.assess(state),
        ]

        development = self.development_readiness.assess(assessments)

        # Extract gaps and risks
        gaps = [
            g for a in assessments
            if a["dimension"] == "evidence_gaps"
            for g in a.get("gaps", [])
        ]
        risks = [
            r for a in assessments
            if a["dimension"] == "translational_risk"
            for r in a.get("risks", [])
        ]

        # Compute pipeline hash for provenance
        pipeline_data = {
            "assessments": assessments,
            "development_readiness": development,
        }
        pipeline_hash = hashlib.sha256(
            json.dumps(pipeline_data, sort_keys=True, default=str).encode()
        ).hexdigest()

        return TranslationalResult(
            assessments=assessments,
            development_readiness=development,
            evidence_gaps=gaps,
            risks=risks,
            pipeline_hash=pipeline_hash,
        )

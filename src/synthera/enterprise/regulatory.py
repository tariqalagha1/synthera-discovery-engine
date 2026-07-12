"""Regulatory Intelligence and Development Strategy — VS-0011.

Translates scientific opportunities into realistic development pathways.
Supports FDA, EMA, MHRA, PMDA, Health Canada, Saudi FDA regulatory frameworks.

This is a planning and prioritization domain — it does not generate
scientific evidence and does not claim approval likelihood.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

from synthera.state.schema import WorkflowState


class RegulatoryAgency(str, Enum):
    FDA = "FDA"
    EMA = "EMA"
    MHRA = "MHRA"
    PMDA = "PMDA"
    HEALTH_CANADA = "HEALTH_CANADA"
    SAUDI_FDA = "SAUDI_FDA"


class DevelopmentPhase(str, Enum):
    PRECLINICAL = "PRECLINICAL"
    PHASE_I = "PHASE_I"
    PHASE_II = "PHASE_II"
    PHASE_III = "PHASE_III"
    SUBMISSION = "SUBMISSION"
    POST_MARKET = "POST_MARKET"


class RegulatoryPathway(str, Enum):
    STANDARD_NDA = "STANDARD_NDA"
    FIFTYFIVE_B_TWO = "505_B_2"      # repurposing pathway
    ABBREVIATED_NDA = "ANDA"
    BIOLOGICS_LICENSE = "BLA"
    ORPHAN_DRUG = "ORPHAN_DRUG"
    BREAKTHROUGH_THERAPY = "BREAKTHROUGH_THERAPY"
    ACCELERATED_APPROVAL = "ACCELERATED_APPROVAL"
    PRIORITY_REVIEW = "PRIORITY_REVIEW"
    FAST_TRACK = "FAST_TRACK"
    CONDITIONAL_APPROVAL = "CONDITIONAL_APPROVAL"  # EMA


class ExclusivityType(str, Enum):
    NEW_CHEMICAL_ENTITY = "NCE_5_YEAR"
    NEW_CLINICAL_INVESTIGATION = "NCI_3_YEAR"
    ORPHAN_DRUG = "ORPHAN_7_YEAR"
    PEDIATRIC = "PEDIATRIC_6_MONTH"
    GENERIC_CHALLENGE = "GENERIC_180_DAY"
    DATA_EXCLUSIVITY_EU = "DATA_8_PLUS_2_YEAR"
    NO_EXCLUSIVITY = "NO_EXCLUSIVITY"


# ═══════════════════════════════════════════
# Regulatory Pathway Engine
# ═══════════════════════════════════════════

class RegulatoryPathwayEngine:
    """Determine applicable regulatory pathways based on drug characteristics."""

    def analyze(self, state: WorkflowState, target_agency: RegulatoryAgency) -> dict:
        sci = state.scientific_state
        drug_name = sci.normalized_entities.get("drug_name", "UNKNOWN")
        disease_name = sci.normalized_entities.get("disease_name", "UNKNOWN")

        pathways = []
        is_repurposing = self._is_repurposing(sci)
        unmet_need = self._unmet_need(disease_name)
        safety_risk = self._safety_risk(sci)

        # Primary pathway
        if is_repurposing:
            pathways.append({
                "pathway": RegulatoryPathway.FIFTYFIVE_B_TWO.value,
                "rationale": "Existing drug with established safety profile — repurposing pathway available",
                "feasibility": "HIGH",
                "timeline_reduction_months": 12,
            })
        else:
            pathways.append({
                "pathway": RegulatoryPathway.STANDARD_NDA.value,
                "rationale": "Novel molecular entity — standard NDA pathway",
                "feasibility": "MODERATE",
                "timeline_reduction_months": 0,
            })

        # Expedited pathways
        if unmet_need >= 0.75:
            pathways.append({
                "pathway": RegulatoryPathway.FAST_TRACK.value,
                "rationale": "High unmet medical need — Fast Track designation may apply",
                "feasibility": "HIGH",
                "timeline_reduction_months": 6,
            })
            pathways.append({
                "pathway": RegulatoryPathway.BREAKTHROUGH_THERAPY.value,
                "rationale": "Potential for substantial improvement over existing therapies",
                "feasibility": "MODERATE" if safety_risk > 0.3 else "HIGH",
                "timeline_reduction_months": 8,
            })

        if self._is_rare_disease(disease_name):
            pathways.append({
                "pathway": RegulatoryPathway.ORPHAN_DRUG.value,
                "rationale": "Rare disease indication — Orphan Drug designation eligible",
                "feasibility": "HIGH",
                "timeline_reduction_months": 4,
            })

        # Agency-specific pathways
        if target_agency == RegulatoryAgency.EMA:
            pathways.append({
                "pathway": RegulatoryPathway.CONDITIONAL_APPROVAL.value,
                "rationale": "EMA Conditional Marketing Authorization — less comprehensive data acceptable",
                "feasibility": "MODERATE",
                "timeline_reduction_months": 6,
            })
        elif target_agency == RegulatoryAgency.FDA:
            pathways.append({
                "pathway": RegulatoryPathway.ACCELERATED_APPROVAL.value,
                "rationale": "FDA Accelerated Approval — surrogate endpoint may be acceptable",
                "feasibility": "MODERATE" if unmet_need >= 0.6 else "LOW",
                "timeline_reduction_months": 8,
            })

        return {
            "drug_name": drug_name,
            "disease_name": disease_name,
            "target_agency": target_agency.value,
            "is_repurposing": is_repurposing,
            "unmet_need_score": unmet_need,
            "safety_risk": safety_risk,
            "pathways": pathways,
            "primary_pathway": pathways[0]["pathway"],
            "total_timeline_reduction_months": sum(p["timeline_reduction_months"] for p in pathways),
            "governance_note": "Pathway analysis is strategic planning — does not guarantee designation",
        }

    def _is_repurposing(self, sci) -> bool:
        for cand in sci.candidate_pool:
            if "repurposing" in str(cand.get("hypothesis_type", "")).lower():
                return True
        return False

    def _unmet_need(self, disease: str) -> float:
        scores = {
            "multiple myeloma": 0.85, "melanoma": 0.75, "pancreatic cancer": 0.95,
            "alzheimer": 0.92, "type 2 diabetes": 0.55, "obesity": 0.65,
            "erectile dysfunction": 0.30, "hypertension": 0.25,
        }
        return scores.get(disease.lower(), 0.50)

    def _safety_risk(self, sci) -> float:
        for profile in sci.molecular_safety_profiles:
            return 1.0 - profile.get("safety_score", 0.5)
        return 0.2

    def _is_rare_disease(self, disease: str) -> bool:
        rare = ["multiple myeloma", "melanoma", "pancreatic cancer", "glioma"]
        return disease.lower() in rare


# ═══════════════════════════════════════════
# Evidence Gap Analyzer
# ═══════════════════════════════════════════

class EvidenceGapAnalyzer:
    """Identify gaps in the evidence package that regulators will require."""

    REQUIRED_EVIDENCE = {
        "PRECLINICAL": ["in_vitro_pharmacology", "animal_efficacy", "pk_pd_modeling"],
        "PHASE_I": ["safety_pharmacology", "dose_range", "healthy_volunteer_tox"],
        "PHASE_II": ["dose_finding", "preliminary_efficacy", "biomarker_validation"],
        "PHASE_III": ["confirmatory_efficacy", "long_term_safety", "comparative_effectiveness"],
        "SUBMISSION": ["integrated_summary_safety", "integrated_summary_efficacy", "cmc_data"],
    }

    def analyze(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        drug_name = sci.normalized_entities.get("drug_name", "UNKNOWN")

        gaps = []
        for phase, required in self.REQUIRED_EVIDENCE.items():
            phase_gaps = []
            for evidence_type in required:
                if not self._has_evidence(sci, evidence_type):
                    phase_gaps.append(evidence_type)
            if phase_gaps:
                gaps.append({
                    "phase": phase,
                    "missing_evidence": phase_gaps,
                    "gap_count": len(phase_gaps),
                    "severity": "CRITICAL" if len(phase_gaps) >= 2 else "MODERATE",
                })

        total_gaps = sum(g["gap_count"] for g in gaps)

        return {
            "drug_name": drug_name,
            "gaps": gaps,
            "total_gaps": total_gaps,
            "gap_severity": "HIGH" if total_gaps >= 8 else "MODERATE" if total_gaps >= 4 else "LOW",
            "governance_note": "Evidence gaps are planning inputs — not regulatory decisions",
        }

    def _has_evidence(self, sci, evidence_type: str) -> bool:
        # In production: query evidence registry
        if evidence_type in ("in_vitro_pharmacology", "pk_pd_modeling"):
            return bool(sci.mechanism_dossiers)
        if "safety" in evidence_type:
            return bool(sci.molecular_safety_profiles)
        if "efficacy" in evidence_type:
            return bool(sci.candidate_pool) and bool(sci.graph_predictions)
        if "biomarker" in evidence_type:
            return any("biomarker" in str(d) for d in sci.mechanism_dossiers)
        return False


# ═══════════════════════════════════════════
# Study Recommendation Engine
# ═══════════════════════════════════════════

class StudyRecommendationEngine:
    """Recommend studies required to close evidence gaps for regulatory submission."""

    def recommend(self, state: WorkflowState, evidence_gaps: dict,
                  target_agency: RegulatoryAgency) -> dict:
        sci = state.scientific_state
        drug_name = sci.normalized_entities.get("drug_name", "UNKNOWN")

        studies = []
        for gap_group in evidence_gaps.get("gaps", []):
            for missing in gap_group["missing_evidence"]:
                studies.append({
                    "study_type": self._study_for_gap(missing),
                    "phase": gap_group["phase"],
                    "evidence_gap": missing,
                    "estimated_duration_months": self._estimate_duration(gap_group["phase"]),
                    "estimated_cost": self._estimate_cost(gap_group["phase"]),
                    "priority": "HIGH" if gap_group["severity"] == "CRITICAL" else "MODERATE",
                })

        # Agency-specific requirements
        if target_agency == RegulatoryAgency.FDA:
            studies.append({
                "study_type": "QTc Prolongation Study (ICH E14)",
                "phase": "PHASE_I",
                "evidence_gap": "cardiac_safety",
                "estimated_duration_months": 3,
                "estimated_cost": "$1.5M - $3M",
                "priority": "MODERATE",
            })

        return {
            "drug_name": drug_name,
            "target_agency": target_agency.value,
            "studies": studies,
            "total_studies": len(studies),
            "total_estimated_duration_months": sum(s["estimated_duration_months"] for s in studies),
            "governance_note": "Study recommendations are strategic planning — not regulatory requirements",
        }

    def _study_for_gap(self, gap: str) -> str:
        mapping = {
            "in_vitro_pharmacology": "In Vitro Receptor Binding & Functional Assay",
            "animal_efficacy": "Animal Disease Model Efficacy Study",
            "pk_pd_modeling": "PK/PD Modeling & Simulation",
            "safety_pharmacology": "Safety Pharmacology Panel (ICH S7A)",
            "dose_range": "Dose-Ranging Study",
            "healthy_volunteer_tox": "Healthy Volunteer Toxicology",
            "dose_finding": "Phase IIa Dose-Finding Study",
            "preliminary_efficacy": "Phase IIb Preliminary Efficacy",
            "biomarker_validation": "Biomarker Validation Study",
            "confirmatory_efficacy": "Phase III Confirmatory Pivotal Trial",
            "long_term_safety": "Long-Term Safety Extension Study",
            "comparative_effectiveness": "Head-to-Head Comparative Effectiveness",
            "integrated_summary_safety": "Integrated Summary of Safety (ISS)",
            "integrated_summary_efficacy": "Integrated Summary of Efficacy (ISE)",
            "cmc_data": "Chemistry Manufacturing Controls (CMC) Package",
        }
        return mapping.get(gap, f"Study for {gap}")

    def _estimate_duration(self, phase: str) -> int:
        return {"PRECLINICAL": 12, "PHASE_I": 6, "PHASE_II": 12, "PHASE_III": 24, "SUBMISSION": 6}.get(phase, 12)

    def _estimate_cost(self, phase: str) -> str:
        return {
            "PRECLINICAL": "$2M - $5M", "PHASE_I": "$3M - $8M",
            "PHASE_II": "$8M - $20M", "PHASE_III": "$20M - $100M",
            "SUBMISSION": "$2M - $5M",
        }.get(phase, "$1M - $5M")


# ═══════════════════════════════════════════
# Exclusivity Strategy Engine
# ═══════════════════════════════════════════

class ExclusivityStrategyEngine:
    """Analyze market exclusivity opportunities per regulatory framework."""

    def analyze(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        is_repurposing = "repurposing" in str(sci.candidate_pool).lower()
        disease_name = sci.normalized_entities.get("disease_name", "UNKNOWN").lower()

        opportunities = []

        # New Chemical Entity exclusivity
        if not is_repurposing:
            opportunities.append({
                "type": ExclusivityType.NEW_CHEMICAL_ENTITY.value,
                "duration": "5 years (FDA)",
                "rationale": "New molecular entity — NCE exclusivity applies",
                "feasibility": "HIGH",
            })

        # Clinical investigation exclusivity (repurposing)
        if is_repurposing:
            opportunities.append({
                "type": ExclusivityType.NEW_CLINICAL_INVESTIGATION.value,
                "duration": "3 years (FDA)",
                "rationale": "New clinical investigation for existing drug — NCI exclusivity",
                "feasibility": "HIGH",
            })

        # Orphan drug
        rare_diseases = ["multiple myeloma", "melanoma", "pancreatic cancer", "glioma"]
        if disease_name in rare_diseases:
            opportunities.append({
                "type": ExclusivityType.ORPHAN_DRUG.value,
                "duration": "7 years (FDA) / 10 years (EMA)",
                "rationale": f"Rare disease indication ({disease_name}) — Orphan Drug exclusivity",
                "feasibility": "HIGH",
            })

        # Data exclusivity (EU)
        opportunities.append({
            "type": ExclusivityType.DATA_EXCLUSIVITY_EU.value,
            "duration": "8+2 years (EMA)",
            "rationale": "EU data exclusivity protects clinical trial data",
            "feasibility": "HIGH",
        })

        if not opportunities:
            opportunities.append({
                "type": ExclusivityType.NO_EXCLUSIVITY.value,
                "duration": "N/A",
                "rationale": "No exclusivity opportunities identified",
                "feasibility": "N/A",
            })

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "opportunities": opportunities,
            "total_opportunities": len(opportunities),
            "maximum_exclusivity_years": max(
                int(o["duration"].split()[0]) for o in opportunities
                if o["duration"].split()[0].isdigit()
            ) if opportunities else 0,
            "governance_note": "Exclusivity analysis is strategic — actual duration depends on regulatory review",
        }


# ═══════════════════════════════════════════
# Geography Strategy Engine
# ═══════════════════════════════════════════

class GeographyStrategyEngine:
    """Prioritize geographic filing strategy based on market, regulatory, and operational factors."""

    AGENCY_PROFILES = {
        RegulatoryAgency.FDA: {
            "market_size": 0.45, "review_timeline_months": 10,
            "filing_complexity": "MODERATE", "acceptability": "HIGH",
            "cost_estimate": "$2.9M (NDA filing fee)",
        },
        RegulatoryAgency.EMA: {
            "market_size": 0.30, "review_timeline_months": 13,
            "filing_complexity": "HIGH", "acceptability": "HIGH",
            "cost_estimate": "~€300K",
        },
        RegulatoryAgency.MHRA: {
            "market_size": 0.05, "review_timeline_months": 9,
            "filing_complexity": "MODERATE", "acceptability": "MODERATE",
            "cost_estimate": "~£100K",
        },
        RegulatoryAgency.PMDA: {
            "market_size": 0.10, "review_timeline_months": 12,
            "filing_complexity": "HIGH", "acceptability": "MODERATE",
            "cost_estimate": "~¥300M",
        },
        RegulatoryAgency.HEALTH_CANADA: {
            "market_size": 0.04, "review_timeline_months": 10,
            "filing_complexity": "MODERATE", "acceptability": "HIGH",
            "cost_estimate": "~CAD $400K",
        },
        RegulatoryAgency.SAUDI_FDA: {
            "market_size": 0.02, "review_timeline_months": 8,
            "filing_complexity": "LOW", "acceptability": "MODERATE",
            "cost_estimate": "~SAR 100K",
        },
    }

    def prioritize(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        drug_name = sci.normalized_entities.get("drug_name", "UNKNOWN")

        phases = [
            {"phase": "Wave 1 (Primary)", "agencies": [RegulatoryAgency.FDA, RegulatoryAgency.EMA]},
            {"phase": "Wave 2 (Secondary)", "agencies": [RegulatoryAgency.HEALTH_CANADA, RegulatoryAgency.PMDA]},
            {"phase": "Wave 3 (Tertiary)", "agencies": [RegulatoryAgency.MHRA, RegulatoryAgency.SAUDI_FDA]},
        ]

        strategy = []
        for wave in phases:
            wave_agencies = []
            for agency in wave["agencies"]:
                profile = self.AGENCY_PROFILES[agency]
                portfolio = state.portfolio_state
                aligned = portfolio.strategic_fit in ("STRONG", "GOOD")
                wave_agencies.append({
                    "agency": agency.value,
                    "market_share": profile["market_size"],
                    "review_months": profile["review_timeline_months"],
                    "complexity": profile["filing_complexity"],
                    "cost": profile["cost_estimate"],
                    "priority": "PRIMARY" if portfolio.strategic_fit in ("STRONG",) else \
                                "HIGH" if aligned else "STANDARD",
                })
            strategy.append({"phase": wave["phase"], "agencies": wave_agencies})

        return {
            "drug_name": drug_name,
            "strategy": strategy,
            "total_jurisdictions": sum(len(w["agencies"]) for w in strategy),
            "recommended_primary": "FDA → EMA (parallel submission)",
            "governance_note": "Geographic strategy is advisory — final filing decisions require executive review",
        }


# ═══════════════════════════════════════════
# Submission Readiness Engine
# ═══════════════════════════════════════════

class SubmissionReadinessEngine:
    """Assess submission readiness across all regulatory modules (CTD format)."""

    CTD_MODULES = {
        "Module 1": "Administrative & Prescribing Information",
        "Module 2": "Summaries (Quality, Nonclinical, Clinical)",
        "Module 3": "Quality (CMC)",
        "Module 4": "Nonclinical Study Reports",
        "Module 5": "Clinical Study Reports",
    }

    def assess(self, state: WorkflowState, evidence_gaps: dict) -> dict:
        sci = state.scientific_state
        drug_name = sci.normalized_entities.get("drug_name", "UNKNOWN")

        modules = []
        total_ready = 0
        for mod_name, mod_desc in self.CTD_MODULES.items():
            readiness = self._module_readiness(mod_name, sci, evidence_gaps)
            modules.append({
                "module": mod_name,
                "description": mod_desc,
                "readiness": readiness["score"],
                "readiness_tier": readiness["tier"],
                "gaps": readiness["gaps"],
            })
            if readiness["tier"] == "READY":
                total_ready += 1

        ready_ratio = total_ready / len(self.CTD_MODULES)

        return {
            "drug_name": drug_name,
            "modules": modules,
            "modules_ready": total_ready,
            "total_modules": len(self.CTD_MODULES),
            "overall_readiness": ready_ratio,
            "readiness_assessment": "SUBMISSION_READY" if ready_ratio >= 0.8 else \
                                   "NEAR_READY" if ready_ratio >= 0.5 else \
                                   "SIGNIFICANT_GAPS",
            "governance_note": "Submission readiness is an estimate — regulatory review determines acceptability",
        }

    def _module_readiness(self, module: str, sci, evidence_gaps: dict) -> dict:
        if module == "Module 1":
            return {"score": 0.80, "tier": "READY", "gaps": []}
        elif module == "Module 2":
            has_mechanism = bool(sci.mechanism_dossiers)
            return {"score": 0.70 if has_mechanism else 0.30,
                    "tier": "READY" if has_mechanism else "GAPS",
                    "gaps": [] if has_mechanism else ["Missing mechanism dossier"]}
        elif module == "Module 3":
            has_safety = bool(sci.molecular_safety_profiles)
            return {"score": 0.60 if has_safety else 0.20,
                    "tier": "NEAR_READY" if has_safety else "GAPS",
                    "gaps": [] if has_safety else ["CMC data incomplete"]}
        elif module == "Module 4":
            gap_count = sum(1 for g in evidence_gaps.get("gaps", [])
                          if g["phase"] in ("PRECLINICAL", "PHASE_I"))
            score = max(0.1, 0.80 - gap_count * 0.15)
            return {"score": score, "tier": "READY" if score >= 0.7 else "GAPS",
                    "gaps": [g["missing_evidence"] for g in evidence_gaps.get("gaps", [])
                            if g["phase"] in ("PRECLINICAL", "PHASE_I")]}
        elif module == "Module 5":
            gap_count = sum(1 for g in evidence_gaps.get("gaps", [])
                          if g["phase"] in ("PHASE_II", "PHASE_III"))
            score = max(0.1, 0.80 - gap_count * 0.15)
            return {"score": score, "tier": "READY" if score >= 0.7 else "GAPS",
                    "gaps": [g["missing_evidence"] for g in evidence_gaps.get("gaps", [])
                            if g["phase"] in ("PHASE_II", "PHASE_III")]}
        return {"score": 0.5, "tier": "NEAR_READY", "gaps": []}


# ═══════════════════════════════════════════
# Development Timeline Engine
# ═══════════════════════════════════════════

class DevelopmentTimelineEngine:
    """Generate estimated development timeline through regulatory milestones."""

    def generate(self, state: WorkflowState, studies: dict,
                 pathways: dict, target_agency: RegulatoryAgency) -> dict:
        sci = state.scientific_state
        drug_name = sci.normalized_entities.get("drug_name", "UNKNOWN")

        # Base timeline per phase
        base_months = {"PRECLINICAL": 18, "PHASE_I": 12, "PHASE_II": 18, "PHASE_III": 30, "SUBMISSION": 12}
        reduction = pathways.get("total_timeline_reduction_months", 0)

        phases = []
        cumulative = 0
        for phase in DevelopmentPhase:
            base = base_months.get(phase.value, 12)
            # Apply reduction proportionally
            adjusted = max(3, base - int(reduction * base / 60))
            cumulative += adjusted

            study_count = sum(
                1 for s in studies.get("studies", [])
                if s["phase"] == phase.value
            )
            phases.append({
                "phase": phase.value,
                "base_duration_months": base,
                "adjusted_duration_months": adjusted,
                "studies_required": study_count,
                "cumulative_months": cumulative,
            })

        return {
            "drug_name": drug_name,
            "target_agency": target_agency.value,
            "phases": phases,
            "total_development_months": cumulative,
            "total_development_years": round(cumulative / 12, 1),
            "expedited": reduction > 0,
            "expedited_reduction_months": reduction,
            "governance_note": "Timelines are estimates — actual duration depends on enrollment, data maturity, and regulatory interaction",
        }


# ═══════════════════════════════════════════
# Regulatory Aggregation Engine
# ═══════════════════════════════════════════

class RegulatoryAggregationEngine:
    """Aggregate all regulatory analyses into a unified regulatory strategy document."""

    def aggregate(self, state: WorkflowState, pathways: dict, gaps: dict,
                  studies: dict, exclusivity: dict, geography: dict,
                  readiness: dict, timeline: dict) -> dict:
        sci = state.scientific_state

        strategy = {
            "strategy_id": f"REG-{hash(sci.normalized_entities.get('drug_name', '')) % 100000:05d}",
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": sci.normalized_entities.get("disease_name", "UNKNOWN"),
            "target_agency": pathways["target_agency"],
            "primary_pathway": pathways["primary_pathway"],
            "expedited_pathways": [
                p["pathway"] for p in pathways["pathways"]
                if p["pathway"] != pathways["primary_pathway"]
            ],
            "evidence_gaps": {
                "total_gaps": gaps["total_gaps"],
                "severity": gaps["gap_severity"],
            },
            "studies_required": studies["total_studies"],
            "estimated_study_duration_months": studies["total_estimated_duration_months"],
            "exclusivity": {
                "opportunities": exclusivity["total_opportunities"],
                "max_years": exclusivity["maximum_exclusivity_years"],
            },
            "geographic_strategy": geography["recommended_primary"],
            "submission_readiness": readiness["readiness_assessment"],
            "development_timeline_years": timeline["total_development_years"],
            "governance_rule": "Regulatory strategy is a planning document. "
                              "It does not predict or guarantee regulatory outcomes. "
                              "All decisions require human scientific and regulatory review.",
        }

        return strategy


# ═══════════════════════════════════════════
# Pipeline Result
# ═══════════════════════════════════════════

@dataclass
class RegulatoryResult:
    pathways: dict
    evidence_gaps: dict
    studies: dict
    exclusivity: dict
    geography: dict
    readiness: dict
    timeline: dict
    strategy: dict
    pipeline_hash: str = ""


# ═══════════════════════════════════════════
# Pipeline
# ═══════════════════════════════════════════

class RegulatoryPipeline:
    def __init__(self):
        self.pathway_engine = RegulatoryPathwayEngine()
        self.gap_analyzer = EvidenceGapAnalyzer()
        self.study_engine = StudyRecommendationEngine()
        self.exclusivity_engine = ExclusivityStrategyEngine()
        self.geography_engine = GeographyStrategyEngine()
        self.readiness_engine = SubmissionReadinessEngine()
        self.timeline_engine = DevelopmentTimelineEngine()
        self.aggregator = RegulatoryAggregationEngine()

    def process(self, state: WorkflowState,
                target_agency: RegulatoryAgency = RegulatoryAgency.FDA) -> RegulatoryResult:
        pathways = self.pathway_engine.analyze(state, target_agency)
        gaps = self.gap_analyzer.analyze(state)
        studies = self.study_engine.recommend(state, gaps, target_agency)
        exclusivity = self.exclusivity_engine.analyze(state)
        geography = self.geography_engine.prioritize(state)
        readiness = self.readiness_engine.assess(state, gaps)
        timeline = self.timeline_engine.generate(state, studies, pathways, target_agency)
        strategy = self.aggregator.aggregate(
            state, pathways, gaps, studies, exclusivity, geography, readiness, timeline,
        )

        pipeline_data = {
            "drug_name": state.scientific_state.normalized_entities.get("drug_name", "UNKNOWN"),
            "agency": target_agency.value,
            "pathway": pathways["primary_pathway"],
            "total_gaps": gaps["total_gaps"],
            "readiness": readiness["readiness_assessment"],
        }
        pipeline_hash = hashlib.sha256(
            json.dumps(pipeline_data, sort_keys=True, default=str).encode()
        ).hexdigest()

        return RegulatoryResult(
            pathways=pathways,
            evidence_gaps=gaps,
            studies=studies,
            exclusivity=exclusivity,
            geography=geography,
            readiness=readiness,
            timeline=timeline,
            strategy=strategy,
            pipeline_hash=pipeline_hash,
        )

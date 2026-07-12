"""Portfolio Intelligence and Decision Support Domain — VS-0007.

Implements: opportunity scoring, scientific value assessment, risk profiling,
development complexity estimation, regulatory assessment, commercial opportunity,
strategic fit, investment prioritization, portfolio aggregation.

This is a decision-support domain that consumes ALL prior scientific evidence
and produces portfolio recommendations.

Governance rules:
- Portfolio recommendations are decision-support, not automatic decisions.
- Business attractiveness does not override scientific reality.
- Scientific attractiveness does not override safety.
- Portfolio Intelligence may not alter evidence or mechanism confidence.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass
from typing import Any

from synthera.state.schema import WorkflowState


DECISION_TIERS = ["STRONG_PURSUE", "PURSUE", "WATCH", "PARTNER", "LICENSE_OUT", "TERMINATE"]


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


# ── Opportunity Scoring Node ──

class OpportunityScoringNode:
    """Score the overall opportunity based on evidence strength, unmet need, and novelty."""

    def score(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        disease_name = sci.normalized_entities.get("disease_name", "UNKNOWN")

        # Evidence diversity
        evidence_domains = 0
        if sci.candidate_pool:
            evidence_domains += 1
        if sci.graph_predictions:
            evidence_domains += 1
        if sci.literature_evidence:
            evidence_domains += 1
        if sci.rwe_evidence:
            evidence_domains += 1
        if sci.serendipity_signals:
            evidence_domains += 1
        if sci.traditional_evidence:
            evidence_domains += 1

        evidence_score = _clamp(evidence_domains / 4.0)

        # Mechanism strength
        mech_confidence = 0.5
        if sci.mechanism_dossiers:
            dossier = sci.mechanism_dossiers[0]
            mech_confidence = dossier.get("confidence", {}).get("adjusted_score", 0.5)

        # Unmet need assessment
        unmet_need_scores = {
            "type 2 diabetes": 0.85,
            "obesity": 0.90,
            "erectile dysfunction": 0.60,
            "melanoma": 0.75,
            "multiple myeloma": 0.80,
            "hypertension": 0.50,
        }
        unmet_score = unmet_need_scores.get(disease_name, 0.60)

        composite = evidence_score * 0.30 + mech_confidence * 0.35 + unmet_score * 0.35

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": disease_name,
            "components": {
                "evidence_diversity": {"score": round(evidence_score, 3), "domains": evidence_domains},
                "mechanistic_strength": {"score": round(mech_confidence, 3)},
                "unmet_need": {"score": round(unmet_score, 3)},
            },
            "composite_score": round(composite, 3),
            "opportunity_tier": "HIGH" if composite >= 0.70 else "MODERATE" if composite >= 0.50 else "LOW",
        }


# ── Scientific Value Node ──

class ScientificValueNode:
    """Assess scientific value independent of commercial considerations."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state

        # Novelty from mechanism uniqueness
        novelty = 0.5
        if sci.mechanism_dossiers:
            dossier = sci.mechanism_dossiers[0]
            pathways = dossier.get("pathways", [])
            novelty = min(1.0, len(pathways) / 5.0)

        # Target novelty
        target_count = 0
        if sci.mechanism_dossiers:
            target_count = len(sci.mechanism_dossiers[0].get("targets", []))

        # Evidence robustness — contradiction penalty
        contradiction_count = len(sci.contradictions)
        robustness = max(0.1, 1.0 - contradiction_count * 0.05)

        # Biological insight — from literature depth
        lit_count = len(sci.literature_evidence)
        biology_score = _clamp(lit_count / 5.0)

        composite = novelty * 0.25 + _clamp(target_count / 3.0) * 0.20 + robustness * 0.30 + biology_score * 0.25

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "components": {
                "mechanism_novelty": {"score": round(novelty, 3)},
                "target_count": target_count,
                "evidence_robustness": {"score": round(robustness, 3), "contradictions": contradiction_count},
                "literature_depth": {"score": round(biology_score, 3), "publications": lit_count},
            },
            "composite_score": round(composite, 3),
        }


# ── Risk Profiling Node ──

class RiskProfilingNode:
    """Profile development risk across safety, technical, and regulatory dimensions."""

    def profile(self, state: WorkflowState) -> dict:
        sci = state.scientific_state

        # Safety risk from molecular profiles
        safety_risk = 0.2  # default moderate-low
        safety_flags = []
        for profile in sci.molecular_safety_profiles:
            safety_score = profile.get("safety_score", 0.5)
            safety_risk = 1.0 - safety_score
            flags = profile.get("toxicity_flags", [])
            safety_flags.extend(flags)

        # Technical risk from mechanism confidence
        technical_risk = 0.3
        if sci.mechanism_dossiers:
            conf = sci.mechanism_dossiers[0].get("confidence", {})
            adj = conf.get("adjusted_score", 0.5)
            technical_risk = 1.0 - adj

        # Evidence risk from domain coverage gaps
        evidence_risk = 0.0
        required_domains = ["candidate_pool", "graph_predictions", "literature_evidence"]
        missing = sum(1 for d in required_domains if not getattr(sci, d, None))
        evidence_risk = missing / len(required_domains)

        # Negative evidence risk
        neg_evidence_count = len(sci.negative_evidence)
        neg_risk = _clamp(neg_evidence_count * 0.10)

        composite = safety_risk * 0.35 + technical_risk * 0.25 + evidence_risk * 0.20 + neg_risk * 0.20

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "components": {
                "safety_risk": {"score": round(safety_risk, 3), "flags": safety_flags},
                "technical_risk": {"score": round(technical_risk, 3)},
                "evidence_gap_risk": {"score": round(evidence_risk, 3)},
                "negative_evidence_risk": {"score": round(neg_risk, 3), "count": neg_evidence_count},
            },
            "composite_risk": round(composite, 3),
            "risk_tier": "HIGH" if composite >= 0.50 else "MODERATE" if composite >= 0.30 else "LOW",
        }


# ── Development Complexity Node ──

class DevelopmentComplexityNode:
    """Estimate development complexity — trial design, endpoints, population."""

    def estimate(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        disease_name = sci.normalized_entities.get("disease_name", "UNKNOWN")

        # Disease-specific complexity
        disease_complexity = {
            "type 2 diabetes": 0.40,   # large trials, long duration
            "obesity": 0.45,
            "erectile dysfunction": 0.25,  # well-defined endpoints
            "melanoma": 0.60,          # immune-related endpoints
            "multiple myeloma": 0.55,
            "hypertension": 0.30,
        }
        base_complexity = disease_complexity.get(disease_name, 0.40)

        # Endpoint complexity — more complex if mechanism is multi-target
        target_penalty = 0.0
        if sci.mechanism_dossiers:
            targets = sci.mechanism_dossiers[0].get("targets", [])
            target_penalty = min(0.20, len(targets) * 0.03)

        # Population complexity — from literature + RWE stratification
        pop_complexity = 0.15 if sci.rwe_evidence else 0.05

        # Biomarker requirement
        biomarker_penalty = 0.0
        if sci.mechanism_dossiers:
            biomarkers = sci.mechanism_dossiers[0].get("biomarkers", [])
            if not biomarkers:
                biomarker_penalty = 0.10  # no biomarkers → harder to enrich

        composite = _clamp(base_complexity + target_penalty + pop_complexity + biomarker_penalty)

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": disease_name,
            "components": {
                "disease_baseline": {"score": round(base_complexity, 3)},
                "target_multiplicity": {"penalty": round(target_penalty, 3)},
                "population_stratification": {"penalty": round(pop_complexity, 3)},
                "biomarker_gap": {"penalty": round(biomarker_penalty, 3)},
            },
            "composite_complexity": round(composite, 3),
            "complexity_tier": "HIGH" if composite >= 0.55 else "MODERATE" if composite >= 0.35 else "LOW",
        }


# ── Regulatory Assessment Node ──

class RegulatoryAssessmentNode:
    """Assess regulatory complexity and approval pathway."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        drug_name = sci.normalized_entities.get("drug_name", "UNKNOWN")
        disease_name = sci.normalized_entities.get("disease_name", "UNKNOWN")

        # Check if repurposing (existing drug) vs novel
        is_repurposing = "repurposing" in json.dumps(sci.candidate_pool).lower()

        # Safety signals affect regulatory risk
        safety_concerns = 0
        for profile in sci.molecular_safety_profiles:
            if profile.get("toxicity_flags"):
                safety_concerns += len(profile["toxicity_flags"])

        # Regulatory pathway
        pathway = "505(b)(2)" if is_repurposing else "505(b)(1)"
        regulatory_risk = 0.20 if is_repurposing else 0.45  # repurposing = lower regulatory risk

        # Special designations
        designations = []
        unmet_need_diseases = ["multiple myeloma", "melanoma"]
        if disease_name in unmet_need_diseases:
            designations.append("Orphan Drug potential")
            regulatory_risk *= 0.85  # 15% discount for orphan

        # Safety risk impact on regulatory
        safety_impact = _clamp(safety_concerns * 0.10)
        adjusted = _clamp(regulatory_risk + safety_impact)

        return {
            "drug_name": drug_name,
            "disease_name": disease_name,
            "repurposing": is_repurposing,
            "pathway": pathway,
            "designations": designations,
            "safety_regulatory_impact": round(safety_impact, 3),
            "regulatory_risk": round(adjusted, 3),
            "assessment": "FAVORABLE" if adjusted < 0.30 else "MODERATE" if adjusted < 0.50 else "CHALLENGING",
        }


# ── Commercial Opportunity Node ──

class CommercialOpportunityNode:
    """Assess commercial attractiveness — market size, competitive landscape, IP."""

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        disease_name = sci.normalized_entities.get("disease_name", "UNKNOWN")

        # Market size estimates (relative, 0-1 scale)
        market_sizes = {
            "type 2 diabetes": 0.95,
            "obesity": 0.98,
            "erectile dysfunction": 0.60,
            "melanoma": 0.55,
            "multiple myeloma": 0.40,
            "hypertension": 0.85,
        }
        market_score = market_sizes.get(disease_name, 0.50)

        # Competitive intensity (higher = more competition = less attractive)
        competition = {
            "type 2 diabetes": 0.80,
            "obesity": 0.65,
            "erectile dysfunction": 0.70,
            "melanoma": 0.60,
            "multiple myeloma": 0.50,
            "hypertension": 0.90,
        }
        comp_intensity = competition.get(disease_name, 0.60)

        # IP strength — repurposing = weaker IP
        is_repurposing = "repurposing" in json.dumps(sci.candidate_pool).lower()
        ip_strength = 0.35 if is_repurposing else 0.75

        composite = market_score * 0.35 + (1.0 - comp_intensity) * 0.30 + ip_strength * 0.35

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": disease_name,
            "components": {
                "market_attractiveness": {"score": round(market_score, 3)},
                "competitive_intensity": {"score": round(comp_intensity, 3)},
                "ip_strength": {"score": round(ip_strength, 3)},
            },
            "composite_score": round(composite, 3),
            "commercial_tier": "ATTRACTIVE" if composite >= 0.55 else "MODERATE" if composite >= 0.35 else "CHALLENGING",
        }


# ── Strategic Fit Node ──

class StrategicFitNode:
    """Assess strategic alignment with program goals."""

    STRATEGIC_AREAS = [
        "metabolic_disease",
        "oncology",
        "cardiovascular",
        "neuroscience",
        "autoimmune",
    ]

    DISEASE_TO_AREA = {
        "type 2 diabetes": "metabolic_disease",
        "obesity": "metabolic_disease",
        "erectile dysfunction": "cardiovascular",
        "melanoma": "oncology",
        "multiple myeloma": "oncology",
        "hypertension": "cardiovascular",
    }

    def assess(self, state: WorkflowState) -> dict:
        sci = state.scientific_state
        disease_name = sci.normalized_entities.get("disease_name", "UNKNOWN")

        area = self.DISEASE_TO_AREA.get(disease_name, "UNKNOWN")

        # Core areas for Synthera — metabolic and oncology prioritized
        core_alignment = {
            "metabolic_disease": 0.90,
            "oncology": 0.75,
            "cardiovascular": 0.50,
            "neuroscience": 0.40,
            "autoimmune": 0.45,
        }

        alignment_score = core_alignment.get(area, 0.40)

        # Mechanism novelty bonus
        novelty_bonus = 0.0
        if sci.mechanism_dossiers:
            pathways = sci.mechanism_dossiers[0].get("pathways", [])
            if len(pathways) >= 3:
                novelty_bonus = 0.05

        # Cross-domain evidence bonus
        domain_count = sum(1 for d in [
            sci.literature_evidence, sci.traditional_evidence,
            sci.rwe_evidence, sci.serendipity_signals,
        ] if d)
        domain_bonus = min(0.10, domain_count * 0.025)

        composite = _clamp(alignment_score + novelty_bonus + domain_bonus)

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": disease_name,
            "strategic_area": area,
            "components": {
                "core_alignment": {"score": round(alignment_score, 3)},
                "mechanism_novelty_bonus": round(novelty_bonus, 3),
                "evidence_domain_bonus": round(domain_bonus, 3),
            },
            "composite_score": round(composite, 3),
            "fit_tier": "STRONG" if composite >= 0.70 else "GOOD" if composite >= 0.50 else "MARGINAL",
        }


# ── Investment Prioritization Node ──

class InvestmentPrioritizationNode:
    """Prioritize investment based on composite of all portfolio dimensions."""

    def prioritize(self, state: WorkflowState, opportunity: dict, scientific_value: dict,
                   risk_profile: dict, complexity: dict, regulatory: dict,
                   commercial: dict, strategic_fit: dict) -> dict:
        sci = state.scientific_state

        # Weighted composite
        composite = (
            opportunity["composite_score"] * 0.20 +
            scientific_value["composite_score"] * 0.20 +
            (1.0 - risk_profile["composite_risk"]) * 0.20 +
            (1.0 - complexity["composite_complexity"]) * 0.10 +
            (1.0 - regulatory["regulatory_risk"]) * 0.10 +
            commercial["composite_score"] * 0.10 +
            strategic_fit["composite_score"] * 0.10
        )

        # Decision tier
        if composite >= 0.75:
            tier = "STRONG_PURSUE"
        elif composite >= 0.60:
            tier = "PURSUE"
        elif composite >= 0.45:
            tier = "WATCH"
        elif composite >= 0.30:
            tier = "PARTNER"
        else:
            tier = "TERMINATE"

        # Safety override
        if risk_profile["risk_tier"] == "HIGH":
            tier = "TERMINATE" if composite < 0.50 else "PARTNER"

        return {
            "drug_name": sci.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": sci.normalized_entities.get("disease_name", "UNKNOWN"),
            "components": {
                "opportunity": round(opportunity["composite_score"], 3),
                "scientific_value": round(scientific_value["composite_score"], 3),
                "risk_adjusted": round(1.0 - risk_profile["composite_risk"], 3),
                "feasibility": round(1.0 - complexity["composite_complexity"], 3),
                "regulatory_feasibility": round(1.0 - regulatory["regulatory_risk"], 3),
                "commercial": round(commercial["composite_score"], 3),
                "strategic_fit": round(strategic_fit["composite_score"], 3),
            },
            "composite_priority": round(composite, 3),
            "investment_tier": tier,
            "governance_note": "Investment prioritization is decision-support — not an automatic investment decision. "
                              "Human review is mandatory before commitment.",
        }


# ── Portfolio Aggregation Node ──

class PortfolioAggregationNode:
    """Aggregate all portfolio assessments into a unified portfolio decision."""

    def aggregate(self, state: WorkflowState, opportunity: dict, scientific_value: dict,
                  risk_profile: dict, complexity: dict, regulatory: dict,
                  commercial: dict, strategic_fit: dict, prioritization: dict) -> dict:
        sci = state.scientific_state

        # Populate portfolio_state
        ps = state.portfolio_state
        ps.priority = prioritization["investment_tier"]
        ps.scientific_value = scientific_value["composite_score"]
        ps.feasibility = 1.0 - complexity["composite_complexity"]
        ps.safety_risk = risk_profile["composite_risk"]
        ps.commercial_relevance = commercial["composite_score"]
        ps.resource_estimate = complexity["complexity_tier"]
        ps.strategic_fit = strategic_fit["fit_tier"]
        ps.portfolio_decision = prioritization["investment_tier"]

        return {
            "portfolio_decision": prioritization["investment_tier"],
            "composite_priority": prioritization["composite_priority"],
            "opportunity_tier": opportunity["opportunity_tier"],
            "scientific_value": scientific_value["composite_score"],
            "risk_tier": risk_profile["risk_tier"],
            "safety_risk": risk_profile["composite_risk"],
            "complexity_tier": complexity["complexity_tier"],
            "regulatory_assessment": regulatory["assessment"],
            "commercial_tier": commercial["commercial_tier"],
            "strategic_fit_tier": strategic_fit["fit_tier"],
            "governance_rule": "Portfolio recommendation is decision-support. "
                              "Human review required. Business does not override science. Science does not override safety.",
        }


# ── Pipeline Result ──

@dataclass
class PortfolioResult:
    opportunity: dict
    scientific_value: dict
    risk_profile: dict
    development_complexity: dict
    regulatory: dict
    commercial: dict
    strategic_fit: dict
    prioritization: dict
    portfolio_decision: dict
    pipeline_hash: str = ""


# ── Pipeline ──

class PortfolioPipeline:
    def __init__(self):
        self.opportunity = OpportunityScoringNode()
        self.scientific_value = ScientificValueNode()
        self.risk_profiler = RiskProfilingNode()
        self.complexity = DevelopmentComplexityNode()
        self.regulatory = RegulatoryAssessmentNode()
        self.commercial = CommercialOpportunityNode()
        self.strategic_fit = StrategicFitNode()
        self.prioritization = InvestmentPrioritizationNode()
        self.aggregator = PortfolioAggregationNode()

    def process(self, state: WorkflowState) -> PortfolioResult:
        """Process portfolio assessment from all prior scientific evidence."""
        opp = self.opportunity.score(state)
        sci_val = self.scientific_value.assess(state)
        risk = self.risk_profiler.profile(state)
        complexity = self.complexity.estimate(state)
        regulatory = self.regulatory.assess(state)
        commercial = self.commercial.assess(state)
        strat_fit = self.strategic_fit.assess(state)
        priority = self.prioritization.prioritize(
            state, opp, sci_val, risk, complexity, regulatory, commercial, strat_fit,
        )
        portfolio = self.aggregator.aggregate(
            state, opp, sci_val, risk, complexity, regulatory, commercial, strat_fit, priority,
        )

        # Preserve assumptions as contradictions for auditability
        state.scientific_state.contradictions.append({
            "contradiction_id": f"CONTR-PORTFOLIO-{hash(priority['investment_tier']) % 10000:04d}",
            "type": "PORTFOLIO_ASSUMPTION",
            "signal_id": state.scientific_state.normalized_entities.get("drug_id", "UNKNOWN"),
            "details": [
                f"Investment tier: {priority['investment_tier']}",
                f"Composite priority: {priority['composite_priority']}",
                f"Risk tier: {risk['risk_tier']}",
                f"Regulatory: {regulatory['assessment']}",
            ],
            "source": "PORTFOLIO_DOMAIN",
        })

        pipeline_data = {
            "drug_name": state.scientific_state.normalized_entities.get("drug_name", "UNKNOWN"),
            "disease_name": state.scientific_state.normalized_entities.get("disease_name", "UNKNOWN"),
            "investment_tier": priority["investment_tier"],
            "composite_priority": priority["composite_priority"],
            "risk_tier": risk["risk_tier"],
        }
        pipeline_hash = hashlib.sha256(
            json.dumps(pipeline_data, sort_keys=True, default=str).encode()
        ).hexdigest()

        return PortfolioResult(
            opportunity=opp,
            scientific_value=sci_val,
            risk_profile=risk,
            development_complexity=complexity,
            regulatory=regulatory,
            commercial=commercial,
            strategic_fit=strat_fit,
            prioritization=priority,
            portfolio_decision=portfolio,
            pipeline_hash=pipeline_hash,
        )

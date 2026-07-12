"""E2E test for VS-0007 — Portfolio Intelligence and Decision Support.

This is a decision-support domain that reads from scientific_state.
Test fixtures build a rich state with evidence from all prior domains.
"""
import json, os, pytest
from synthera.state.schema import WorkflowState, LifecycleStage
from synthera.data_plane.portfolio import (
    PortfolioPipeline,
    OpportunityScoringNode, ScientificValueNode, RiskProfilingNode,
    DevelopmentComplexityNode, RegulatoryAssessmentNode,
    CommercialOpportunityNode, StrategicFitNode,
    InvestmentPrioritizationNode, PortfolioAggregationNode,
    DECISION_TIERS,
)
from synthera.workflow import build_workflow, create_checkpointer, audit_service


def _build_rich_state(disease_name: str = "type 2 diabetes") -> WorkflowState:
    """Build a WorkflowState with evidence from all prior domains."""
    state = WorkflowState()
    sci = state.scientific_state

    sci.normalized_entities = {
        "drug_name": "metformin",
        "drug_id": "DB00331",
        "disease_name": disease_name,
        "disease_id": "DOID:9352",
    }

    sci.candidate_pool = [{
        "candidate_id": "CAND-0001",
        "drug_id": "DB00331",
        "disease_id": "DOID:9352",
        "hypothesis_type": "drug_repurposing",
        "proposed_mechanism": "AMPK activation",
        "confidence": 0.85,
    }]

    sci.graph_predictions = [{
        "drug_id": "DB00331",
        "disease_id": "DOID:9352",
        "prediction_score": 0.82,
        "pathway": "AMPK signaling; mTOR pathway",
        "explanation": "Drug-disease association via shared AMPK-mTOR pathway",
        "confidence": 0.82,
    }]

    sci.molecular_safety_profiles = [{
        "drug_id": "DB00331",
        "admet": {"absorption": "high", "toxicity": "low"},
        "toxicity_flags": [],
        "safety_score": 0.85,
        "risk_assessment": "No significant toxicity alerts",
        "confidence": 0.85,
    }]

    sci.literature_evidence = [
        {"evidence_id": "LIT-001", "abstract": "Metformin activates AMPK in liver", "evidence_strength_score": 0.90},
        {"evidence_id": "LIT-002", "abstract": "Metformin inhibits mitochondrial Complex I", "evidence_strength_score": 0.85},
    ]

    sci.rwe_evidence = [
        {"signal_id": "RWE-001", "signal_type": "OFF_LABEL_PATTERN", "bias_adjusted_score": 0.72},
    ]

    sci.serendipity_signals = [
        {"signal_id": "SER-006", "signal_type": "DRUG_INTERACTION", "bias_adjusted_score": 0.60},
    ]

    sci.traditional_evidence = [
        {"entry_id": "TRAD-001", "knowledge_system": "Historical European", "botanical_name": "Galega officinalis"},
    ]

    sci.mechanism_dossiers = [{
        "mechanism_id": "MECH-0001",
        "drug_name": "metformin",
        "disease_name": disease_name,
        "targets": ["AMPK", "Complex I", "GPD2"],
        "pathways": ["AMPK signaling", "mTOR pathway", "Insulin signaling", "Autophagy", "Mitochondrial biogenesis"],
        "biomarkers": ["HbA1c", "Fasting glucose", "HOMA-IR"],
        "confidence": {"adjusted_score": 0.68, "confidence_tier": "MODERATE-HIGH"},
        "competing_mechanisms": [{"mechanism": "AMPK-independent Complex I inhibition"}],
    }]

    sci.contradictions = [
        {"contradiction_id": "CONTR-001", "type": "MECHANISM_DEBATE", "source": "Literature"},
    ]

    return state


@pytest.fixture
def rich_state():
    return _build_rich_state()


@pytest.fixture
def pipeline():
    return PortfolioPipeline()


# ── Individual Node Tests ──

def test_opportunity_scoring(rich_state, pipeline):
    result = pipeline.opportunity.score(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["composite_score"] > 0
    assert result["opportunity_tier"] in ("HIGH", "MODERATE", "LOW")
    assert "components" in result


def test_scientific_value(rich_state, pipeline):
    result = pipeline.scientific_value.assess(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["composite_score"] > 0
    assert "mechanism_novelty" in result["components"]


def test_risk_profiling(rich_state, pipeline):
    result = pipeline.risk_profiler.profile(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["composite_risk"] > 0
    assert result["risk_tier"] in ("HIGH", "MODERATE", "LOW")
    assert "safety_risk" in result["components"]


def test_development_complexity(rich_state, pipeline):
    result = pipeline.complexity.estimate(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["composite_complexity"] > 0
    assert result["complexity_tier"] in ("HIGH", "MODERATE", "LOW")


def test_regulatory_assessment(rich_state, pipeline):
    result = pipeline.regulatory.assess(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["repurposing"] is True
    assert result["pathway"] == "505(b)(2)"
    assert result["assessment"] in ("FAVORABLE", "MODERATE", "CHALLENGING")


def test_commercial_opportunity(rich_state, pipeline):
    result = pipeline.commercial.assess(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["composite_score"] > 0
    assert result["commercial_tier"] in ("ATTRACTIVE", "MODERATE", "CHALLENGING")


def test_strategic_fit(rich_state, pipeline):
    result = pipeline.strategic_fit.assess(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["strategic_area"] == "metabolic_disease"
    assert result["composite_score"] > 0
    assert result["fit_tier"] in ("STRONG", "GOOD", "MARGINAL")


def test_investment_prioritization(rich_state, pipeline):
    opp = pipeline.opportunity.score(rich_state)
    sci_val = pipeline.scientific_value.assess(rich_state)
    risk = pipeline.risk_profiler.profile(rich_state)
    complexity = pipeline.complexity.estimate(rich_state)
    regulatory = pipeline.regulatory.assess(rich_state)
    commercial = pipeline.commercial.assess(rich_state)
    strat_fit = pipeline.strategic_fit.assess(rich_state)

    result = pipeline.prioritization.prioritize(
        rich_state, opp, sci_val, risk, complexity, regulatory, commercial, strat_fit,
    )
    assert result["drug_name"] == "metformin"
    assert result["investment_tier"] in DECISION_TIERS
    assert result["composite_priority"] > 0
    assert "governance_note" in result


def test_portfolio_aggregation(rich_state, pipeline):
    opp = pipeline.opportunity.score(rich_state)
    sci_val = pipeline.scientific_value.assess(rich_state)
    risk = pipeline.risk_profiler.profile(rich_state)
    complexity = pipeline.complexity.estimate(rich_state)
    regulatory = pipeline.regulatory.assess(rich_state)
    commercial = pipeline.commercial.assess(rich_state)
    strat_fit = pipeline.strategic_fit.assess(rich_state)
    priority = pipeline.prioritization.prioritize(
        rich_state, opp, sci_val, risk, complexity, regulatory, commercial, strat_fit,
    )

    result = pipeline.aggregator.aggregate(
        rich_state, opp, sci_val, risk, complexity, regulatory, commercial, strat_fit, priority,
    )
    assert result["portfolio_decision"] in DECISION_TIERS
    assert result["composite_priority"] > 0
    assert "governance_rule" in result

    # Verify portfolio_state was populated
    ps = rich_state.portfolio_state
    assert ps.priority in DECISION_TIERS
    assert ps.scientific_value > 0
    assert ps.safety_risk > 0
    assert ps.portfolio_decision in DECISION_TIERS


# ── Pipeline Integration ──

def test_pipeline_integration(rich_state, pipeline):
    result = pipeline.process(rich_state)
    assert result.pipeline_hash
    assert result.opportunity["composite_score"] > 0
    assert result.scientific_value["composite_score"] > 0
    assert result.risk_profile["composite_risk"] > 0
    assert result.prioritization["investment_tier"] in DECISION_TIERS
    assert result.portfolio_decision["portfolio_decision"] in DECISION_TIERS


# ── Governance Tests ──

def test_governance_portfolio_not_automatic(rich_state, pipeline):
    """Portfolio recommendations are decision-support, not automatic decisions."""
    result = pipeline.process(rich_state)
    assert "decision-support" in result.prioritization["governance_note"]
    assert "Human review" in result.prioritization["governance_note"]


def test_governance_business_not_override_science(rich_state, pipeline):
    result = pipeline.process(rich_state)
    assert "Business" not in result.portfolio_decision["governance_rule"] or \
           "does not override" in result.portfolio_decision["governance_rule"]


def test_safety_override(rich_state, pipeline):
    """High safety risk should force TERMINATE or PARTNER decision."""
    # Set nuclear risk factors to push risk_tier to HIGH
    rich_state.scientific_state.molecular_safety_profiles = [{
        "drug_id": "DB00331",
        "safety_score": 0.1,  # very low → high risk
        "toxicity_flags": ["HEPATOTOXICITY", "CARDIOTOXICITY", "NEPHROTOXICITY", "NEUROTOXICITY"],
        "risk_assessment": "Severe multi-organ toxicity",
    }]
    # Also reduce mechanism confidence to increase technical risk
    rich_state.scientific_state.mechanism_dossiers[0]["confidence"]["adjusted_score"] = 0.25
    # Add more negative evidence
    rich_state.scientific_state.negative_evidence = [
        {"evidence_id": "N1"}, {"evidence_id": "N2"}, {"evidence_id": "N3"},
        {"evidence_id": "N4"}, {"evidence_id": "N5"},
    ]
    result = pipeline.process(rich_state)
    # With extreme risk, should not be STRONG_PURSUE or PURSUE
    assert result.prioritization["investment_tier"] not in ("STRONG_PURSUE", "PURSUE")


def test_portfolio_evidence_not_altered(rich_state, pipeline):
    """Portfolio must not alter scientific evidence."""
    initial_lit_count = len(rich_state.scientific_state.literature_evidence)
    initial_mech = rich_state.scientific_state.mechanism_dossiers[0]["confidence"]["adjusted_score"]

    result = pipeline.process(rich_state)

    # Scientific evidence unchanged
    assert len(rich_state.scientific_state.literature_evidence) == initial_lit_count
    assert rich_state.scientific_state.mechanism_dossiers[0]["confidence"]["adjusted_score"] == initial_mech


# ── Cross-Disease Test ──

def test_different_disease_produces_different_decision():
    """Different diseases should produce different portfolio recommendations."""
    state_t2d = _build_rich_state("type 2 diabetes")
    state_obesity = _build_rich_state("obesity")

    pipe = PortfolioPipeline()
    result_t2d = pipe.process(state_t2d)
    result_obesity = pipe.process(state_obesity)

    # Different diseases → different commercial scores
    assert result_t2d.commercial["composite_score"] != result_obesity.commercial["composite_score"]


# ── Full Workflow Test ──

def test_full_workflow_with_portfolio():
    graph = build_workflow().compile(checkpointer=create_checkpointer())
    initial = WorkflowState()
    initial.scientific_state.input_context = {
        "drug_name": "metformin", "disease_name": "type 2 diabetes",
        "rationale": "Portfolio decision support test",
        "source": "VS-0007-test", "owner": "researcher",
    }
    config = {"configurable": {"thread_id": "vs-0007-test-001"}}
    result = graph.invoke(initial, config)
    fs = WorkflowState(**result) if isinstance(result, dict) else result

    assert fs.control_state.stage == LifecycleStage.COMPLETE
    # Portfolio state populated
    assert fs.portfolio_state.priority in DECISION_TIERS
    assert fs.portfolio_state.scientific_value > 0
    assert fs.portfolio_state.portfolio_decision in DECISION_TIERS
    # Regression: all prior domains still work
    assert len(fs.scientific_state.mechanism_dossiers) >= 1     # VS-0006
    assert len(fs.scientific_state.serendipity_signals) == 7    # VS-0005
    assert len(fs.scientific_state.rwe_evidence) == 6           # VS-0004
    assert len(fs.scientific_state.traditional_evidence) == 8   # VS-0003
    assert len(fs.scientific_state.literature_evidence) == 8    # VS-0002

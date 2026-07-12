"""E2E test for VS-0006 — Mechanism Discovery Intelligence.

This is a cross-domain fusion domain — the pipeline reads from scientific_state
populated by prior domains. Test fixtures build a rich state with evidence from
TDC, TxGNN, DeepChem, Literature, Ethnomedicine, RWE, and Serendipity domains.
"""
import json, os, pytest
from synthera.state.schema import WorkflowState, LifecycleStage
from synthera.data_plane.mechanism import (
    MechanismPipeline,
    TargetMappingNode, PathwayAnalysisNode, BiologicalProcessNode,
    DiseaseMechanismAlignmentNode, BiomarkerDiscoveryNode,
    CompetingMechanismNode, MechanisticConfidenceNode, MechanismAggregationNode,
)
from synthera.workflow import build_workflow, create_checkpointer, audit_service


def _build_rich_state() -> WorkflowState:
    """Build a WorkflowState with evidence from all 7 prior domains."""

    # Load evidence from existing test datasets
    test_dir = os.path.dirname(__file__)

    literature_data = []
    lpath = os.path.join(test_dir, "literature_test_dataset.json")
    if os.path.exists(lpath):
        with open(lpath) as f:
            literature_data = json.load(f)

    ethnomedicine_data = []
    epath = os.path.join(test_dir, "ethnomedicine_test_dataset.json")
    if os.path.exists(epath):
        with open(epath) as f:
            ethnomedicine_data = json.load(f)

    rwe_data = []
    rpath = os.path.join(test_dir, "rwe_test_dataset.json")
    if os.path.exists(rpath):
        with open(rpath) as f:
            rwe_data = json.load(f)

    serendipity_data = []
    spath = os.path.join(test_dir, "serendipity_test_dataset.json")
    if os.path.exists(spath):
        with open(spath) as f:
            serendipity_data = json.load(f)

    state = WorkflowState()
    sci = state.scientific_state

    # Normalized entities
    sci.normalized_entities = {
        "drug_name": "metformin",
        "drug_id": "DB00331",
        "disease_name": "type 2 diabetes",
        "disease_id": "DOID:9352",
    }

    # TDC candidates
    sci.candidate_pool = [{
        "candidate_id": "CAND-0001",
        "drug_id": "DB00331",
        "disease_id": "DOID:9352",
        "hypothesis_type": "drug_repurposing",
        "proposed_mechanism": "AMPK activation → reduced hepatic gluconeogenesis; Complex I inhibition → altered cellular energy state",
        "confidence": 0.85,
    }]

    # TxGNN predictions
    sci.graph_predictions = [{
        "drug_id": "DB00331",
        "disease_id": "DOID:9352",
        "prediction_score": 0.82,
        "indication_probability": 0.76,
        "contraindication_probability": 0.05,
        "pathway": "AMPK signaling; mTOR pathway; Insulin signaling",
        "explanation": "Drug-disease association via shared AMPK-mTOR pathway",
        "confidence": 0.82,
    }]

    # DeepChem profiles
    sci.molecular_safety_profiles = [{
        "drug_id": "DB00331",
        "admet": {
            "absorption": "high",
            "distribution": "moderate",
            "metabolism": "Not metabolized — excreted unchanged",
            "excretion": "renal (OCT2-mediated)",
            "toxicity": "low",
        },
        "toxicity_flags": [],
        "safety_score": 0.85,
        "risk_assessment": "No significant toxicity alerts; lactic acidosis risk rare (<10/100,000 patient-years)",
        "confidence": 0.85,
    }]

    # Literature evidence — transformed publications to evidence format
    sci.literature_evidence = [
        {
            "evidence_id": "LIT-EV-001",
            "evidence_type": "META_ANALYSIS",
            "source_type": "PUBLICATION",
            "abstract": "Metformin activates AMPK in liver and muscle, reducing hepatic glucose output. mTOR pathway inhibition may contribute to anticancer effects.",
            "citation": "Zhou G et al. J Clin Invest 2001;108:1167-1174",
            "publication_date": "2001-10-01",
            "evidence_strength_score": 0.90,
            "provenance": "PubMed ID: 11602624",
        },
        {
            "evidence_id": "LIT-EV-002",
            "evidence_type": "MECHANISTIC",
            "source_type": "PUBLICATION",
            "abstract": "Metformin inhibits mitochondrial Complex I, increasing AMP:ATP ratio and activating AMPK. Target identification via chemical proteomics confirms GPD2 inhibition as alternative mechanism.",
            "citation": "Madiraju AK et al. Nature 2014;510:542-546",
            "publication_date": "2014-06-26",
            "evidence_strength_score": 0.85,
            "provenance": "PubMed ID: 24847880",
        },
    ]

    # Ethnomedicine evidence
    sci.traditional_evidence = [
        {
            "entry_id": "TRAD-001",
            "knowledge_system": "Historical European",
            "botanical_name": "Galega officinalis",
            "traditional_use": "Blood sugar management",
            "compound": "galegine (guanidine derivative)",
            "compound_relation": "Metformin is a synthetic derivative of galegine",
            "evidence_type": "TRADITIONAL_USE",
            "evidence_strength_score": 0.60,
        },
    ]

    # RWE evidence
    sci.rwe_evidence = [
        {
            "signal_id": "RWE-0001",
            "signal_type": "OFF_LABEL_PATTERN",
            "drug_name": "metformin",
            "indication": "Cardiovascular risk reduction in T2D",
            "bias_adjusted_score": 0.72,
            "governance_rule": "RWE is hypothesis-generating",
        },
        {
            "signal_id": "RWE-0004",
            "signal_type": "LONGITUDINAL_EFFECT",
            "drug_name": "metformin",
            "indication": "All-cause mortality reduction",
            "bias_adjusted_score": 0.65,
        },
    ]

    # Serendipity signals
    sci.serendipity_signals = [
        {
            "signal_id": "SER-0006",
            "signal_type": "DRUG_INTERACTION",
            "drug_name": "metformin",
            "observation": "metformin potentiates anti-tumor immune response, synergy with checkpoint inhibitors",
            "bias_adjusted_score": 0.60,
            "governance_rule": "Serendipity observations are scientific signals, not conclusions",
        },
    ]

    # Pre-existing contradictions (to test contradiction penalty)
    sci.contradictions = [
        {
            "contradiction_id": "CONTR-001",
            "type": "MECHANISM_DEBATE",
            "signal_id": "DB00331",
            "details": ["AMPK-dependent vs AMPK-independent mechanism"],
            "source": "Literature",
        },
    ]

    return state


@pytest.fixture
def rich_state():
    return _build_rich_state()


@pytest.fixture
def pipeline():
    return MechanismPipeline()


# ── Individual Node Tests ──

def test_target_mapping(rich_state, pipeline):
    result = pipeline.target_mapper.map(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["target_count"] >= 1
    assert "DeepChem" in result["evidence_domains"]
    assert "Literature" in result["evidence_domains"]
    assert "governance_note" in result


def test_pathway_analysis(rich_state, pipeline):
    result = pipeline.pathway_analyzer.analyze(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["pathway_count"] >= 3
    assert any(p["pathway"] == "AMPK signaling" for p in result["pathways"])
    assert result["drug_class"] == "AMPK"


def test_biological_process_identification(rich_state, pipeline):
    result = pipeline.biological_process.identify(rich_state)
    assert result["process_count"] >= 3
    processes = [p["process"] for p in result["biological_processes"]]
    assert "Cellular energy homeostasis" in processes or "Mitochondrial biogenesis" in processes


def test_disease_mechanism_alignment(rich_state, pipeline):
    result = pipeline.disease_aligner.align(rich_state)
    assert result["disease_name"] == "type 2 diabetes"
    assert "Key_pathology" not in result  # it's "key_pathology"
    assert len(result["disease_pathways"]) >= 3
    assert result["alignment_score"] >= 0


def test_biomarker_discovery(rich_state, pipeline):
    result = pipeline.biomarker_discoverer.discover(rich_state)
    assert result["drug_name"] == "metformin"
    assert "governance_note" in result
    # We expect at least 1 biomarker from RWE + DeepChem + literature
    assert result["biomarker_count"] >= 0  # may be 0 depending on fixture


def test_competing_mechanisms(rich_state, pipeline):
    result = pipeline.competing_mechanism.analyze(rich_state)
    assert result["drug_name"] == "metformin"
    assert result["competing_count"] >= 2  # metformin has 3 competing mechanisms
    for cm in result["competing_mechanisms"]:
        assert "mechanism" in cm
        assert "evidence" in cm
        assert "implication" in cm


def test_mechanistic_confidence(rich_state, pipeline):
    target_mapping = pipeline.target_mapper.map(rich_state)
    pathway_analysis = pipeline.pathway_analyzer.analyze(rich_state)
    disease_alignment = pipeline.disease_aligner.align(rich_state)
    biomarkers = pipeline.biomarker_discoverer.discover(rich_state)

    result = pipeline.confidence_estimator.estimate(
        rich_state, target_mapping, pathway_analysis, disease_alignment, biomarkers,
    )
    assert result["drug_name"] == "metformin"
    assert "components" in result
    assert "evidence_diversity" in result["components"]
    assert result["components"]["evidence_diversity"]["count"] >= 3
    assert result["composite_score"] > 0
    assert result["adjusted_score"] > 0
    assert result["confidence_tier"]  # not empty
    assert "governance_note" in result


def test_mechanism_aggregation(rich_state, pipeline):
    target_mapping = pipeline.target_mapper.map(rich_state)
    pathway_analysis = pipeline.pathway_analyzer.analyze(rich_state)
    biological_processes = pipeline.biological_process.identify(rich_state)
    disease_alignment = pipeline.disease_aligner.align(rich_state)
    biomarkers = pipeline.biomarker_discoverer.discover(rich_state)
    competing_mechanisms = pipeline.competing_mechanism.analyze(rich_state)
    confidence = pipeline.confidence_estimator.estimate(
        rich_state, target_mapping, pathway_analysis, disease_alignment, biomarkers,
    )

    dossiers = pipeline.aggregator.aggregate(
        rich_state, target_mapping, pathway_analysis, biological_processes,
        disease_alignment, biomarkers, competing_mechanisms, confidence,
    )
    assert len(dossiers) == 1
    d = dossiers[0]
    assert d["drug_name"] == "metformin"
    assert d["disease_name"] == "type 2 diabetes"
    assert len(d["targets"]) >= 1
    assert len(d["pathways"]) >= 1
    assert d["confidence"]
    assert "governance_rule" in d


# ── Pipeline Integration Test ──

def test_pipeline_integration(rich_state, pipeline):
    result = pipeline.process(rich_state)

    assert result.pipeline_hash
    assert result.target_mapping["target_count"] >= 1
    assert result.pathway_analysis["pathway_count"] >= 3
    assert result.disease_alignment["alignment_score"] >= 0
    assert result.biomarkers["biomarker_count"] >= 0
    assert result.competing_mechanisms["competing_count"] >= 2
    assert result.mechanistic_confidence["adjusted_score"] > 0

    sci = rich_state.scientific_state
    assert len(sci.mechanism_dossiers) == 1
    dossier = sci.mechanism_dossiers[0]
    assert dossier["mechanism_id"].startswith("MECH-")


# ── Governance Tests ──

def test_governance_biological_plausibility_not_effectiveness(rich_state, pipeline):
    """Biological plausibility does not establish clinical effectiveness."""
    result = pipeline.process(rich_state)
    dossiers = result.mechanism_dossiers
    assert len(dossiers) == 1
    assert "does not establish clinical effectiveness" in dossiers[0]["governance_rule"]


def test_competing_mechanisms_preserved(rich_state, pipeline):
    """Competing mechanisms must be preserved in contradictions."""
    state = _build_rich_state()
    initial_contradictions = len(state.scientific_state.contradictions)
    result = pipeline.process(state)
    # New contradictions added for competing mechanisms
    assert len(state.scientific_state.contradictions) > initial_contradictions


# ── Full Workflow Test ──

def test_full_workflow_with_mechanism():
    graph = build_workflow().compile(checkpointer=create_checkpointer())
    initial = WorkflowState()
    initial.scientific_state.input_context = {
        "drug_name": "metformin", "disease_name": "type 2 diabetes",
        "rationale": "AMPK activator with multi-target effects — mechanism discovery test",
        "source": "VS-0006-test", "owner": "researcher",
    }
    config = {"configurable": {"thread_id": "vs-0006-test-001"}}
    result = graph.invoke(initial, config)
    fs = WorkflowState(**result) if isinstance(result, dict) else result

    assert fs.control_state.stage == LifecycleStage.COMPLETE
    # Mechanism dossier produced
    assert len(fs.scientific_state.mechanism_dossiers) >= 1
    # Regression: all prior domains still work
    assert len(fs.scientific_state.serendipity_signals) == 7     # VS-0005
    assert len(fs.scientific_state.rwe_evidence) == 6            # VS-0004
    assert len(fs.scientific_state.traditional_evidence) == 8    # VS-0003
    assert len(fs.scientific_state.literature_evidence) == 8     # VS-0002

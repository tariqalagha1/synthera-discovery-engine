"""E2E test for VS-0004 — Real World Evidence Intelligence."""
import json, os, pytest
from synthera.state.schema import WorkflowState, LifecycleStage
from synthera.data_plane.rwe import (
    RWEPipeline, RWEIngestionNode, PopulationStratificationNode,
    OffLabelSignalNode, AdverseEventInversionNode, ConfoundingAnalysisNode,
    BiasEstimationNode, CausalConfidenceNode, RWESignalScoringNode,
)
from synthera.workflow import build_workflow, create_checkpointer, audit_service

TEST_DATA_PATH = os.path.join(os.path.dirname(__file__), "rwe_test_dataset.json")


@pytest.fixture
def records():
    with open(TEST_DATA_PATH) as f:
        return json.load(f)


@pytest.fixture
def pipeline():
    return RWEPipeline()


def test_ingestion_validates_signals(records):
    node = RWEIngestionNode()
    signals = node.ingest(records)
    assert len(signals) == 6
    for s in signals:
        assert s.signal_id
        assert s.signal_type in {"OFF_LABEL_PATTERN", "ADVERSE_EVENT_INVERSION",
                                   "POPULATION_STRATIFICATION", "LONGITUDINAL_EFFECT", "SAFETY_SIGNAL"}
        assert s.source_provenance


def test_population_stratification(records, pipeline):
    signals = pipeline.ingestion.ingest(records)
    results = pipeline.stratification.stratify(signals)
    assert len(results) == 6
    # RWE-0003 has the most subgroups
    rwe3 = next(r for r in results if r["signal_id"] == "RWE-0003")
    assert rwe3["subgroup_count"] >= 4


def test_off_label_detection(records, pipeline):
    signals = pipeline.ingestion.ingest(records)
    patterns = pipeline.off_label.detect(signals)
    assert len(patterns) >= 2
    for p in patterns:
        assert p["governance_flag"] == "HYPOTHESIS_ONLY — association does not imply causation"


def test_adverse_event_inversion(records, pipeline):
    signals = pipeline.ingestion.ingest(records)
    inversions = pipeline.ae_inversion.analyze(signals)
    assert len(inversions) >= 2  # at least RWE-0002 and RWE-0005 are inversions


def test_confounding_analysis(records, pipeline):
    signals = pipeline.ingestion.ingest(records)
    results = pipeline.confounding.analyze(signals)
    assert len(results) == 6
    for r in results:
        assert "control_ratio" in r
        assert r["adequacy"] in ("ADEQUATE", "PARTIAL", "INADEQUATE")


def test_bias_estimation(records, pipeline):
    signals = pipeline.ingestion.ingest(records)
    results = pipeline.bias.estimate(signals)
    assert len(results["signal_estimates"]) == 6
    assert results["bias_risk_label"] in ("LOW", "MODERATE", "HIGH")


def test_causal_confidence_rules(records, pipeline):
    """RWE SHALL NOT establish causation. All signals are hypothesis-generating."""
    signals = pipeline.ingestion.ingest(records)
    results = pipeline.causal.estimate(signals)
    assert results["overall_assessment"].startswith("All signals are HYPOTHESIS-GENERATING")
    for e in results["estimates"]:
        assert "Observational" in e["governance_rule"] or "causation" in e["governance_rule"].lower()


def test_signal_scoring(records, pipeline):
    signals = pipeline.ingestion.ingest(records)
    results = pipeline.scorer.score(signals)
    assert results["total_signals"] == 6
    assert results["hypothesis_only"] == 6  # All RWE signals are hypothesis only


def test_pipeline_integration(records, pipeline):
    state = WorkflowState()
    result = pipeline.process(records, state)

    assert len(result.signals) == 6
    assert result.causal_confidence["average_causal_confidence"] > 0
    assert result.pipeline_hash

    sci = state.scientific_state
    assert len(sci.rwe_evidence) == 6
    assert len(sci.negative_evidence) >= 2  # low causal confidence signals


def test_full_workflow_with_rwe():
    graph = build_workflow().compile(checkpointer=create_checkpointer())
    initial = WorkflowState()
    initial.scientific_state.input_context = {
        "drug_name": "metformin", "disease_name": "type 2 diabetes",
        "rationale": "RWE-informed: observational signals for cardiovascular and mortality benefit",
        "source": "VS-0004-test", "owner": "researcher",
    }
    config = {"configurable": {"thread_id": "vs-0004-test-001"}}
    result = graph.invoke(initial, config)
    fs = WorkflowState(**result) if isinstance(result, dict) else result

    assert fs.control_state.stage == LifecycleStage.COMPLETE
    assert len(fs.scientific_state.rwe_evidence) == 6
    assert len(fs.scientific_state.traditional_evidence) == 8  # VS-0003 still works
    assert len(fs.scientific_state.literature_evidence) == 8    # VS-0002 still works


def test_governance_rwe_not_causation(records, pipeline):
    """RWE signals must never be classified as establishing causation."""
    state = WorkflowState()
    result = pipeline.process(records, state)
    for s in result.scoring["signals"]:
        assert s["governance_rule"] == "RWE is hypothesis-generating — not proof of causation or efficacy"

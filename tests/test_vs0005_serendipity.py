"""E2E test for VS-0005 — Serendipity Discovery Intelligence."""
import json, os, pytest
from synthera.state.schema import WorkflowState, LifecycleStage
from synthera.data_plane.serendipity import (
    SerendipityPipeline, FailedTrialMiningNode, SecondaryEndpointMiningNode,
    UnexpectedResponderNode, OffTargetDiscoveryNode, DoseAnomalyNode,
    InteractionOpportunityNode, CrossIndicationDiscoveryNode,
    CompetingExplanationNode, SerendipitySignalScoringNode,
)
from synthera.workflow import build_workflow, create_checkpointer, audit_service

TEST_DATA_PATH = os.path.join(os.path.dirname(__file__), "serendipity_test_dataset.json")


@pytest.fixture
def records():
    with open(TEST_DATA_PATH) as f:
        return json.load(f)


@pytest.fixture
def pipeline():
    return SerendipityPipeline()


# ── Individual Node Tests ──

def test_ingestion_validates_signals(records):
    pipeline = SerendipityPipeline()
    signals = pipeline._ingest(records)
    assert len(signals) == 7
    for s in signals:
        assert s.signal_id
        assert s.signal_type in {
            "FAILED_TRIAL", "SECONDARY_ENDPOINT", "UNEXPECTED_RESPONDER",
            "OFF_TARGET", "DOSE_ANOMALY", "DRUG_INTERACTION", "CROSS_INDICATION",
        }
        assert s.source_provenance
        assert s.original_intent
        assert s.unexpected_observation


def test_failed_trial_mining(records, pipeline):
    signals = pipeline._ingest(records)
    result = pipeline.failed_trial_miner.mine(signals)
    # SER-0001 is FAILED_TRIAL
    assert len(result) >= 1
    sildenafil = next(r for r in result if r["drug_name"] == "sildenafil")
    assert sildenafil["primary_outcome"] == "NOT MET"
    assert sildenafil["secondary_of_interest"] == "Erectile function (patient-reported)"
    assert "FAILED_PRIMARY" in sildenafil["governance_flag"]


def test_secondary_endpoint_mining(records, pipeline):
    signals = pipeline._ingest(records)
    result = pipeline.secondary_miner.mine(signals)
    # SER-0001 (FAILED_TRIAL) + SER-0002 (SECONDARY_ENDPOINT) both have secondary endpoints
    assert len(result) >= 2
    for r in result:
        assert r["secondary_endpoint"]
        assert "exploratory" in r["caution"].lower() or "hypothesis" in r["caution"].lower()


def test_unexpected_responder_detection(records, pipeline):
    signals = pipeline._ingest(records)
    result = pipeline.unexpected_responder.detect(signals)
    # SER-0003 (UNEXPECTED_RESPONDER)
    assert len(result) >= 1
    ipi = next(r for r in result if r["drug_name"] == "ipilimumab")
    assert "TMB" in ipi["subgroup"] or "ANA" in ipi["subgroup"]
    assert "hypothesis-generating" in ipi["governance_flag"].lower()


def test_off_target_discovery(records, pipeline):
    signals = pipeline._ingest(records)
    result = pipeline.off_target.discover(signals)
    # SER-0004 (OFF_TARGET) is thalidomide
    assert len(result) >= 1
    thal = next(r for r in result if r["drug_name"] == "thalidomide")
    assert thal["mechanistic_plausibility"] == "HIGH"
    assert "hypothesis-generating" in thal["governance_flag"].lower()


def test_dose_anomaly_detection(records, pipeline):
    signals = pipeline._ingest(records)
    result = pipeline.dose_anomaly.detect(signals)
    # SER-0005 (DOSE_ANOMALY) is naltrexone LDN
    assert len(result) >= 1
    nal = next(r for r in result if r["drug_name"] == "naltrexone")
    assert "biphasic" in nal["observation"].lower() or "low-dose" in nal["observation"].lower()
    assert "hypothesis-generating" in nal["governance_flag"].lower()


def test_interaction_opportunity(records, pipeline):
    signals = pipeline._ingest(records)
    result = pipeline.interaction.discover(signals)
    # SER-0006 (DRUG_INTERACTION) is metformin + checkpoint inhibitors
    assert len(result) >= 1
    met = next(r for r in result if r["drug_name"] == "metformin")
    assert met["interacting_drug"]
    assert "combination safety" in met["governance_flag"].lower() or "hypothesis-generating" in met["governance_flag"].lower()


def test_cross_indication_discovery(records, pipeline):
    signals = pipeline._ingest(records)
    result = pipeline.cross_indication.discover(signals)
    # SER-0007 (CROSS_INDICATION) is propranolol
    assert len(result) >= 1
    prop = next(r for r in result if r["drug_name"] == "propranolol")
    assert prop["source_indication"] != prop["target_indication"]
    assert "hypothesis-generating" in prop["governance_flag"].lower()


def test_competing_explanations(records, pipeline):
    signals = pipeline._ingest(records)
    result = pipeline.competing.analyze(signals)
    assert len(result) == 7
    for r in result:
        assert r["count"] >= 0
    # SER-0001 (sildenafil) should have ADEQUATE explanations
    ser1 = next(r for r in result if r["signal_id"] == "SER-0001")
    assert ser1["count"] >= 2
    assert ser1["status"] == "ADEQUATE"


# ── Scoring & Governance Tests ──

def test_serendipity_signal_scoring(records, pipeline):
    signals = pipeline._ingest(records)
    result = pipeline.scorer.score(signals)
    assert result["total_signals"] == 7
    assert result["hypothesis_only"] == 7  # All serendipity signals are hypothesis-only
    # Scores should be sorted descending
    scores = [s["bias_adjusted_score"] for s in result["signals"]]
    assert scores == sorted(scores, reverse=True)


def test_governance_serendipity_not_conclusion(records, pipeline):
    """Serendipity observations are scientific signals, not conclusions."""
    signals = pipeline._ingest(records)
    result = pipeline.scorer.score(signals)
    for s in result["signals"]:
        assert s["governance_rule"] == (
            "Serendipity observations are scientific signals, not conclusions. "
            "Hypothesis-generating only — do not establish efficacy or causation."
        )


# ── Pipeline Integration Test ──

def test_pipeline_integration(records, pipeline):
    state = WorkflowState()
    result = pipeline.process(records, state)

    assert len(result.signals) == 7
    assert result.pipeline_hash
    assert len(result.failed_trials) >= 1
    assert len(result.secondary_endpoints) >= 2
    assert len(result.unexpected_responders) >= 1
    assert len(result.off_targets) >= 1
    assert len(result.dose_anomalies) >= 1
    assert len(result.interaction_opportunities) >= 1
    assert len(result.cross_indications) >= 1
    assert len(result.competing_explanations) == 7

    sci = state.scientific_state
    assert len(sci.serendipity_signals) == 7

    # Contradictions: competing explanation gaps + self-documented contradictions
    assert len(sci.contradictions) >= 1


def test_contradictions_preserved(records, pipeline):
    """Contradictory evidence must be preserved — SER-0003, SER-0005 have contradicting_evidence."""
    state = WorkflowState()
    result = pipeline.process(records, state)

    contradictions = state.scientific_state.contradictions
    # SER-0003 has self-documented contradictions (checkpoint inhibitor non-responders)
    ser3_contradictions = [c for c in contradictions if c.get("signal_id") == "SER-0003"]
    assert len(ser3_contradictions) >= 1, "SER-0003 contradicting evidence must be preserved"


def test_negative_evidence_preserved(records, pipeline):
    """Contradictory and negative evidence must be preserved — SER-0005 has documented contradicting_evidence."""
    state = WorkflowState()
    result = pipeline.process(records, state)

    # SER-0005 (naltrexone LDN) has self-documented contradicting evidence
    contradictions = state.scientific_state.contradictions
    ser5_contras = [c for c in contradictions if c.get("signal_id") == "SER-0005"]
    assert len(ser5_contras) >= 1, "SER-0005 contradicting evidence must be preserved"

    # SER-0003 (ipilimumab) also has contradicting evidence
    ser3_contras = [c for c in contradictions if c.get("signal_id") == "SER-0003"]
    assert len(ser3_contras) >= 1, "SER-0003 contradicting evidence must be preserved"


# ── Full Workflow Test ──

def test_full_workflow_with_serendipity():
    graph = build_workflow().compile(checkpointer=create_checkpointer())
    initial = WorkflowState()
    initial.scientific_state.input_context = {
        "drug_name": "metformin", "disease_name": "type 2 diabetes",
        "rationale": "Serendipity-informed: unexpected cancer signal from diabetes cohort",
        "source": "VS-0005-test", "owner": "researcher",
    }
    config = {"configurable": {"thread_id": "vs-0005-test-001"}}
    result = graph.invoke(initial, config)
    fs = WorkflowState(**result) if isinstance(result, dict) else result

    assert fs.control_state.stage == LifecycleStage.COMPLETE
    assert len(fs.scientific_state.serendipity_signals) == 7
    # Regression: all prior domains still work
    assert len(fs.scientific_state.rwe_evidence) == 6          # VS-0004
    assert len(fs.scientific_state.traditional_evidence) == 8  # VS-0003
    assert len(fs.scientific_state.literature_evidence) == 8   # VS-0002

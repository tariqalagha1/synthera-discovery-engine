"""E2E test for VS-0012 — Multi-Omics Intelligence."""
import json, os, pytest
from synthera.state.schema import WorkflowState, LifecycleStage
from synthera.data_plane.omics import (
    OmicsPipeline, GenomicsAdapter, TranscriptomicsAdapter,
    ProteomicsAdapter, MetabolomicsAdapter, EpigenomicsAdapter,
    BiomarkerFusionEngine, MolecularStratificationEngine,
    OmicsConfidenceEngine,
)
from synthera.workflow import build_workflow, create_checkpointer, audit_service

TEST_DATA_PATH = os.path.join(os.path.dirname(__file__), "omics_test_dataset.json")


@pytest.fixture
def records():
    with open(TEST_DATA_PATH) as f:
        return json.load(f)


@pytest.fixture
def pipeline():
    return OmicsPipeline()


def test_ingestion(records, pipeline):
    profiles = pipeline._ingest(records)
    assert len(profiles) == 8
    domains = {p.domain for p in profiles}
    assert "GENOMICS" in domains
    assert "TRANSCRIPTOMICS" in domains
    assert "PROTEOMICS" in domains
    assert "METABOLOMICS" in domains
    assert "EPIGENOMICS" in domains


def test_genomics_adapter(records, pipeline):
    profiles = pipeline._ingest(records)
    result = pipeline.genomics.analyze(profiles)
    assert len(result) == 2
    assert result[0]["significance"] in ("PATHOGENIC", "LIKELY_PATHOGENIC", "UNCERTAIN")


def test_transcriptomics_adapter(records, pipeline):
    profiles = pipeline._ingest(records)
    result = pipeline.transcriptomics.analyze(profiles)
    assert len(result) == 2
    assert result[0]["direction"] in ("UPREGULATED", "DOWNREGULATED", "UNCHANGED")


def test_proteomics_adapter(records, pipeline):
    profiles = pipeline._ingest(records)
    result = pipeline.proteomics.analyze(profiles)
    assert len(result) == 1


def test_biomarker_fusion(records, pipeline):
    profiles = pipeline._ingest(records)
    g = pipeline.genomics.analyze(profiles)
    t = pipeline.transcriptomics.analyze(profiles)
    p = pipeline.proteomics.analyze(profiles)
    m = pipeline.metabolomics.analyze(profiles)
    e = pipeline.epigenomics.analyze(profiles)
    state = WorkflowState()
    biomarkers = pipeline.biomarker_fusion.fuse(state, g, t, p, m, e)
    assert len(biomarkers) > 0
    # PRKAA1 should have multi-domain evidence (GENOMICS + TRANSCRIPTOMICS + PROTEOMICS + EPIGENOMICS)
    prkaa1 = next((b for b in biomarkers if b["gene"] == "PRKAA1"), None)
    assert prkaa1 is not None
    assert prkaa1["domain_count"] >= 3


def test_molecular_stratification(records, pipeline):
    profiles = pipeline._ingest(records)
    g = pipeline.genomics.analyze(profiles)
    t = pipeline.transcriptomics.analyze(profiles)
    subtypes = pipeline.stratification.stratify(g, t)
    assert len(subtypes) >= 2  # pathogenic variant + expression


def test_omics_confidence(records, pipeline):
    profiles = pipeline._ingest(records)
    g = pipeline.genomics.analyze(profiles)
    t = pipeline.transcriptomics.analyze(profiles)
    p = pipeline.proteomics.analyze(profiles)
    m = pipeline.metabolomics.analyze(profiles)
    e = pipeline.epigenomics.analyze(profiles)
    state = WorkflowState()
    biomarkers = pipeline.biomarker_fusion.fuse(state, g, t, p, m, e)
    result = pipeline.confidence.score(g, t, p, m, e, biomarkers)
    assert result["composite_confidence"] > 0
    assert result["confidence_tier"] in ("HIGH", "MODERATE", "LOW")
    assert "domain_scores" in result


def test_pipeline_integration(records, pipeline):
    state = WorkflowState()
    state.scientific_state.mechanism_dossiers = [{
        "mechanism_id": "MECH-001",
        "targets": ["AMPK"],
        "pathways": ["AMPK signaling"],
        "biomarkers": ["HbA1c"],
        "confidence": {"adjusted_score": 0.68},
    }]
    result = pipeline.process(records, state)
    assert result.pipeline_hash
    assert len(result.biomarkers) > 0
    assert len(result.subtypes) >= 2
    # Mechanism dossier enriched
    dossier = state.scientific_state.mechanism_dossiers[0]
    assert "omics_evidence" in dossier
    assert dossier["omics_evidence"]["fused_biomarkers"] > 0


def test_full_workflow_with_omics():
    graph = build_workflow().compile(checkpointer=create_checkpointer())
    initial = WorkflowState()
    initial.scientific_state.input_context = {
        "drug_name": "metformin", "disease_name": "type 2 diabetes",
        "rationale": "Multi-omics biomarker discovery",
        "source": "VS-0012-test", "owner": "researcher",
    }
    config = {"configurable": {"thread_id": "vs-0012-test-001"}}
    result = graph.invoke(initial, config)
    fs = WorkflowState(**result) if isinstance(result, dict) else result

    assert fs.control_state.stage == LifecycleStage.COMPLETE
    # Mechanism dossier exists (enriched by omics, then rebuilt by mechanism pipeline)
    assert len(fs.scientific_state.mechanism_dossiers) >= 1
    dossier = fs.scientific_state.mechanism_dossiers[0]
    assert "targets" in dossier
    # Regression: all prior domains still work
    assert len(fs.scientific_state.serendipity_signals) == 7
    assert len(fs.scientific_state.literature_evidence) == 8
    assert fs.portfolio_state.priority != ""

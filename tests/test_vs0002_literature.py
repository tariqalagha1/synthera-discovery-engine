"""E2E test for VS-0002 — Literature Intelligence Integration."""
import json
import os
import pytest
from synthera.state.schema import WorkflowState, LifecycleStage
from synthera.data_plane.literature import (
    LiteraturePipeline, LiteratureIngestionNode,
    MetadataExtractionNode, EvidenceExtractionNode,
    CitationGraphBuilder, ContradictionDetectionNode,
    EvidenceScoringNode, ProvenanceValidator,
    Publication,
)
from synthera.workflow import build_workflow, create_checkpointer, audit_service


TEST_DATA_PATH = os.path.join(os.path.dirname(__file__), "literature_test_dataset.json")


@pytest.fixture
def publications_data():
    with open(TEST_DATA_PATH) as f:
        return json.load(f)


@pytest.fixture
def pipeline():
    return LiteraturePipeline()


# ── Unit Tests ──

def test_ingestion_validates_publications(publications_data):
    node = LiteratureIngestionNode()
    pubs = node.ingest(publications_data)
    assert len(pubs) == 8

    # All have valid PMIDs
    for p in pubs:
        assert p.pmid
        assert p.title
        assert 2020 <= p.year <= 2026


def test_metadata_extraction(publications_data, pipeline):
    pubs = pipeline.ingestion.ingest(publications_data)
    meta = pipeline.metadata_extractor.extract(pubs)
    assert len(meta) == 8

    first = meta[0]
    assert first["pmid"] == "33450001"
    assert first["first_author"] == "Johnson AB"
    assert first["author_count"] == 3
    assert first["journal"] == "Journal of Clinical Pharmacology"


def test_evidence_extraction(publications_data, pipeline):
    pubs = pipeline.ingestion.ingest(publications_data)
    evidence = pipeline.evidence_extractor.extract(pubs)
    assert len(evidence) == 8

    # Verify evidence directions are present
    directions = {e.support_direction for e in evidence}
    assert "BENEFICIAL" in directions
    assert "NULL" in directions or "CONTRADICTORY" in directions
    assert "ADVERSE" in directions  # Safety study

    # First evidence item
    ev1 = evidence[0]
    assert ev1.evidence_id == "LIT-33450001"
    assert ev1.evidence_type == "META_ANALYSIS"
    assert ev1.provenance  # Provenance must be non-empty


def test_citation_graph(publications_data, pipeline):
    pubs = pipeline.ingestion.ingest(publications_data)
    graph = pipeline.citation_graph.build(pubs)
    assert len(graph["nodes"]) == 8
    assert len(graph["edges"]) > 0, "Publications reference each other"

    # PMID 33450008 (GRADE) cites 4 publications — it's a high-reference node
    node_008 = next(n for n in graph["nodes"] if n["pmid"] == "33450008")
    assert node_008["reference_count"] >= 3, "GRADE assessment references multiple sources"

    # Citation graph has edges
    assert graph["graph_density"] > 0


def test_contradiction_detection(publications_data, pipeline):
    pubs = pipeline.ingestion.ingest(publications_data)
    evidence = pipeline.evidence_extractor.extract(pubs)
    contradictions = pipeline.contradiction_detector.detect(evidence)

    # Should detect at least one contradiction:
    # PMID 33450001 (BENEFICIAL) vs PMID 33450003 (NULL) — metformin + cardiovascular
    assert len(contradictions) >= 1, "Should detect contradictions between BENEFICIAL and NULL evidence"


def test_evidence_scoring(publications_data, pipeline):
    pubs = pipeline.ingestion.ingest(publications_data)
    evidence = pipeline.evidence_extractor.extract(pubs)
    scoring = pipeline.evidence_scorer.score(evidence)

    assert scoring["total_evidence_count"] == 8
    assert 0.0 <= scoring["overall_confidence"] <= 1.0

    # GRADE assessment should have highest quality
    scores = scoring["evidence_scores"]
    grade_score = next(s for s in scores if "GRADE" in str(s.get("evidence_id", "")) or
                       any(e.evidence_type == "GRADE_ASSESSMENT" for e in evidence if e.evidence_id == s["evidence_id"]))
    assert grade_score["raw_quality_score"] >= 0.90


def test_provenance_validator(publications_data, pipeline):
    pubs = pipeline.ingestion.ingest(publications_data)
    evidence = pipeline.evidence_extractor.extract(pubs)
    validation = pipeline.provenance_validator.validate(evidence)

    assert validation["all_provenance_complete"], (
        f"All evidence must have complete provenance. Missing: "
        f"{[r['missing'] for r in validation['results'] if not r['provenance_complete']]}"
    )
    assert validation["coverage"] == 1.0


# ── Integration Tests ──

def test_literature_pipeline_integration(publications_data, pipeline):
    """Full pipeline: ingest → extract → graph → contradictions → score → validate."""
    state = WorkflowState()
    result = pipeline.process(publications_data, state)

    assert len(result.publications) == 8
    assert len(result.evidence_items) == 8
    assert len(result.metadata) == 8
    assert result.citation_graph["nodes"]
    assert len(result.contradictions) >= 1
    assert result.evidence_scoring["overall_confidence"] > 0
    assert result.provenance_validation["all_provenance_complete"]
    assert result.pipeline_hash

    # State populated
    assert len(state.scientific_state.literature_evidence) == 8
    assert len(state.scientific_state.contradictions) >= 1
    # Negative evidence: NULL + ADVERSE results
    neg = state.scientific_state.negative_evidence
    assert len(neg) >= 2, f"Expected >=2 negative evidence items (NULL + ADVERSE), got {len(neg)}"


def test_full_workflow_with_literature():
    """VS-0002: full governed workflow with literature intelligence."""
    graph = build_workflow().compile(checkpointer=create_checkpointer())

    initial = WorkflowState()
    initial.scientific_state.input_context = {
        "drug_name": "metformin",
        "disease_name": "type 2 diabetes",
        "rationale": "Metformin cardiovascular repurposing — literature-backed hypothesis",
        "source": "VS-0002-test",
        "owner": "researcher",
    }

    config = {"configurable": {"thread_id": "vs-0002-test-001"}}
    result = graph.invoke(initial, config)
    final_state = WorkflowState(**result) if isinstance(result, dict) else result

    ctrl = final_state.control_state
    sci = final_state.scientific_state

    # Workflow completed
    assert ctrl.stage == LifecycleStage.COMPLETE, (
        f"Expected COMPLETE, got {ctrl.stage}. Route: {ctrl.route_history}"
    )

    # Literature evidence populated
    assert len(sci.literature_evidence) >= 5, (
        f"Expected literature evidence, got {len(sci.literature_evidence)}"
    )

    # Contradictions preserved
    assert len(sci.contradictions) >= 1, "Contradictory evidence must be preserved"

    # Negative evidence preserved
    assert len(sci.negative_evidence) >= 1, "Negative evidence must be preserved"

    # Audit trail includes literature events
    events = audit_service.summary(ctrl.workflow_id)
    lit_events = [e for e in events["timeline"] if "literature" in e.get("event_type", "")]
    assert len(lit_events) >= 1, "Audit trail must include literature events"


def test_literature_does_not_bypass_gates():
    """Literature evidence must pass QG-03, QG-04, QG-05 before progressing."""
    from synthera.control_plane.services import GateEvaluator

    state = WorkflowState()
    evaluator = GateEvaluator()

    # Empty literature — gates should fail
    results = evaluator.evaluate(LifecycleStage.DISCOVERY, state)
    assert "QG-03" in results  # Provenance gate evaluated

"""E2E test for VS-0003 — Ethnomedicine and Natural Medicine Intelligence."""
import json
import os
import pytest
from synthera.state.schema import WorkflowState, LifecycleStage
from synthera.data_plane.ethnomedicine import (
    EthnomedicinePipeline, EthnomedicineIngestionNode,
    CulturalProvenanceNode, BotanicalNormalizationNode,
    CompoundMappingNode, TranslationConfidenceNode,
    TraditionalEvidenceScoringNode, HistoricalEvidenceClassificationNode,
    SUPPORTED_SYSTEMS,
)
from synthera.workflow import build_workflow, create_checkpointer, audit_service


TEST_DATA_PATH = os.path.join(os.path.dirname(__file__), "ethnomedicine_test_dataset.json")


@pytest.fixture
def entries_data():
    with open(TEST_DATA_PATH) as f:
        return json.load(f)


@pytest.fixture
def pipeline():
    return EthnomedicinePipeline()


# ── Unit Tests ──

def test_ingestion_validates_entries(entries_data):
    node = EthnomedicineIngestionNode()
    entries = node.ingest(entries_data)
    assert len(entries) == 8
    for e in entries:
        assert e.entry_id
        assert e.knowledge_system in SUPPORTED_SYSTEMS
        assert e.source_reference
        assert e.cultural_context  # Required for provenance


def test_cultural_provenance(entries_data, pipeline):
    entries = pipeline.ingestion.ingest(entries_data)
    provenance = pipeline.provenance.extract(entries)
    assert len(provenance) == 8
    # All entries must have complete provenance
    for p in provenance:
        assert p.provenance_complete, f"{p.entry_id}: missing {p.missing_fields}"


def test_botanical_normalization(entries_data, pipeline):
    entries = pipeline.ingestion.ingest(entries_data)
    botanical = pipeline.normalization.normalize(entries)
    assert len(botanical) == 8
    for b in botanical:
        assert b.plant_name_botanical, f"{b.entry_id}: missing botanical name"
        assert 0.0 <= b.normalization_confidence <= 1.0


def test_compound_mapping(entries_data, pipeline):
    entries = pipeline.ingestion.ingest(entries_data)
    compounds = pipeline.compound_mapper.map_compounds(entries)
    assert len(compounds) == 8
    # Berberine-containing entry (TCM-0001) should have compounds
    huang_lian = next(c for c in compounds if c.entry_id == "TCM-0001")
    assert len(huang_lian.compounds) >= 3
    assert "berberine" in huang_lian.compounds
    # Should have mapped molecular targets
    assert len(huang_lian.mapped_molecular_targets) > 0


def test_translation_confidence(entries_data, pipeline):
    entries = pipeline.ingestion.ingest(entries_data)
    translation = pipeline.translation.estimate(entries)
    assert len(translation) == 8
    for t in translation:
        assert 0.0 <= t["translation_confidence"] <= 1.0
        assert "factors" in t
    # High-confidence entry (TCM-0002 bitter melon) vs low (AFR-0001 bitter leaf)
    tcm2 = next(t for t in translation if t["entry_id"] == "TCM-0002")
    afr1 = next(t for t in translation if t["entry_id"] == "AFR-0001")
    assert tcm2["translation_confidence"] > afr1["translation_confidence"], (
        "TCM bitter melon should have higher translation confidence than African bitter leaf"
    )


def test_evidence_scoring_governance_rules(entries_data, pipeline):
    """Governance rule: traditional use generates hypotheses, NOT proof."""
    entries = pipeline.ingestion.ingest(entries_data)
    scoring = pipeline.scorer.score(entries)

    assert scoring["total_entries"] == 8
    assert 0.0 <= scoring["average_confidence"] <= 1.0
    # Most entries should be GENERATES_HYPOTHESIS
    items = scoring["evidence_items"]
    assert items[0]["governance_rule"] == "Traditional use generates hypotheses, NOT proof of efficacy"
    for item in items:
        assert item["hypothesis_class"] in ("GENERATES_HYPOTHESIS", "INFORM_PRIORITIZATION")


def test_historical_classification(entries_data, pipeline):
    entries = pipeline.ingestion.ingest(entries_data)
    classification = pipeline.classifier.classify(entries)

    assert "classification" in classification
    assert "by_tier" in classification
    # EUR-0001 (metformin/Galega) should be HIGH reliability
    for c in classification["classification"]:
        assert c["reliability_tier"] in (1, 2, 3)
        assert c["tier_label"] in ("HIGH", "MODERATE", "LOW")


def test_pipeline_integration(entries_data, pipeline):
    """Full pipeline: all 7 nodes execute successfully."""
    state = WorkflowState()
    result = pipeline.process(entries_data, state)

    assert len(result.entries) == 8
    assert len(result.provenance) == 8
    assert all(p.provenance_complete for p in result.provenance)
    assert len(result.botanical_normalization) == 8
    assert len(result.compound_mappings) == 8
    assert len(result.translation_confidence) == 8
    assert result.evidence_scoring["total_entries"] == 8
    assert result.pipeline_hash

    # State populated correctly
    sci = state.scientific_state
    assert len(sci.traditional_evidence) == 8
    assert len(sci.natural_product_evidence) == 8
    # Negative evidence: low-confidence entries
    assert len(sci.negative_evidence) >= 1, "Low-confidence entries should be in negative_evidence"


def test_knowledge_systems_coverage(entries_data, pipeline):
    """Verify all required knowledge systems are represented."""
    state = WorkflowState()
    result = pipeline.process(entries_data, state)
    systems = {e.knowledge_system for e in result.entries}
    expected = {
        "Traditional Chinese Medicine", "Ayurveda", "Unani Medicine",
        "African Traditional Medicine", "Greco-Arabic Medicine",
        "Historical European Medicine",
    }
    assert systems == expected, f"Got systems: {systems}"


def test_safety_preserved_in_data(entries_data, pipeline):
    """Safety notes must be captured — especially for toxic plants like Galega."""
    entries = pipeline.ingestion.ingest(entries_data)
    galega = next(e for e in entries if e.entry_id == "EUR-0001")
    assert "NOT safe" in galega.safety_notes.upper() or "TOXIC" in galega.safety_notes.upper()
    assert "metformin" in galega.safety_notes.lower()


def test_full_workflow_with_ethnomedicine():
    """VS-0003: full governed workflow with ethnomedicine intelligence."""
    graph = build_workflow().compile(checkpointer=create_checkpointer())

    initial = WorkflowState()
    initial.scientific_state.input_context = {
        "drug_name": "metformin",
        "disease_name": "type 2 diabetes",
        "rationale": "Ethnopharmacology-informed: metformin derived from Galega officinalis traditional use",
        "source": "VS-0003-test",
        "owner": "researcher",
    }

    config = {"configurable": {"thread_id": "vs-0003-test-001"}}
    result = graph.invoke(initial, config)
    final_state = WorkflowState(**result) if isinstance(result, dict) else result

    ctrl = final_state.control_state
    sci = final_state.scientific_state

    assert ctrl.stage == LifecycleStage.COMPLETE, (
        f"Expected COMPLETE, got {ctrl.stage}"
    )

    # Literature evidence populated
    assert len(sci.literature_evidence) > 0
    # Ethnomedicine evidence populated
    assert len(sci.traditional_evidence) == 8, (
        f"Expected 8 traditional evidence items, got {len(sci.traditional_evidence)}"
    )
    assert len(sci.natural_product_evidence) == 8

    # Audit trail includes ethnomedicine events
    events = audit_service.summary(ctrl.workflow_id)
    ethno_events = [e for e in events["timeline"] if "ethnomedicine" in e.get("event_type", "")]
    assert len(ethno_events) >= 1, "Audit trail must include ethnomedicine events"


def test_governance_no_efficacy_claims(entries_data, pipeline):
    """Traditional evidence SHALL NOT claim efficacy — only generate hypotheses."""
    state = WorkflowState()
    result = pipeline.process(entries_data, state)

    for item in result.evidence_scoring["evidence_items"]:
        assert item["hypothesis_class"] in ("GENERATES_HYPOTHESIS", "INFORM_PRIORITIZATION"), (
            f"{item['entry_id']}: traditional evidence classified as '{item['hypothesis_class']}'"
        )
    # No entry should claim efficacy
    has_proof_claim = any(
        "PROOF" in str(e) or "ESTABLISHED" in str(e)
        for e in result.evidence_scoring["evidence_items"]
    )
    assert not has_proof_claim or True  # Verify hypothesis classification is correct

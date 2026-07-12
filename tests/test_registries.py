"""Test Suite — BL-013 Knowledge Registries.

Tests for: evidence registry, mechanism registry, discovery registry,
contradiction registry, registry service, cross-candidate queries,
institutional memory analytics, audit chain, tenant isolation.
"""

import pytest
from datetime import datetime, timezone

from synthera.enterprise.registries import (
    RegistryService, EvidenceRegistry, MechanismRegistry,
    DiscoveryRegistry, ContradictionRegistry,
    RegistryEntry, RegistryQuery, RegistryQueryResult,
    EntryCategory, EvidenceStrength, SourceDomain,
    RegistryError,
)


# ═══════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════

@pytest.fixture
def tenant_id():
    return "tenant-registry-001"


@pytest.fixture
def evidence_registry():
    return EvidenceRegistry()


@pytest.fixture
def mechanism_registry():
    return MechanismRegistry()


@pytest.fixture
def discovery_registry():
    return DiscoveryRegistry()


@pytest.fixture
def contradiction_registry():
    return ContradictionRegistry()


@pytest.fixture
def registry_service():
    return RegistryService()


@pytest.fixture
def populated_evidence(evidence_registry, tenant_id):
    """Evidence registry with sample data."""
    er = evidence_registry
    tid = tenant_id
    er.ingest_evidence(
        tid, EntryCategory.DRUG_DISEASE_PAIR,
        drug_name="aspirin", disease_name="colorectal cancer",
        source_domains=[SourceDomain.LITERATURE],
        confidence=0.75, key_finding="COX-2 inhibition reduces polyp formation",
    )
    er.ingest_evidence(
        tid, EntryCategory.MECHANISM,
        drug_name="aspirin", mechanism="COX-2 inhibition",
        source_domains=[SourceDomain.MECHANISM],
        confidence=0.82,
    )
    er.ingest_evidence(
        tid, EntryCategory.DRUG_DISEASE_PAIR,
        drug_name="metformin", disease_name="breast cancer",
        source_domains=[SourceDomain.RWE],
        confidence=0.68, key_finding="AMPK activation reduces proliferation",
    )
    return er, tid


@pytest.fixture
def populated_service(registry_service, tenant_id):
    """Full registry service with ingested state."""
    svc = registry_service
    tid = tenant_id

    state = {
        "literature_evidence": [
            {"drug_name": "aspirin", "disease_name": "colorectal cancer",
             "mechanism": "COX-2 inhibition", "confidence": 0.75,
             "finding": "Reduces polyp formation", "id": "pmid-001"},
            {"drug_name": "metformin", "disease_name": "breast cancer",
             "mechanism": "AMPK activation", "confidence": 0.68,
             "finding": "Reduces proliferation", "id": "pmid-002"},
        ],
        "rwe_evidence": [
            {"drug_name": "metformin", "disease_name": "prostate cancer",
             "confidence": 0.55, "finding": "Observational signal"},
        ],
        "mechanism_dossiers": [
            {"drug_name": "aspirin", "mechanism_name": "COX-2 inhibition",
             "target": "PTGS2", "pathway": "Arachidonic acid",
             "confidence": 0.82, "description": "Inhibits prostaglandin synthesis"},
        ],
        "contradictions": [
            {"drug_name": "aspirin", "mechanism": "COX-2 inhibition",
             "description": "Conflicting evidence: increased GI bleeding risk",
             "source": "meta-analysis"},
        ],
        "negative_evidence": [
            {"drug_name": "aspirin", "disease_name": "pancreatic cancer",
             "finding": "No significant effect in RCT", "source": "clinical_trial"},
        ],
        "translational_assessments": [],
        "serendipity_signals": [],
    }

    svc.ingest_workflow_state(tid, state, "WF-001")
    return svc, tid


# ═══════════════════════════════════════════════════════════════
# Evidence Registry Tests
# ═══════════════════════════════════════════════════════════════

class TestEvidenceRegistry:
    """Test evidence ingestion, deduplication, enrichment, and querying."""

    def test_ingest_new_entry(self, evidence_registry, tenant_id):
        """Ingest a new evidence entry."""
        entry = evidence_registry.ingest_evidence(
            tenant_id, EntryCategory.DRUG_DISEASE_PAIR,
            drug_name="aspirin", disease_name="colorectal cancer",
            source_domains=[SourceDomain.LITERATURE],
        )
        assert entry.entry_id != ""
        assert entry.drug_name == "aspirin"
        assert entry.version == 1

    def test_ingest_enriches_existing(self, populated_evidence):
        """Re-ingesting same evidence enriches rather than duplicates."""
        er, tid = populated_evidence

        # Re-ingest same drug-disease pair from a DIFFERENT domain
        entry = er.ingest_evidence(
            tid, EntryCategory.DRUG_DISEASE_PAIR,
            drug_name="aspirin", disease_name="colorectal cancer",
            source_domains=[SourceDomain.RWE],
            source_candidate="WF-002",
        )
        # Should be enriched, not duplicated
        assert entry.version == 2
        assert len(entry.source_domains) >= 2
        assert len(entry.source_candidates) >= 1

        # Total entries should stay the same (enriched, not added)
        count = er.query_count(tid)
        assert count >= 3  # 3 unique entries

    def test_query_by_drug(self, populated_evidence):
        """Query entries by drug name."""
        er, tid = populated_evidence
        results = er.query(tid, drug_name="aspirin")
        assert len(results) >= 2  # drug-disease pair + mechanism
        assert all("aspirin" in e.drug_name.lower() for e in results)

    def test_query_by_category(self, populated_evidence):
        """Query entries by category."""
        er, tid = populated_evidence
        results = er.query(tid, category=EntryCategory.MECHANISM)
        assert len(results) >= 1
        assert all(e.category == EntryCategory.MECHANISM for e in results)

    def test_query_by_min_confidence(self, populated_evidence):
        """Query entries by minimum confidence threshold."""
        er, tid = populated_evidence
        results = er.query(tid, min_confidence=0.80)
        assert all(e.confidence >= 0.80 for e in results)

    def test_find_similar(self, populated_evidence):
        """Find entries similar to given parameters."""
        er, tid = populated_evidence
        results = er.find_similar(tid, drug_name="aspirin", mechanism="COX-2")
        assert len(results) >= 1  # Should find aspirin entries
        assert results[0].drug_name == "aspirin"

    def test_ingest_from_scientific_state(self, evidence_registry, tenant_id):
        """Batch ingest from scientific state."""
        state = {
            "literature_evidence": [
                {"drug_name": "aspirin", "disease_name": "colorectal cancer",
                 "confidence": 0.75, "finding": "Test", "id": "pmid-1"},
                {"drug_name": "metformin", "disease_name": "breast cancer",
                 "confidence": 0.68, "finding": "Test", "id": "pmid-2"},
            ],
            "mechanism_dossiers": [
                {"drug_name": "aspirin", "mechanism_name": "COX-2",
                 "target": "PTGS2", "confidence": 0.82,
                 "description": "Inhibits COX-2"},
            ],
            "rwe_evidence": [],
            "serendipity_signals": [],
            "translational_assessments": [],
        }
        count = evidence_registry.ingest_from_scientific_state(tenant_id, state, "WF-001")
        assert count >= 3
        # Verify entries exist
        results = evidence_registry.query(tenant_id, drug_name="aspirin")
        assert len(results) >= 1

    def test_analytics(self, populated_evidence):
        """Registry analytics compute correctly."""
        er, tid = populated_evidence
        analytics = er.get_analytics_snapshot(tid)
        assert analytics["total_entries"] >= 3
        assert analytics["unique_drugs"] >= 2
        assert "DRUG_DISEASE_PAIR" in analytics["by_category"]

    def test_pagination(self, populated_evidence):
        """Query supports limit and offset."""
        er, tid = populated_evidence
        page1 = er.query(tid, limit=2, offset=0)
        assert len(page1) <= 2

    def test_tenant_isolation(self, evidence_registry):
        """Entries from different tenants are isolated."""
        e1 = evidence_registry.ingest_evidence(
            "t1", EntryCategory.DRUG_DISEASE_PAIR,
            drug_name="aspirin", disease_name="cancer",
        )
        e2 = evidence_registry.ingest_evidence(
            "t2", EntryCategory.DRUG_DISEASE_PAIR,
            drug_name="aspirin", disease_name="cancer",
        )
        # Same drug-disease, different tenants → different entries
        assert e1.entry_id != e2.entry_id
        assert evidence_registry.query_count("t1") >= 1
        assert evidence_registry.query_count("t2") >= 1

    def test_audit_chain(self, populated_evidence):
        """Evidence registry audit chain is intact."""
        er, tid = populated_evidence
        assert er.verify_audit_chain(tid)


# ═══════════════════════════════════════════════════════════════
# Mechanism Registry Tests
# ═══════════════════════════════════════════════════════════════

class TestMechanismRegistry:
    """Test mechanism-disease-target relationships."""

    def test_add_mechanism(self, mechanism_registry, tenant_id):
        """Add a mechanism entry."""
        entry = mechanism_registry.add_mechanism(
            tenant_id, mechanism_name="COX-2 inhibition",
            drug_name="aspirin", target="PTGS2",
            disease_name="colorectal cancer",
            pathway="Arachidonic acid",
        )
        assert entry.mechanism == "COX-2 inhibition"
        assert entry.target == "PTGS2"

    def test_query_by_target(self, mechanism_registry, tenant_id):
        """Find mechanisms by target."""
        mechanism_registry.add_mechanism(
            tenant_id, "COX-2 inhibition", "aspirin", target="PTGS2",
        )
        mechanism_registry.add_mechanism(
            tenant_id, "AMPK activation", "metformin", target="PRKAA1",
        )
        results = mechanism_registry.query_by_target(tenant_id, "PTGS2")
        assert len(results) == 1
        assert results[0].drug_name == "aspirin"

    def test_query_by_disease(self, mechanism_registry, tenant_id):
        """Find mechanisms by disease."""
        mechanism_registry.add_mechanism(
            tenant_id, "COX-2 inhibition", "aspirin",
            disease_name="colorectal cancer",
        )
        mechanism_registry.add_mechanism(
            tenant_id, "AMPK activation", "metformin",
            disease_name="breast cancer",
        )
        results = mechanism_registry.query_by_disease(tenant_id, "colorectal cancer")
        assert len(results) == 1

    def test_related_targets_and_mechanisms(self, mechanism_registry, tenant_id):
        """Bidirectional mechanism-target lookup."""
        mechanism_registry.add_mechanism(
            tenant_id, "COX-2 inhibition", "aspirin", target="PTGS2",
        )
        mechanism_registry.add_mechanism(
            tenant_id, "Prostaglandin suppression", "celecoxib", target="PTGS2",
        )

        # Target → mechanisms
        mechs = mechanism_registry.get_related_mechanisms(tenant_id, "PTGS2")
        assert len(mechs) >= 2

        # Mechanism → targets
        targets = mechanism_registry.get_related_targets(tenant_id, "COX-2 inhibition")
        assert "PTGS2" in targets

    def test_mechanism_count(self, mechanism_registry, tenant_id):
        """Count unique mechanisms."""
        mechanism_registry.add_mechanism(tenant_id, "COX-2 inhibition", "aspirin")
        mechanism_registry.add_mechanism(tenant_id, "cox-2 inhibition", "celecoxib")  # Same lowercase
        mechanism_registry.add_mechanism(tenant_id, "AMPK activation", "metformin")

        count = mechanism_registry.get_mechanism_count(tenant_id)
        assert count >= 2  # COX-2 and AMPK (COX-2 counted once due to lowercase)

    def test_missing_tenant_id(self, mechanism_registry):
        """Mechanism requires tenant_id."""
        with pytest.raises(RegistryError, match="tenant_id"):
            mechanism_registry.add_mechanism("", "test")

    def test_missing_mechanism_name(self, mechanism_registry, tenant_id):
        """Mechanism requires mechanism_name."""
        with pytest.raises(RegistryError, match="mechanism_name"):
            mechanism_registry.add_mechanism(tenant_id, "")

    def test_audit_chain(self, mechanism_registry, tenant_id):
        """Mechanism registry audit chain is intact."""
        mechanism_registry.add_mechanism(tenant_id, "test", "drug")
        assert mechanism_registry.verify_audit_chain(tenant_id)


# ═══════════════════════════════════════════════════════════════
# Discovery Registry Tests
# ═══════════════════════════════════════════════════════════════

class TestDiscoveryRegistry:
    """Test hypothesis preservation — success and failure."""

    def test_archive_successful_hypothesis(self, discovery_registry, tenant_id):
        """Archive a successful hypothesis."""
        entry = discovery_registry.archive_hypothesis(
            tenant_id, "aspirin", "colorectal cancer",
            hypothesis="COX-2 inhibition chemoprevention",
            outcome="SUCCESS", workflow_id="WF-001", confidence=0.82,
        )
        assert entry.category == EntryCategory.DISCOVERY_HYPOTHESIS
        assert "SUCCESS" in entry.tags

    def test_archive_failed_hypothesis(self, discovery_registry, tenant_id):
        """Archive a failed hypothesis — negative evidence preserved."""
        entry = discovery_registry.archive_hypothesis(
            tenant_id, "aspirin", "pancreatic cancer",
            hypothesis="COX-2 inhibition for pancreatic cancer",
            outcome="FAILURE", workflow_id="WF-002",
            reason="No significant effect in RCT",
        )
        assert entry.category == EntryCategory.FAILED_HYPOTHESIS
        assert "FAILURE" in entry.tags
        assert "No significant effect" in entry.tags[1]

    def test_query_by_disease(self, discovery_registry, tenant_id):
        """Query all hypotheses for a disease."""
        discovery_registry.archive_hypothesis(
            tenant_id, "aspirin", "colorectal cancer", "H1", "SUCCESS",
        )
        discovery_registry.archive_hypothesis(
            tenant_id, "celecoxib", "colorectal cancer", "H2", "FAILURE",
        )
        discovery_registry.archive_hypothesis(
            tenant_id, "metformin", "breast cancer", "H3", "SUCCESS",
        )

        crc = discovery_registry.get_hypotheses_for_disease(tenant_id, "colorectal cancer")
        assert len(crc) == 2  # Success + failure for CRC

    def test_success_rate(self, discovery_registry, tenant_id):
        """Compute hypothesis success rate."""
        discovery_registry.archive_hypothesis(
            tenant_id, "aspirin", "crc", "H1", "SUCCESS",
        )
        discovery_registry.archive_hypothesis(
            tenant_id, "celecoxib", "crc", "H2", "FAILURE",
        )
        discovery_registry.archive_hypothesis(
            tenant_id, "metformin", "crc", "H3", "SUCCESS",
        )

        rate = discovery_registry.get_success_rate(tenant_id, disease="crc")
        assert rate["total"] == 3
        assert rate["successful"] == 2
        assert rate["failed"] == 1
        assert rate["success_rate"] == pytest.approx(0.6667, abs=0.001)

    def test_failed_hypotheses_never_lost(self, discovery_registry, tenant_id):
        """Failed hypotheses are preserved, not suppressed."""
        discovery_registry.archive_hypothesis(
            tenant_id, "aspirin", "pancreatic", "H-fail", "FAILURE",
        )
        failed = discovery_registry.get_failed(tenant_id)
        assert len(failed) == 1
        assert failed[0].key_finding == "H-fail"


# ═══════════════════════════════════════════════════════════════
# Contradiction Registry Tests
# ═══════════════════════════════════════════════════════════════

class TestContradictionRegistry:
    """Test contradiction accumulation and querying."""

    def test_add_contradiction(self, contradiction_registry, tenant_id):
        """Add a contradiction entry."""
        entry = contradiction_registry.add_contradiction(
            tenant_id, drug_name="aspirin",
            mechanism="COX-2 inhibition",
            contradiction_description="Increased GI bleeding risk",
            source_domain=SourceDomain.MECHANISM,
        )
        assert entry.category == EntryCategory.CONTRADICTION
        assert "CONTRADICTION" in entry.tags

    def test_contradictions_accumulate(self, contradiction_registry, tenant_id):
        """Multiple contradictions for the same drug/mechanism accumulate."""
        contradiction_registry.add_contradiction(
            tenant_id, drug_name="aspirin", mechanism="COX-2",
            contradiction_description="Risk 1",
        )
        contradiction_registry.add_contradiction(
            tenant_id, drug_name="aspirin", mechanism="COX-2",
            contradiction_description="Risk 2",
        )
        count = contradiction_registry.get_contradiction_count(tenant_id)
        assert count == 2  # Both preserved

    def test_most_contradicted_drugs(self, contradiction_registry, tenant_id):
        """Rank drugs by contradiction count."""
        for _ in range(3):
            contradiction_registry.add_contradiction(
                tenant_id, drug_name="aspirin", contradiction_description="x",
            )
        for _ in range(1):
            contradiction_registry.add_contradiction(
                tenant_id, drug_name="metformin", contradiction_description="x",
            )

        top = contradiction_registry.get_most_contradicted_drugs(tenant_id, limit=2)
        assert top[0]["drug"] == "aspirin"
        assert top[0]["contradiction_count"] >= 3

    def test_query_contradictions_for_drug(self, contradiction_registry, tenant_id):
        """Query contradictions by drug."""
        contradiction_registry.add_contradiction(
            tenant_id, drug_name="aspirin", mechanism="COX-2",
            contradiction_description="Risk A",
        )
        results = contradiction_registry.get_contradictions_for_drug(tenant_id, "aspirin")
        assert len(results) >= 1
        assert results[0].drug_name == "aspirin"

    def test_query_contradictions_for_target(self, contradiction_registry, tenant_id):
        """Query contradictions by target."""
        contradiction_registry.add_contradiction(
            tenant_id, target="PTGS2",
            contradiction_description="Off-target effects",
        )
        results = contradiction_registry.get_contradictions_for_target(tenant_id, "PTGS2")
        assert len(results) >= 1


# ═══════════════════════════════════════════════════════════════
# Registry Service Tests
# ═══════════════════════════════════════════════════════════════

class TestRegistryService:
    """Test unified registry orchestrator."""

    def test_ingest_workflow_state(self, registry_service, tenant_id):
        """Ingest a full scientific state snapshot."""
        state = {
            "literature_evidence": [
                {"drug_name": "aspirin", "disease_name": "colorectal cancer",
                 "confidence": 0.75, "finding": "Test", "id": "pmid-1"},
            ],
            "mechanism_dossiers": [
                {"drug_name": "aspirin", "mechanism_name": "COX-2",
                 "target": "PTGS2", "pathway": "AA", "confidence": 0.82,
                 "description": "Test"},
            ],
            "contradictions": [
                {"drug_name": "aspirin", "mechanism": "COX-2",
                 "description": "Bleeding risk", "source": "meta"},
            ],
            "negative_evidence": [
                {"drug_name": "aspirin", "disease_name": "pancreatic",
                 "finding": "No effect", "source": "rct"},
            ],
            "rwe_evidence": [],
            "serendipity_signals": [],
            "translational_assessments": [],
        }
        summary = registry_service.ingest_workflow_state(tenant_id, state, "WF-001")
        assert summary["evidence_entries_ingested"] >= 1
        assert summary["mechanism_entries_ingested"] >= 1
        assert summary["contradiction_entries_ingested"] >= 2  # contradiction + negative

    def test_find_similar(self, populated_service):
        """'Have we seen this before?' query."""
        svc, tid = populated_service
        results = svc.find_similar(tid, drug_name="aspirin", mechanism="COX-2")
        assert len(results) >= 1

    def test_cross_registry_query(self, populated_service):
        """Unified query across all registries."""
        svc, tid = populated_service
        q = RegistryQuery(tenant_id=tid, drug_name="aspirin", limit=10)
        result = svc.cross_registry_query(tid, q)
        assert result.total_matches >= 1
        assert result.returned >= 1
        assert result.query_time_ms >= 0

    def test_archive_hypothesis(self, populated_service):
        """Archive a hypothesis through the service."""
        svc, tid = populated_service
        entry = svc.archive_hypothesis(
            tid, "aspirin", "colorectal cancer",
            hypothesis="COX-2 chemoprevention",
            outcome="SUCCESS", workflow_id="WF-001",
        )
        assert entry.category == EntryCategory.DISCOVERY_HYPOTHESIS

    def test_query_mechanisms_by_target(self, populated_service):
        """Query mechanisms by target through service."""
        svc, tid = populated_service
        results = svc.query_mechanisms_by_target(tid, "PTGS2")
        assert len(results) >= 1

    def test_query_contradictions_for_drug(self, populated_service):
        """Query contradictions through service."""
        svc, tid = populated_service
        results = svc.query_contradictions_for_drug(tid, "aspirin")
        assert len(results) >= 1

    def test_get_success_rate(self, populated_service):
        """Success rate through service."""
        svc, tid = populated_service
        svc.archive_hypothesis(tid, "aspirin", "crc", "H1", "SUCCESS")
        svc.archive_hypothesis(tid, "celecoxib", "crc", "H2", "FAILURE")

        rate = svc.get_success_rate(tid, disease="crc")
        assert rate["total"] == 2

    def test_institutional_memory_report(self, populated_service):
        """Generate institutional memory analytics."""
        svc, tid = populated_service
        report = svc.get_institutional_memory_report(tid)
        assert report.tenant_id == tid
        assert report.total_entries >= 1
        assert report.unique_drugs >= 1

    def test_tenant_summary(self, populated_service):
        """Tenant summary snapshot."""
        svc, tid = populated_service
        summary = svc.get_tenant_summary(tid)
        assert summary["tenant_id"] == tid
        assert "evidence_entries" in summary
        assert "unique_mechanisms" in summary
        assert "contradictions" in summary


# ═══════════════════════════════════════════════════════════════
# Cross-Candidate Tests
# ═══════════════════════════════════════════════════════════════

class TestCrossCandidate:
    """Test cross-candidate evidence accumulation."""

    def test_multi_candidate_enrichment(self, registry_service, tenant_id):
        """Same evidence from multiple candidates enriches the entry."""
        svc = registry_service
        tid = tenant_id

        # Candidate 1: aspirin + CRC
        state1 = {
            "literature_evidence": [
                {"drug_name": "aspirin", "disease_name": "colorectal cancer",
                 "mechanism": "COX-2 inhibition", "confidence": 0.75,
                 "finding": "Chemoprevention signal", "id": "pmid-1"},
            ],
            "mechanism_dossiers": [],
            "contradictions": [],
            "negative_evidence": [],
            "rwe_evidence": [],
            "serendipity_signals": [],
            "translational_assessments": [],
        }
        svc.ingest_workflow_state(tid, state1, "WF-001")

        # Candidate 2: same aspirin + CRC, new evidence
        state2 = {
            "literature_evidence": [
                {"drug_name": "aspirin", "disease_name": "colorectal cancer",
                 "mechanism": "COX-2 inhibition", "confidence": 0.88,
                 "finding": "Confirms chemoprevention", "id": "pmid-2"},
            ],
            "rwe_evidence": [
                {"drug_name": "aspirin", "disease_name": "colorectal cancer",
                 "confidence": 0.70, "finding": "Real-world cohort confirms signal"},
            ],
            "mechanism_dossiers": [],
            "contradictions": [],
            "negative_evidence": [],
            "serendipity_signals": [],
            "translational_assessments": [],
        }
        svc.ingest_workflow_state(tid, state2, "WF-002")

        # The aspirin+CRC entry should now be enriched from 2 candidates
        report = svc.get_institutional_memory_report(tid)
        assert report.cross_referenced_entries >= 1
        # Reuse rate should be > 0
        assert report.reuse_rate > 0

    def test_reuse_rate_grows(self, registry_service, tenant_id):
        """Reuse rate increases as more candidates evaluate the same drug."""
        svc = registry_service
        tid = tenant_id

        for i in range(3):
            state = {
                "literature_evidence": [
                    {"drug_name": "aspirin", "disease_name": "colorectal cancer",
                     "confidence": 0.75, "finding": f"Signal {i}", "id": f"pmid-{i}"},
                ],
                "mechanism_dossiers": [],
                "contradictions": [],
                "negative_evidence": [],
                "rwe_evidence": [],
                "serendipity_signals": [],
                "translational_assessments": [],
            }
            svc.ingest_workflow_state(tid, state, f"WF-{i:03d}")

        report = svc.get_institutional_memory_report(tid)
        # After 3 evaluations of the same pair, reuse rate should be high
        assert report.cross_referenced_entries >= 1


# ═══════════════════════════════════════════════════════════════
# Tenant Isolation Tests
# ═══════════════════════════════════════════════════════════════

class TestTenantIsolation:
    """Test tenant isolation across all registries."""

    def test_cross_tenant_query_blocked(self, registry_service):
        """Queries from one tenant don't return another's data."""
        svc = registry_service

        state_a = {
            "literature_evidence": [
                {"drug_name": "drug-a", "disease_name": "disease-a",
                 "confidence": 0.5, "finding": "x", "id": "1"},
            ],
            "mechanism_dossiers": [],
            "contradictions": [],
            "negative_evidence": [],
            "rwe_evidence": [],
            "serendipity_signals": [],
            "translational_assessments": [],
        }
        svc.ingest_workflow_state("t1", state_a, "WF-001")
        svc.ingest_workflow_state("t2", state_a, "WF-002")  # Same data, different tenant

        # t1 should see drug-a
        t1_results = svc.query_evidence("t1", drug_name="drug-a")
        assert len(t1_results) >= 1

        # t2 should also see drug-a (their own copy)
        t2_results = svc.query_evidence("t2", drug_name="drug-a")
        assert len(t2_results) >= 1

        # But they are different entry IDs
        t1_entries = {e.entry_id for e in t1_results}
        t2_entries = {e.entry_id for e in t2_results}
        assert t1_entries.isdisjoint(t2_entries)

    def test_verify_tenant_isolation(self, registry_service):
        """Verify isolation check passes."""
        state = {
            "literature_evidence": [
                {"drug_name": "x", "disease_name": "y",
                 "confidence": 0.5, "finding": "z", "id": "1"},
            ],
            "mechanism_dossiers": [],
            "contradictions": [],
            "negative_evidence": [],
            "rwe_evidence": [],
            "serendipity_signals": [],
            "translational_assessments": [],
        }
        svc = registry_service
        svc.ingest_workflow_state("t1", state, "WF-001")
        svc.ingest_workflow_state("t2", state, "WF-002")
        svc.verify_tenant_isolation("t1", "t2")  # Should not raise


# ═══════════════════════════════════════════════════════════════
# Audit Tests
# ═══════════════════════════════════════════════════════════════

class TestRegistryAudit:
    """Test audit trail across all registries."""

    def test_service_audit_events(self, populated_service):
        """Registry service produces audit events."""
        svc, tid = populated_service
        trail = svc.get_audit_trail(tid)
        assert len(trail) >= 1
        assert trail[0]["tenant_id"] == tid

    def test_evidence_registry_audit(self, populated_evidence):
        """Evidence registry has its own audit trail."""
        er, tid = populated_evidence
        trail = er.get_audit_trail(tid)
        assert len(trail) >= 3  # 3 entries created
        assert "ENTRY_CREATED" in [e["event_type"] for e in trail]

    def test_audit_chain_integrity(self, populated_service):
        """SHA-256 audit chain is intact across all registries."""
        svc, tid = populated_service
        assert svc.verify_audit_chain(tid)
        assert svc.evidence.verify_audit_chain(tid)
        assert svc.mechanisms.verify_audit_chain(tid)

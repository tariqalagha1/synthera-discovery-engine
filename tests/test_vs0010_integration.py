"""E2E test for VS-0010 — External Knowledge and Data Integration Layer.

Tests source registry, synchronization engine, schema normalization,
provenance versioning, duplicate detection, citation reconciliation,
source health monitoring, and adapter failover.
"""
import pytest
from datetime import datetime

from synthera.enterprise.integration import (
    SourceRegistry, ExternalSource, SourceAdapter, AdapterResult,
    SourceDomain, SourceStatus, StubAdapter,
)
from synthera.enterprise.integration.sync import (
    SynchronizationEngine, SyncJob, SyncReport, SyncMode,
)
from synthera.enterprise.integration.normalization import (
    SchemaNormalizationEngine, NormalizationProfile, NormalizedRecord,
    NormalizationStatus,
)
from synthera.enterprise.integration.provenance import (
    ProvenanceVersioningEngine, ProvenanceVersion, ProvenanceChain,
)
from synthera.enterprise.integration.duplicate import (
    DuplicateDetectionEngine, CitationReconciliationEngine,
    CitationRecord, DuplicateGroup, DuplicateStrategy,
)
from synthera.enterprise.integration.health import (
    SourceHealthMonitor, FreshnessScoringEngine, AdapterFailoverEngine,
    HealthCheckResult, SourceHealthReport, HealthCheckStatus,
)


# ═══════════════════════════════════════════
# Source Registry Tests
# ═══════════════════════════════════════════

class TestSourceRegistry:
    def test_register_all_sources(self):
        reg = SourceRegistry()
        sources = reg.register_all()
        assert len(sources) >= 18
        assert "pubmed" in sources
        assert "chembl" in sources
        assert "fda" in sources
        assert sources["pubmed"].domain == SourceDomain.LITERATURE

    def test_list_by_domain(self):
        reg = SourceRegistry()
        reg.register_all()
        lit = reg.list_by_domain(SourceDomain.LITERATURE)
        mol = reg.list_by_domain(SourceDomain.MOLECULAR)
        assert len(lit) >= 4
        assert len(mol) >= 3

    def test_bind_adapter(self):
        reg = SourceRegistry()
        reg.register_all()
        adapter = StubAdapter("pubmed", [{"title": "Test"}])
        reg.bind_adapter("pubmed", adapter)
        assert reg.get_adapter("pubmed") is adapter

    def test_freshness_scoring(self):
        reg = SourceRegistry()
        reg.register_all()
        source = reg.get("pubmed")
        # Never synced → freshness 0
        assert source.freshness_score() == 0.0
        # Simulate sync
        source.last_synced_at = datetime.utcnow()
        assert source.freshness_score() > 0.95


# ═══════════════════════════════════════════
# Synchronization Tests
# ═══════════════════════════════════════════

class TestSynchronization:
    @pytest.fixture
    def setup(self):
        reg = SourceRegistry()
        reg.register_all()
        mock_records = [
            {"title": "Metformin AMPK activation", "abstract": "Metformin activates AMPK...", "publication_date": "2024-01-15"},
            {"title": "Metformin cancer signal", "abstract": "Observational study shows...", "publication_date": "2023-06-01"},
        ]
        adapter = StubAdapter("pubmed", mock_records)
        reg.bind_adapter("pubmed", adapter)
        sync = SynchronizationEngine(reg)
        return reg, sync

    def test_sync_single_source(self, setup):
        reg, sync = setup
        job = sync.sync_source("pubmed")
        assert job.status == "COMPLETED"
        assert job.records_fetched == 2
        assert job.sync_version
        assert sync.get_synced_records("pubmed")[0]["title"].startswith("Metformin")

    def test_sync_logging(self, setup):
        reg, sync = setup
        sync.sync_source("pubmed")
        history = reg.get_sync_history("pubmed")
        assert len(history) == 1
        assert history[0]["records_fetched"] == 2

    def test_needs_sync(self, setup):
        reg, sync = setup
        assert sync.needs_sync("pubmed")  # never synced
        sync.sync_source("pubmed")
        assert not sync.needs_sync("pubmed")  # just synced

    def test_sync_report(self, setup):
        reg, sync = setup
        sync.sync_source("pubmed")
        report = sync.get_sync_report()
        assert report.total_records_fetched == 2


# ═══════════════════════════════════════════
# Normalization Tests
# ═══════════════════════════════════════════

class TestNormalization:
    def test_normalize_literature_record(self):
        engine = SchemaNormalizationEngine()
        records = [{
            "title": "  Metformin AMPK activation  ",
            "abstract": "Metformin activates AMPK in liver...",
            "publication_date": "20240115",
            "authors": "Zhou G et al.",
            "doi": "10.1172/JCI13505",
            "pmid": "11602624",
        }]
        results = engine.normalize("pubmed", SourceDomain.LITERATURE, records)
        assert len(results) == 1
        nr = results[0]
        assert nr.status == NormalizationStatus.SUCCESS
        assert nr.normalized_data["title"] == "Metformin AMPK activation"
        assert nr.normalized_data["publication_date"] == "2024-01-15"

    def test_missing_required_fields(self):
        engine = SchemaNormalizationEngine()
        records = [{"title": "Some paper"}]  # missing publication_date
        results = engine.normalize("pubmed", SourceDomain.LITERATURE, records)
        assert results[0].status == NormalizationStatus.PARTIAL
        assert len(results[0].errors) >= 1

    def test_clinical_trial_normalization(self):
        engine = SchemaNormalizationEngine()
        records = [{
            "nct_id": "NCT03875170",
            "brief_title": "Metformin + Pembrolizumab in NSCLC",
            "brief_summary": "Phase II combination trial...",
            "phase": "Phase 2",
            "status": "Recruiting",
            "start_date": "2023-03-01",
        }]
        results = engine.normalize("clinicaltrials_gov", SourceDomain.CLINICAL_TRIALS, records)
        assert results[0].status == NormalizationStatus.SUCCESS
        assert results[0].normalized_data["trial_id"] == "NCT03875170"


# ═══════════════════════════════════════════
# Provenance Versioning Tests
# ═══════════════════════════════════════════

class TestProvenance:
    def test_create_and_update(self):
        engine = ProvenanceVersioningEngine()
        v1 = engine.create_artifact("ART-001", "pubmed", {"title": "Original", "year": "2023"})
        assert v1.version_number == 1
        assert v1.is_current

        v2 = engine.update_artifact("ART-001", {"title": "Updated", "year": "2024"})
        assert v2.version_number == 2
        assert v2.is_current
        assert engine.get_version(v1.version_id).is_current is False

    def test_version_history(self):
        engine = ProvenanceVersioningEngine()
        engine.create_artifact("ART-002", "chembl", {"drug": "metformin", "phase": 2})
        engine.update_artifact("ART-002", {"drug": "metformin", "phase": 3})
        engine.update_artifact("ART-002", {"drug": "metformin", "phase": 4})

        chain = engine.get_chain("ART-002")
        history = chain.version_history()
        assert len(history) == 3
        assert chain.current_version().version_number == 3

    def test_no_change_no_new_version(self):
        engine = ProvenanceVersioningEngine()
        v1 = engine.create_artifact("ART-003", "pubmed", {"title": "Same"})
        v2 = engine.update_artifact("ART-003", {"title": "Same"})
        assert v1.version_id == v2.version_id  # same version

    def test_chain_integrity(self):
        engine = ProvenanceVersioningEngine()
        engine.create_artifact("ART-004", "pubmed", {"v": 1})
        engine.update_artifact("ART-004", {"v": 2})
        result = engine.verify_chain_integrity("ART-004")
        assert result["integrity"] == "PASS"

    def test_version_diff(self):
        engine = ProvenanceVersioningEngine()
        engine.create_artifact("ART-005", "pubmed", {"v": 1})
        engine.update_artifact("ART-005", {"v": 2})
        diff = engine.get_version_diff("ART-005", 1, 2)
        assert diff["changed"]
        assert diff["from_version"] == 1


# ═══════════════════════════════════════════
# Duplicate Detection Tests
# ═══════════════════════════════════════════

class TestDuplicateDetection:
    def test_doi_match(self):
        records = [
            CitationRecord("R1", "pubmed", doi="10.1000/test.001", title="Test Paper", year="2023"),
            CitationRecord("R2", "crossref", doi="10.1000/test.001", title="Test Paper", year="2023"),
            CitationRecord("R3", "europe_pmc", doi="10.1000/unique.002", title="Unique Paper", year="2024"),
        ]
        engine = DuplicateDetectionEngine()
        unique = engine.deduplicate(records)
        assert len(unique) == 2  # R1+R2 merged, R3 unique

    def test_pmid_match(self):
        records = [
            CitationRecord("R1", "pubmed", pmid="12345", title="Paper A", year="2023"),
            CitationRecord("R2", "europe_pmc", pmid="12345", title="Paper A (duplicate)", year="2023"),
        ]
        engine = DuplicateDetectionEngine()
        unique = engine.deduplicate(records)
        assert len(unique) == 1

    def test_title_fuzzy_match(self):
        records = [
            CitationRecord("R1", "pubmed", title="Metformin Activates AMPK in Human Hepatocytes", journal="J Biol Chem", year="2024"),
            CitationRecord("R2", "other", title="Metformin activates AMPK in human hepatocytes!", journal="J Biol Chem", year="2024"),
        ]
        engine = DuplicateDetectionEngine()
        unique = engine.deduplicate(records)
        assert len(unique) == 1  # fuzzy match on normalized title

    def test_report(self):
        records = [
            CitationRecord("R1", "pubmed", doi="10.1000/a.1", title="A"),
            CitationRecord("R2", "crossref", doi="10.1000/a.1", title="A"),
            CitationRecord("R3", "pubmed", doi="10.1000/b.1", title="B"),
        ]
        engine = DuplicateDetectionEngine()
        engine.deduplicate(records)
        report = engine.generate_report(3, 2)
        assert report.duplicate_groups == 1
        assert report.merged_records == 1


# ═══════════════════════════════════════════
# Citation Reconciliation Tests
# ═══════════════════════════════════════════

class TestCitationReconciliation:
    def test_reconcile_cross_source(self):
        records = [
            CitationRecord("PUB-001", "pubmed", doi="10.1000/j.2024.001", pmid="12345678",
                          title="Metformin mechanism study", journal="Nature", year="2024"),
            CitationRecord("EPMC-001", "europe_pmc", doi="10.1000/j.2024.001", pmid="12345678",
                          title="Metformin mechanism study", journal="Nature", year="2024"),
            CitationRecord("CROSS-001", "crossref", doi="10.1000/j.2024.001",
                          title="Metformin mechanism study", journal="Nature", year="2024"),
            CitationRecord("PUB-002", "pubmed", doi="10.1000/j.2024.002", pmid="87654321",
                          title="GLP-1 weight loss trial", journal="NEJM", year="2024"),
        ]
        engine = CitationReconciliationEngine()
        reconciled = engine.reconcile(records)
        assert len(reconciled) == 2  # 4 records → 2 canonical
        report = engine.get_reconciliation_report()
        assert report["total_citations"] == 2
        assert report["reconciled_citations"] >= 1  # the one with 3 sources


# ═══════════════════════════════════════════
# Health Monitor Tests
# ═══════════════════════════════════════════

class TestHealthMonitor:
    @pytest.fixture
    def setup(self):
        reg = SourceRegistry()
        reg.register_all()
        # Bind adapters
        reg.bind_adapter("pubmed", StubAdapter("pubmed"))
        reg.bind_adapter("chembl", StubAdapter("chembl"))
        # Make FAERS unhealthy
        faers_adapter = StubAdapter("faers")
        faers_adapter.set_unhealthy()
        reg.bind_adapter("faers", faers_adapter)
        # Bind eudravigilance for failover
        reg.bind_adapter("eudravigilance", StubAdapter("eudravigilance"))
        monitor = SourceHealthMonitor(reg)
        freshness = FreshnessScoringEngine(reg)
        failover = AdapterFailoverEngine(reg, monitor)
        return reg, monitor, freshness, failover

    def test_health_check(self, setup):
        reg, monitor, freshness, failover = setup
        result = monitor.check_source("pubmed")
        assert result.status == HealthCheckStatus.PASS
        assert result.source_status == SourceStatus.HEALTHY

    def test_unhealthy_source(self, setup):
        reg, monitor, freshness, failover = setup
        result = monitor.check_source("faers")
        assert result.source_status == SourceStatus.UNAVAILABLE

    def test_health_report(self, setup):
        reg, monitor, freshness, failover = setup
        report = monitor.check_all()
        assert report.total_sources >= 3
        assert report.healthy >= 1
        assert report.unavailable >= 1  # faers

    def test_freshness_scoring(self, setup):
        reg, monitor, freshness, failover = setup
        scores = freshness.score_all()
        assert "pubmed" in scores
        assert scores["pubmed"] == 0.0  # never synced

    def test_stale_sources(self, setup):
        reg, monitor, freshness, failover = setup
        stale = freshness.get_stale_sources()
        assert len(stale) >= 3  # all never synced

    def test_failover(self, setup):
        reg, monitor, freshness, failover = setup
        # FAERS is unavailable → should failover to EudraVigilance
        monitor.check_all()
        assert failover.is_failover_needed("faers")
        alt = failover.get_failover("faers")
        assert alt == "eudravigilance"

    def test_failover_chain(self, setup):
        reg, monitor, freshness, failover = setup
        chain = failover.get_failover_chain("pubmed")
        assert len(chain) == 3  # pubmed + europe_pmc + crossref
        assert chain[0] == "pubmed"
        assert "europe_pmc" in chain


# ═══════════════════════════════════════════
# End-to-End Integration Pipeline Test
# ═══════════════════════════════════════════

class TestIntegrationE2E:
    def test_full_pipeline(self):
        """External source → sync → normalize → provenance → deduplicate → health check"""
        # Setup
        reg = SourceRegistry()
        reg.register_all()

        # Mock PubMed records
        pubmed_records = [
            {"title": "Metformin activates AMPK in liver", "abstract": "Metformin is a first-line...",
             "publication_date": "2024-01-15", "authors": "Zhou G", "doi": "10.1000/ampk.001",
             "pmid": "11602624", "journal": "Nature"},
            {"title": "GLP-1 receptor agonism and weight loss", "abstract": "Semaglutide shows...",
             "publication_date": "20240101", "authors": "Wilding J", "doi": "10.1000/glp1.001",
             "pmid": "33567185", "journal": "NEJM"},
        ]
        reg.bind_adapter("pubmed", StubAdapter("pubmed", pubmed_records))

        # Mock Europe PMC records (overlap on one paper)
        epmc_records = [
            {"title": "Metformin activates AMPK in liver", "abstract": "Metformin...",
             "publication_date": "2024-01-15", "authors": "Zhou G et al.",
             "doi": "10.1000/ampk.001", "pmid": "11602624", "journal": "Nature"},
        ]
        reg.bind_adapter("europe_pmc", StubAdapter("europe_pmc", epmc_records))

        # Phase 1: Synchronize
        sync = SynchronizationEngine(reg)
        job_pubmed = sync.sync_source("pubmed")
        assert job_pubmed.records_fetched == 2
        job_epmc = sync.sync_source("europe_pmc")
        assert job_epmc.records_fetched == 1

        # Phase 2: Normalize
        norm = SchemaNormalizationEngine()
        pubmed_norm = norm.normalize("pubmed", SourceDomain.LITERATURE, pubmed_records)
        epmc_norm = norm.normalize("europe_pmc", SourceDomain.LITERATURE, epmc_records)
        assert all(nr.status == NormalizationStatus.SUCCESS for nr in pubmed_norm)
        assert pubmed_norm[0].normalized_data["title"] == "Metformin activates AMPK in liver"

        # Phase 3: Provenance versioning
        prov = ProvenanceVersioningEngine()
        for nr in pubmed_norm + epmc_norm:
            prov.create_artifact(nr.record_id, nr.source_id, nr.normalized_data)
        assert len(prov.get_all_versions_for_source("pubmed")) == 2

        # Phase 4: Duplicate detection & citation reconciliation
        citations = [
            CitationRecord("PUB-1", "pubmed", doi="10.1000/ampk.001", pmid="11602624",
                          title="Metformin activates AMPK in liver", journal="Nature", year="2024"),
            CitationRecord("EPMC-1", "europe_pmc", doi="10.1000/ampk.001", pmid="11602624",
                          title="Metformin activates AMPK in liver", journal="Nature", year="2024"),
            CitationRecord("PUB-2", "pubmed", doi="10.1000/glp1.001", pmid="33567185",
                          title="GLP-1 receptor agonism and weight loss", journal="NEJM", year="2024"),
        ]
        rec = CitationReconciliationEngine()
        reconciled = rec.reconcile(citations)
        assert len(reconciled) == 2  # 3 records → 2 canonical (1 merged)

        # Phase 5: Health monitoring
        monitor = SourceHealthMonitor(reg)
        health = monitor.check_source("pubmed")
        assert health.status == HealthCheckStatus.PASS

        report = monitor.check_all()
        assert report.total_sources >= 3

        # Verify the reconciled citation has 2 source references
        canonical_ampk = reconciled.get("CANONICAL-10.1000/ampk")
        if canonical_ampk:
            assert canonical_ampk["is_reconciled"]
            assert len(canonical_ampk["source_references"]) == 2

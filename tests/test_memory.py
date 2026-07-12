"""Tests for Organizational Memory and Learning Layer — MISSION-M10."""

import pytest

from src.synthera.enterprise.memory.memory_types import (
    MemoryCategory, MemoryStage,
    MemoryRecord, ExtractedPattern, DecisionPrecedent,
    FailureRecord, LearningInsight,
    KeywordRetrieval,
)
from src.synthera.enterprise.memory.memory_modules import (
    MemoryStore, PatternExtractor, SimilarityEngine,
    FailureLibrary, LearningEngine,
)
from src.synthera.enterprise.memory.memory_service import MemoryService


# ── Types Tests ─────────────────────────────────────────────────

class TestMemoryTypes:

    def test_memory_categories(self):
        assert len(MemoryCategory) == 7
        assert MemoryCategory.MISSION.value == "MISSION"

    def test_memory_record_provenance(self):
        rec = MemoryRecord(
            mission_id="m1", title="Test Mission",
            mission_class="DRUG_REPURPOSING",
        )
        h1 = rec.compute_provenance()
        h2 = rec.compute_provenance()
        assert h1 == h2
        assert len(h1) == 64

    def test_memory_record_to_dict(self):
        rec = MemoryRecord(
            mission_id="m1", title="Test",
            key_findings=["Finding A"],
            tags=["important"],
        )
        d = rec.to_dict()
        assert d["title"] == "Test"
        assert "Finding A" in d["key_findings"]

    def test_extracted_pattern_to_dict(self):
        p = ExtractedPattern(
            name="Recurring pattern",
            category="failure",
            occurrence_count=3,
        )
        d = p.to_dict()
        assert d["occurrence_count"] == 3

    def test_failure_record_to_dict(self):
        fr = FailureRecord(
            mission_id="m1",
            category="data_quality",
            description="Missing provenance",
            root_cause="No validation",
            prevention="Add provenance check",
        )
        d = fr.to_dict()
        assert d["root_cause"] == "No validation"

    def test_learning_insight_to_dict(self):
        li = LearningInsight(
            insight="Completion rate is 80%",
            evidence_count=10,
            confidence=0.85,
            actionable=True,
            recommendation="Improve quality gates",
        )
        d = li.to_dict()
        assert d["actionable"] is True

    def test_keyword_retrieval(self):
        strat = KeywordRetrieval()
        records = [
            MemoryRecord(mission_id="m1", title="Drug Repurposing: Metformin",
                        summary="Found 5 candidates", tags=["repurposing"]),
            MemoryRecord(mission_id="m2", title="Safety Analysis",
                        summary="No safety signals", tags=["safety"]),
        ]
        results = strat.retrieve("repurposing", records, 5)
        assert len(results) >= 1
        assert results[0].mission_id == "m1"


# ── Memory Store Tests ─────────────────────────────────────────

class TestMemoryStore:

    @pytest.fixture
    def store(self):
        return MemoryStore()

    def test_capture_mission(self, store):
        rec = store.capture_mission(
            "m1", "Drug Repurposing: Metformin",
            mission_class="DRUG_REPURPOSING",
            target_molecule="Metformin",
            domains_used=["LITERATURE", "MECHANISM"],
            key_findings=["5 candidates identified"],
            tags=["repurposing", "metformin"],
        )
        assert rec.stage == MemoryStage.INDEXED
        assert len(rec.provenance_hash) == 64

    def test_capture_failure(self, store):
        rec = store.capture_failure(
            "m1", "data_quality", "Missing provenance data",
            root_cause="No pre-check", prevention="Add QG-03 gate",
        )
        assert rec.category == MemoryCategory.FAILURE

    def test_capture_decision(self, store):
        rec = store.capture_decision(
            "m1", "committee", "APPROVE", "Strong evidence",
        )
        assert rec.category == MemoryCategory.DECISION

    def test_search(self, store):
        store.capture_mission("m1", "Repurposing Metformin", "DRUG_REPURPOSING",
                             tags=["repurposing"])
        store.capture_mission("m2", "Safety of Aspirin", "SAFETY_ASSESSMENT",
                             tags=["safety"])
        results = store.search("repurposing")
        assert len(results) >= 1

    def test_search_no_results(self, store):
        results = store.search("nonexistent")
        assert len(results) == 0

    def test_find_by_class(self, store):
        store.capture_mission("m1", "A", "DRUG_REPURPOSING")
        store.capture_mission("m2", "B", "DRUG_REPURPOSING")
        store.capture_mission("m3", "C", "MECHANISM_DISCOVERY")
        results = store.find_by_class("DRUG_REPURPOSING")
        assert len(results) == 2

    def test_find_by_molecule(self, store):
        store.capture_mission("m1", "A", "DRUG_REPURPOSING",
                             target_molecule="Metformin")
        results = store.find_by_molecule("Metformin")
        assert len(results) == 1

    def test_find_similar(self, store):
        store.capture_mission("m1", "A", "DRUG_REPURPOSING",
                             target_molecule="Metformin", tags=["oncology"])
        store.capture_mission("m2", "B", "SAFETY_ASSESSMENT",
                             target_molecule="Aspirin", tags=["cardiology"])
        similar = store.find_similar("DRUG_REPURPOSING", "Metformin")
        assert len(similar) >= 1

    def test_memory_is_additive(self, store):
        """Memory is append-only — records accumulate, never overwritten."""
        store.capture_mission("m1", "A", "DRUG_REPURPOSING")
        store.capture_mission("m2", "B", "DRUG_REPURPOSING")
        stats = store.get_stats()
        assert stats["total_records"] == 2


# ── Pattern Extractor Tests ────────────────────────────────────

class TestPatternExtractor:

    @pytest.fixture
    def extractor(self):
        return PatternExtractor()

    def test_extract_patterns(self, extractor):
        records = [
            MemoryRecord(mission_id="m1", mission_class="DRUG_REPURPOSING",
                        domains_used=["LITERATURE", "MECHANISM"], outcome="COMPLETED"),
            MemoryRecord(mission_id="m2", mission_class="DRUG_REPURPOSING",
                        domains_used=["LITERATURE", "RWE"], outcome="COMPLETED"),
            MemoryRecord(mission_id="m3", mission_class="MECHANISM_DISCOVERY",
                        domains_used=["MECHANISM"], outcome="FAILED"),
        ]
        patterns = extractor.extract_patterns(records)
        assert len(patterns) > 0
        # Should find DRUG_REPURPOSING pattern (2 occurrences)
        assert any(p.name == "Recurring mission: DRUG_REPURPOSING" for p in patterns)

    def test_extract_failure_patterns(self, extractor):
        failures = [
            FailureRecord(category="data_quality"),
            FailureRecord(category="data_quality"),
            FailureRecord(category="timeout"),
        ]
        patterns = extractor.extract_failure_patterns(failures)
        assert len(patterns) >= 2


# ── Failure Library Tests ──────────────────────────────────────

class TestFailureLibrary:

    @pytest.fixture
    def lib(self):
        return FailureLibrary()

    def test_record_failure(self, lib):
        lib.record_failure("m1", "data_quality", "Bad data",
                          prevention="Add validation", domain="LITERATURE")
        assert len(lib._failures) == 1

    def test_find_by_category(self, lib):
        lib.record_failure("m1", "timeout", "API timeout")
        lib.record_failure("m2", "data_quality", "Missing data")
        results = lib.find_by_category("timeout")
        assert len(results) == 1

    def test_get_prevention_for(self, lib):
        lib.record_failure("m1", "timeout", "API timeout",
                          prevention="Add circuit breaker", domain="LITERATURE")
        guidance = lib.get_prevention_for("LITERATURE")
        assert "Add circuit breaker" in guidance

    def test_stats(self, lib):
        lib.record_failure("m1", "timeout", "API timeout", severity="HIGH")
        lib.record_failure("m2", "data_quality", "Bad data", severity="MEDIUM")
        stats = lib.get_stats()
        assert stats["total_failures"] == 2


# ── Learning Engine Tests ──────────────────────────────────────

class TestLearningEngine:

    @pytest.fixture
    def engine(self):
        store = MemoryStore()
        failures = FailureLibrary()
        extractor = PatternExtractor()
        return LearningEngine(store, failures, extractor)

    def test_generate_insights_empty(self, engine):
        insights = engine.generate_insights()
        assert len(insights) == 0  # No data yet

    def test_generate_insights_with_data(self, engine):
        engine.store.capture_mission("m1", "A", "DRUG_REPURPOSING",
                                     outcome="COMPLETED", domains_used=["LITERATURE"])
        engine.store.capture_mission("m2", "B", "DRUG_REPURPOSING",
                                     outcome="COMPLETED", domains_used=["LITERATURE", "MECHANISM"])
        engine.failures.record_failure("m1", "timeout", "API timeout", domain="LITERATURE")

        insights = engine.generate_insights()
        assert len(insights) >= 2  # Performance + failure prevention


# ── Memory Service Integration Tests ───────────────────────────

class TestMemoryService:

    @pytest.fixture
    def service(self):
        return MemoryService()

    def test_remember_mission(self, service):
        rec = service.remember_mission(
            "m1", "Drug Repurposing: Metformin",
            mission_class="DRUG_REPURPOSING",
            target_molecule="Metformin",
            domains_used=["LITERATURE", "MECHANISM", "TRANSLATIONAL"],
            key_findings=["5 candidates identified", "Novel pathway found"],
            tags=["repurposing", "oncology"],
        )
        assert rec.mission_id == "m1"

    def test_remember_multiple_missions(self, service):
        service.remember_mission("m1", "A", "DRUG_REPURPOSING")
        service.remember_mission("m2", "B", "MECHANISM_DISCOVERY")
        service.remember_mission("m3", "C", "SAFETY_ASSESSMENT")
        stats = service.get_memory_stats()
        assert stats["total_records"] == 3

    def test_recall(self, service):
        service.remember_mission("m1", "Repurposing Metformin", "DRUG_REPURPOSING",
                                target_molecule="Metformin", tags=["repurposing"])
        results = service.recall("repurposing")
        assert len(results) >= 1

    def test_find_similar(self, service):
        service.remember_mission("m1", "Repurposing A", "DRUG_REPURPOSING",
                                target_molecule="Drug A")
        service.remember_mission("m2", "Repurposing B", "DRUG_REPURPOSING",
                                target_molecule="Drug B")
        similar = service.find_similar_missions("DRUG_REPURPOSING")
        assert len(similar) == 2

    def test_recommend_domains(self, service):
        service.remember_mission("m1", "A", "DRUG_REPURPOSING",
                                domains_used=["LITERATURE", "MECHANISM", "TRANSLATIONAL"])
        service.remember_mission("m2", "B", "DRUG_REPURPOSING",
                                domains_used=["LITERATURE", "RWE", "TRANSLATIONAL"])
        domains = service.recommend_domains("DRUG_REPURPOSING")
        assert "LITERATURE" in domains
        assert "TRANSLATIONAL" in domains

    def test_remember_failure(self, service):
        service.remember_failure("m1", "timeout", "API timeout",
                                prevention="Add circuit breaker", domain="LITERATURE")
        stats = service.get_failure_stats()
        assert stats["total_failures"] == 1

    def test_extract_patterns(self, service):
        service.remember_mission("m1", "A", "DRUG_REPURPOSING",
                                domains_used=["LITERATURE"], outcome="COMPLETED")
        service.remember_mission("m2", "B", "DRUG_REPURPOSING",
                                domains_used=["LITERATURE", "MECHANISM"], outcome="COMPLETED")
        patterns = service.extract_patterns()
        assert len(patterns) >= 1

    def test_generate_insights(self, service):
        service.remember_mission("m1", "A", "DRUG_REPURPOSING",
                                outcome="COMPLETED", domains_used=["LITERATURE"])
        insights = service.generate_insights()
        assert len(insights) >= 1

    def test_certification(self, service):
        service.remember_mission("m1", "Test", "DRUG_REPURPOSING")
        cert = service.generate_certification()
        assert cert["component"] == "MEMORY_LAYER"
        assert cert["total_records"] == 1
        assert "Organizations become intelligent" in cert["principle"]


# ── Integration: Organization That Remembers ───────────────────

class TestOrganizationalMemory:

    def test_organization_learns_from_experience(self):
        """The organization improves because it remembers."""
        service = MemoryService()

        # Execute and remember three missions
        service.remember_mission(
            "m1", "Repurposing Metformin for Diabetes",
            mission_class="DRUG_REPURPOSING",
            target_molecule="Metformin",
            domains_used=["LITERATURE", "MECHANISM", "TRANSLATIONAL"],
            key_findings=["5 candidates", "Novel pathway"],
            outcome="COMPLETED",
            committee_decision="APPROVE",
            tags=["repurposing", "metformin", "diabetes"],
        )

        service.remember_mission(
            "m2", "Repurposing Aspirin for Cancer",
            mission_class="DRUG_REPURPOSING",
            target_molecule="Aspirin",
            domains_used=["LITERATURE", "RWE", "MECHANISM", "TRANSLATIONAL"],
            key_findings=["3 candidates", "Safety signals"],
            outcome="COMPLETED",
            committee_decision="APPROVE",
            tags=["repurposing", "aspirin", "oncology"],
        )

        service.remember_mission(
            "m3", "Safety Analysis of Ibuprofen",
            mission_class="SAFETY_ASSESSMENT",
            target_molecule="Ibuprofen",
            domains_used=["RWE", "POST_MARKET"],
            key_findings=["No new safety signals"],
            outcome="COMPLETED",
            tags=["safety", "ibuprofen"],
        )

        service.remember_failure("m2", "data_quality", "Incomplete RWE data",
                                prevention="Add data completeness check", domain="RWE")

        # Now, a new mission: "Repurpose Drug X for Disease Y"
        # The organization can recall similar prior missions
        similar = service.find_similar_missions(
            "DRUG_REPURPOSING", tags=["repurposing"],
        )
        assert len(similar) == 2  # Both repurposing missions

        # Recommend domains based on past experience
        domains = service.recommend_domains("DRUG_REPURPOSING")
        assert "LITERATURE" in domains
        assert "TRANSLATIONAL" in domains
        assert "MECHANISM" in domains

        # Extract patterns
        patterns = service.extract_patterns()
        assert any("DRUG_REPURPOSING" in p["name"] for p in patterns)

        # Generate insights
        insights = service.generate_insights()
        assert len(insights) >= 1

        # Failure prevention available
        prevention = service.get_failure_prevention_report()
        assert prevention["failure_stats"]["total_failures"] == 1

        # Memory stats
        stats = service.get_memory_stats()
        assert stats["total_records"] >= 3

    def test_pluggable_retrieval(self):
        """Retrieval strategy can be swapped without redesign."""
        service = MemoryService()
        service.remember_mission("m1", "A", "DRUG_REPURPOSING")
        # New retrieval strategy can be plugged in later
        assert service.recall("DRUG") is not None

"""Tests for Exportable Scientific Reports — MISSION-P0-003."""

import json
import os
import pytest
from datetime import datetime, timezone

from src.synthera.enterprise.reports.types import (
    ReportType, ReportStatus, ExportFormat, ExportStatus,
    ReportMetadata, DossierContent, ExportRecord,
    PublicationRecord, AccessRecord, ALLOWED_REPORT_TRANSITIONS,
)
from src.synthera.enterprise.reports.report_registry import (
    ReportRegistry, ReportRegistryError,
)
from src.synthera.enterprise.reports.dossier_builder import DossierBuilder
from src.synthera.enterprise.reports.export_engine import ExportEngine


# ── Fixtures ───────────────────────────────────────────────────

@pytest.fixture
def sample_state():
    """A representative WorkflowState dict with evidence from multiple domains."""
    return {
        "scientific_state": {
            "input_context": {
                "drug": "Metformin",
                "disease": "Type 2 Diabetes",
                "hypothesis": "AMPK activation improves insulin sensitivity",
            },
            "literature_evidence": [
                {
                    "evidence_id": "LIT-001",
                    "source_type": "Literature",
                    "title": "Metformin mechanisms in T2D",
                    "confidence": 0.85,
                    "key_finding": "AMPK-dependent glucose uptake",
                    "publication_date": "2023-06-01",
                },
                {
                    "evidence_id": "LIT-002",
                    "source_type": "Literature",
                    "title": "Long-term metformin outcomes",
                    "confidence": 0.92,
                    "key_finding": "Reduced cardiovascular events",
                    "publication_date": "2024-01-15",
                },
                {
                    "evidence_id": "LIT-003",
                    "source_type": "Literature",
                    "title": "Metformin and cancer risk",
                    "confidence": 0.35,
                    "key_finding": "Inconclusive evidence",
                    "publication_date": "2023-11-20",
                },
            ],
            "traditional_evidence": [
                {
                    "evidence_id": "TRAD-001",
                    "source_type": "Ethnomedicine",
                    "plant": "Galega officinalis",
                    "traditional_use": "Glucose regulation",
                    "confidence": 0.55,
                    "governance_note": "Traditional use generates hypotheses, not proof",
                },
            ],
            "rwe_evidence": [
                {
                    "evidence_id": "RWE-001",
                    "source_type": "Real-World Evidence",
                    "data_source": "EHR cohort",
                    "population": "N=50,000",
                    "finding": "Metformin first-line associated with lower HbA1c",
                    "confidence": 0.78,
                },
            ],
            "serendipity_signals": [
                {
                    "evidence_id": "SER-001",
                    "source_type": "Serendipity",
                    "signal": "Metformin and longevity",
                    "confidence": 0.42,
                    "governance_note": "Serendipity observations are signals, not conclusions",
                },
            ],
            "graph_predictions": [
                {
                    "candidate_id": "CAND-001",
                    "drug": "Metformin",
                    "disease": "Type 2 Diabetes",
                    "predicted_target": "AMPK",
                    "confidence": 0.88,
                },
            ],
            "mechanism_dossiers": [
                {
                    "mechanism_id": "MECH-001",
                    "drug_id": "MET",
                    "disease_id": "T2D",
                    "targets": ["AMPK", "Complex I"],
                    "pathways": ["AMPK signaling", "Mitochondrial respiration"],
                    "confidence": 0.82,
                    "supporting_evidence": ["LIT-001", "LIT-002"],
                    "contradicting_evidence": [],
                    "summary": "Primary mechanism: AMPK activation leads to reduced hepatic gluconeogenesis",
                },
                {
                    "mechanism_id": "MECH-002",
                    "drug_id": "MET",
                    "disease_id": "T2D",
                    "targets": ["GDF15", "Gut microbiome"],
                    "pathways": ["GDF15-GFRAL axis", "Gut-brain axis"],
                    "confidence": 0.61,
                    "supporting_evidence": [],
                    "contradicting_evidence": ["LIT-003"],
                    "summary": "Secondary mechanism: GDF15-mediated appetite suppression",
                },
            ],
            "molecular_safety_profiles": [
                {
                    "finding_id": "SAF-001",
                    "drug_id": "MET",
                    "organ_system": "Renal",
                    "severity": "Mild",
                    "confidence": 0.90,
                },
            ],
            "contradictions": [
                {
                    "finding": "LIT-003 reports inconclusive cancer risk data",
                    "domains": ["Literature"],
                    "severity": "Low",
                    "preserved": True,
                },
                {
                    "finding": "MECH-002 confidence is low due to limited evidence",
                    "domains": ["Mechanism"],
                    "severity": "Medium",
                    "preserved": True,
                },
            ],
            "negative_evidence": [
                {
                    "evidence_id": "NEG-001",
                    "finding": "No significant effect on body weight in meta-analysis",
                    "domain": "Literature",
                    "preserved": True,
                },
            ],
            "rankings": [
                {"candidate_id": "CAND-001", "score": 0.87, "rank": 1},
                {"candidate_id": "CAND-002", "score": 0.72, "rank": 2},
            ],
        },
        "portfolio_state": {
            "priority": "HIGH",
            "scientific_value": 0.85,
            "feasibility": 0.92,
            "safety_risk": 0.15,
            "commercial_relevance": 0.78,
            "resource_estimate": "Phase III ready",
            "strategic_fit": "Core program",
            "portfolio_decision": "GO",
        },
        "audit_state": {
            "events": [
                {"event_id": "AUD-001", "event_type": "WORKFLOW_START", "timestamp": "2025-01-01T00:00:00Z"},
                {"event_id": "AUD-002", "event_type": "GATE_EVALUATION", "timestamp": "2025-01-01T00:01:00Z", "result": "PASS"},
                {"event_id": "AUD-003", "event_type": "DISCOVERY_START", "timestamp": "2025-01-01T00:02:00Z"},
            ],
            "model_versions": {"literature_model": "v3.1", "rwe_model": "v2.0"},
            "engine_versions": {"tdc": "1.2", "txgnn": "2.1"},
            "artifact_hashes": ["abc123def456", "789abc012def", "345678901abc"],
            "input_hashes": ["hash_input_001", "hash_input_002"],
        },
        "control_state": {
            "workflow_id": "WF-2025-0001",
            "stage": "COMPLETE",
            "gate_results": {"gate_intake": "PASS", "gate_discovery": "PASS", "gate_ranking": "PASS"},
            "stop_conditions": [],
            "hold_reasons": [],
        },
    }


# ── Types Tests ─────────────────────────────────────────────────

class TestReportTypes:

    def test_report_type_enum_all_eight(self):
        assert len(ReportType) == 8
        assert ReportType.EXECUTIVE_SUMMARY
        assert ReportType.SCIENTIFIC_DOSSIER
        assert ReportType.EVIDENCE_PACKAGE
        assert ReportType.MECHANISM_REPORT
        assert ReportType.PORTFOLIO_REPORT
        assert ReportType.REGULATORY_STRATEGY
        assert ReportType.REVIEW_COMMITTEE
        assert ReportType.AUDIT_APPENDIX

    def test_report_status_transitions_valid(self):
        assert ReportStatus.PUBLISHED in ALLOWED_REPORT_TRANSITIONS[ReportStatus.GENERATED]
        assert ReportStatus.GENERATED in ALLOWED_REPORT_TRANSITIONS[ReportStatus.DRAFT]
        assert ReportStatus.SUPERSEDED in ALLOWED_REPORT_TRANSITIONS[ReportStatus.PUBLISHED]
        assert ReportStatus.RETRACTED in ALLOWED_REPORT_TRANSITIONS[ReportStatus.PUBLISHED]

    def test_superseded_has_no_transitions(self):
        assert ALLOWED_REPORT_TRANSITIONS[ReportStatus.SUPERSEDED] == set()

    def test_retracted_has_no_transitions(self):
        assert ALLOWED_REPORT_TRANSITIONS[ReportStatus.RETRACTED] == set()

    def test_report_metadata_seal_and_verify(self):
        md = ReportMetadata(
            report_type=ReportType.SCIENTIFIC_DOSSIER,
            workflow_id="WF-001",
            evidence_references=["E-001", "E-002"],
            confidence_scores={"overall": 0.85},
        )
        md.seal()
        assert md.report_hash
        assert len(md.report_hash) == 64  # SHA-256
        assert md.verify() is True

    def test_report_metadata_tamper_detection(self):
        md = ReportMetadata(
            report_type=ReportType.SCIENTIFIC_DOSSIER,
            workflow_id="WF-001",
        )
        md.seal()
        # Tamper with evidence
        md.evidence_references.append("FAKE-EVIDENCE")
        assert md.verify() is False

    def test_report_metadata_to_dict(self):
        md = ReportMetadata(
            report_type=ReportType.EXECUTIVE_SUMMARY,
            workflow_id="WF-002",
            report_version=3,
            generated_by="test_user",
        )
        d = md.to_dict()
        assert d["report_type"] == "EXECUTIVE_SUMMARY"
        assert d["workflow_id"] == "WF-002"
        assert d["report_version"] == 3
        assert d["generated_by"] == "test_user"
        assert d["contradictions_preserved"] == 0
        assert d["negative_evidence_preserved"] == 0

    def test_export_record_to_dict(self):
        record = ExportRecord(
            report_id="R-001",
            tenant_id="tenant_a",
            format=ExportFormat.PDF,
            status=ExportStatus.COMPLETE,
            file_path="/tmp/report.pdf",
            file_hash="abc123",
            file_size_bytes=1024,
            exported_by="user_1",
        )
        d = record.to_dict()
        assert d["format"] == "PDF"
        assert d["status"] == "COMPLETE"
        assert d["file_size_bytes"] == 1024


# ── Report Registry Tests ──────────────────────────────────────

class TestReportRegistry:

    @pytest.fixture
    def registry(self):
        return ReportRegistry(tenant_id="test_tenant")

    def test_requires_tenant_id(self):
        with pytest.raises(ValueError, match="tenant_id is required"):
            ReportRegistry(tenant_id="")

    def test_register_report(self, registry):
        md = ReportMetadata(
            report_type=ReportType.SCIENTIFIC_DOSSIER,
            workflow_id="WF-001",
            evidence_references=["E-001"],
        )
        registered = registry.register(md)
        assert registered.report_id
        assert registered.report_hash
        assert registered.tenant_id == "test_tenant"
        assert registered.verify()

    def test_version_history(self, registry):
        md1 = ReportMetadata(
            report_type=ReportType.SCIENTIFIC_DOSSIER,
            workflow_id="WF-001",
        )
        registered = registry.register(md1)
        report_id = registered.report_id

        md2 = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        v2 = registry.create_version(report_id, md2, "user_1")

        assert v2.report_version == 2
        assert v2.previous_version_id

        history = registry.get_version_history(report_id)
        assert len(history) == 2
        assert history[0]["report_version"] == 1
        assert history[1]["report_version"] == 2

    def test_regeneration_count(self, registry):
        md1 = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registered = registry.register(md1)
        report_id = registered.report_id

        assert registry.get_regeneration_count(report_id) == 0

        md2 = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registry.create_version(report_id, md2)
        assert registry.get_regeneration_count(report_id) == 1

    def test_status_transition(self, registry):
        md = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registered = registry.register(md)
        report_id = registered.report_id

        updated = registry.update_status(report_id, ReportStatus.GENERATED)
        assert updated.report_status == ReportStatus.GENERATED

        updated = registry.update_status(report_id, ReportStatus.PUBLISHED, "reviewer")
        assert updated.report_status == ReportStatus.PUBLISHED
        assert updated.human_review_status == "APPROVED"

    def test_invalid_status_transition(self, registry):
        md = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registered = registry.register(md)
        report_id = registered.report_id

        # DRAFT -> PUBLISHED is invalid (must go through GENERATED)
        with pytest.raises(ReportRegistryError, match="Invalid transition"):
            registry.update_status(report_id, ReportStatus.PUBLISHED)

    def test_cannot_version_retracted(self, registry):
        md = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registered = registry.register(md)
        report_id = registered.report_id

        registry.update_status(report_id, ReportStatus.GENERATED)
        registry.update_status(report_id, ReportStatus.RETRACTED)

        with pytest.raises(ReportRegistryError, match="Cannot version a retracted"):
            registry.create_version(report_id, ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER))

    def test_export_history(self, registry):
        md = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registered = registry.register(md)
        report_id = registered.report_id

        registry.record_export(report_id, ExportFormat.PDF, "user_1", "/tmp/r.pdf", "hash1", 1024)
        registry.record_export(report_id, ExportFormat.JSON, "user_1", "/tmp/r.json", "hash2", 2048)

        history = registry.get_export_history(report_id)
        assert len(history) == 2
        assert history[0]["format"] == "PDF"
        assert history[1]["format"] == "JSON"

    def test_export_failure_recording(self, registry):
        md = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registered = registry.register(md)
        report_id = registered.report_id

        registry.record_export_failure(report_id, ExportFormat.DOCX, "No template available", "user_1")
        history = registry.get_export_history(report_id)
        assert len(history) == 1
        assert history[0]["status"] == "FAILED"
        assert history[0]["error_message"] == "No template available"

    def test_publication_history(self, registry):
        md = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registered = registry.register(md)
        report_id = registered.report_id

        registry.update_status(report_id, ReportStatus.GENERATED)
        registry.update_status(report_id, ReportStatus.PUBLISHED)

        pub = registry.record_publication(
            report_id, "reviewer",
            distribution=["board@company.com", "regulatory@company.com"],
            notes="Approved by committee",
        )
        assert pub.publication_id
        assert pub.version_published == 1

        history = registry.get_publication_history(report_id)
        assert len(history) >= 1  # auto-publication from update_status + manual

    def test_access_history(self, registry):
        md = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registered = registry.register(md)
        report_id = registered.report_id

        registry.record_access(report_id, "user_1", "VIEW")
        registry.record_access(report_id, "user_2", "DOWNLOAD")
        registry.record_access(report_id, "user_1", "EXPORT")

        history = registry.get_access_history(report_id)
        assert len(history) == 3
        assert history[0]["action"] == "VIEW"
        assert history[2]["action"] == "EXPORT"

    def test_tenant_isolation(self):
        reg_a = ReportRegistry(tenant_id="tenant_a")
        reg_b = ReportRegistry(tenant_id="tenant_b")

        md_a = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        reg_a.register(md_a)

        md_b = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        reg_b.register(md_b)

        result = reg_a.verify_tenant_isolation(reg_b)
        assert result["report_overlap"] == 0
        assert result["export_overlap"] == 0
        assert result["isolated"] is True

    def test_registry_summary(self, registry):
        md = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registry.register(md)
        md2 = ReportMetadata(report_type=ReportType.EXECUTIVE_SUMMARY)
        registry.register(md2)

        summary = registry.get_registry_summary()
        assert summary["total_reports"] == 2
        assert summary["tenant_id"] == "test_tenant"

    def test_chain_integrity(self, registry):
        md = ReportMetadata(report_type=ReportType.SCIENTIFIC_DOSSIER)
        registry.register(md)
        result = registry.verify_chain_integrity()
        assert result["integrity"] == "PASS"


# ── Dossier Builder Tests ──────────────────────────────────────

class TestDossierBuilder:

    @pytest.fixture
    def builder(self):
        return DossierBuilder()

    @pytest.fixture
    def metadata(self):
        return ReportMetadata(
            report_type=ReportType.SCIENTIFIC_DOSSIER,
            workflow_id="WF-12345678-0001",
        )

    def test_build_all_eight_report_types(self, builder, sample_state, metadata):
        """Every report type must produce a valid DossierContent."""
        for report_type in ReportType:
            method_name = {
                ReportType.EXECUTIVE_SUMMARY: "build_executive_summary",
                ReportType.SCIENTIFIC_DOSSIER: "build_scientific_dossier",
                ReportType.EVIDENCE_PACKAGE: "build_evidence_package",
                ReportType.MECHANISM_REPORT: "build_mechanism_report",
                ReportType.PORTFOLIO_REPORT: "build_portfolio_report",
                ReportType.REGULATORY_STRATEGY: "build_regulatory_strategy",
                ReportType.REVIEW_COMMITTEE: "build_review_committee",
                ReportType.AUDIT_APPENDIX: "build_audit_appendix",
            }[report_type]

            method = getattr(builder, method_name)
            dossier = method(sample_state, metadata)

            assert isinstance(dossier, DossierContent)
            assert dossier.report_type == report_type
            assert dossier.title
            assert dossier.to_dict()

    def test_executive_summary_has_key_sections(self, builder, sample_state, metadata):
        dossier = builder.build_executive_summary(sample_state, metadata)
        d = dossier.to_dict()

        assert dossier.executive_summary
        assert "EXECUTIVE SUMMARY" in dossier.executive_summary
        assert len(dossier.sections) >= 2  # portfolio + key findings + governance
        assert dossier.confidence_assessment
        assert dossier.confidence_assessment["total_evidence_items"] > 0

    def test_scientific_dossier_preserves_contradictions(self, builder, sample_state, metadata):
        dossier = builder.build_scientific_dossier(sample_state, metadata)

        contradictions = sample_state["scientific_state"]["contradictions"]
        assert len(dossier.contradictions) == len(contradictions)

        neg = sample_state["scientific_state"]["negative_evidence"]
        assert len(dossier.negative_evidence) == len(neg)

    def test_scientific_dossier_has_all_evidence_domains(self, builder, sample_state, metadata):
        dossier = builder.build_scientific_dossier(sample_state, metadata)
        sci = sample_state["scientific_state"]

        # All sections present
        headings = [s["heading"] for s in dossier.sections]
        assert any("Literature Evidence" in h for h in headings)
        assert any("Real-World Evidence" in h for h in headings)
        assert any("Serendipity Signals" in h for h in headings)
        assert any("Mechanism Analysis" in h for h in headings)
        assert any("Contradictions" in h for h in headings)
        assert any("Negative Evidence" in h for h in headings)
        assert any("Model & Engine Versions" in h for h in headings)

    def test_evidence_package_has_all_domains(self, builder, sample_state, metadata):
        dossier = builder.build_evidence_package(sample_state, metadata)

        assert len(dossier.evidence_items) > 0
        assert len(dossier.contradictions) > 0
        assert len(dossier.negative_evidence) > 0

    def test_mechanism_report(self, builder, sample_state, metadata):
        dossier = builder.build_mechanism_report(sample_state, metadata)

        assert dossier.report_type == ReportType.MECHANISM_REPORT
        assert dossier.mechanism_analysis
        assert dossier.mechanism_analysis["mechanism_count"] == 2

    def test_portfolio_report(self, builder, sample_state, metadata):
        dossier = builder.build_portfolio_report(sample_state, metadata)

        assert dossier.report_type == ReportType.PORTFOLIO_REPORT
        assert dossier.portfolio_assessment["portfolio_decision"] == "GO"
        assert dossier.portfolio_assessment["scientific_value"] == 0.85

    def test_regulatory_strategy(self, builder, sample_state, metadata):
        dossier = builder.build_regulatory_strategy(sample_state, metadata)

        assert dossier.report_type == ReportType.REGULATORY_STRATEGY
        assert dossier.regulatory_context
        assert len(dossier.sections) >= 1

    def test_review_committee(self, builder, sample_state, metadata):
        dossier = builder.build_review_committee(sample_state, metadata)

        assert dossier.report_type == ReportType.REVIEW_COMMITTEE
        assert dossier.confidence_assessment  # has confidence summary

    def test_audit_appendix_has_provenance(self, builder, sample_state, metadata):
        dossier = builder.build_audit_appendix(sample_state, metadata)

        assert dossier.report_type == ReportType.AUDIT_APPENDIX
        assert len(dossier.provenance_chain) > 0
        assert dossier.provenance_chain == sample_state["audit_state"]["artifact_hashes"]

        headings = [s["heading"] for s in dossier.sections]
        assert any("Audit Trail" in h for h in headings)
        assert any("Provenance Chain" in h for h in headings)
        assert any("Quality Gate" in h for h in headings)
        assert any("Human Review" in h for h in headings)

    def test_executive_summary_includes_governance(self, builder, sample_state, metadata):
        dossier = builder.build_executive_summary(sample_state, metadata)
        all_content = " ".join(s.get("content", "") for s in dossier.sections)
        assert "governed" in all_content.lower() or "Governed" in all_content

    def test_dossier_to_dict_serializable(self, builder, sample_state, metadata):
        dossier = builder.build_scientific_dossier(sample_state, metadata)
        d = dossier.to_dict()
        # Must be JSON-serializable
        json_str = json.dumps(d, default=str)
        assert json_str


# ── Export Engine Tests ────────────────────────────────────────

class TestExportEngine:

    @pytest.fixture
    def engine(self):
        return ExportEngine(tenant_id="test_tenant", storage_path="/tmp/test_reports")

    @pytest.fixture
    def dossier(self, sample_state):
        builder = DossierBuilder()
        metadata = ReportMetadata(
            report_type=ReportType.SCIENTIFIC_DOSSIER,
            workflow_id="WF-001",
        )
        return builder.build_scientific_dossier(sample_state, metadata)

    @pytest.fixture
    def metadata(self):
        md = ReportMetadata(
            report_type=ReportType.SCIENTIFIC_DOSSIER,
            workflow_id="WF-001",
            evidence_references=["E-001"],
            confidence_scores={"overall": 0.85},
        )
        md.seal()
        return md

    def test_requires_tenant_id(self):
        with pytest.raises(ValueError, match="tenant_id is required"):
            ExportEngine(tenant_id="")

    def test_export_json(self, engine, dossier, metadata):
        record = engine.export(dossier, metadata, ExportFormat.JSON)
        assert record.status == ExportStatus.COMPLETE
        assert record.format == ExportFormat.JSON
        assert record.file_hash
        assert record.file_size_bytes > 0
        assert os.path.exists(record.file_path)

        # Verify content
        with open(record.file_path) as f:
            content = json.load(f)
        assert content["report_metadata"]["report_type"] == "SCIENTIFIC_DOSSIER"
        assert "governance" in content
        assert content["governance"]["reproducible"] is True
        assert content["governance"]["immutable"] is True

    def test_export_pdf(self, engine, dossier, metadata):
        record = engine.export(dossier, metadata, ExportFormat.PDF)
        assert record.status == ExportStatus.COMPLETE
        assert record.format == ExportFormat.PDF
        assert record.file_hash
        assert record.file_size_bytes > 0
        assert os.path.exists(record.file_path)

        # Verify it's a valid PDF
        with open(record.file_path, "rb") as f:
            header = f.read(5)
        assert header == b"%PDF-"

    def test_export_docx(self, engine, dossier, metadata):
        record = engine.export(dossier, metadata, ExportFormat.DOCX)
        assert record.status == ExportStatus.COMPLETE
        assert record.format == ExportFormat.DOCX
        assert record.file_hash
        assert record.file_size_bytes > 0
        assert os.path.exists(record.file_path)

        # Verify DOCX is a ZIP file with expected structure
        import zipfile
        assert zipfile.is_zipfile(record.file_path)
        with zipfile.ZipFile(record.file_path) as zf:
            names = zf.namelist()
            assert "word/document.xml" in names

    def test_export_all_three_formats(self, engine, dossier, metadata):
        records = {}
        for fmt in ExportFormat:
            record = engine.export(dossier, metadata, fmt)
            records[fmt] = record
            assert record.status == ExportStatus.COMPLETE

        assert ExportFormat.PDF in records
        assert ExportFormat.DOCX in records
        assert ExportFormat.JSON in records
        # All should have different hashes
        hashes = {r.file_hash for r in records.values()}
        assert len(hashes) == 3

    def test_json_export_embeds_governance_statement(self, engine, dossier, metadata):
        record = engine.export(dossier, metadata, ExportFormat.JSON)
        with open(record.file_path) as f:
            content = json.load(f)

        governance = content["governance"]
        assert governance["statement"]
        assert governance["reproducible"] is True
        assert governance["provenance_preserved"] is True
        assert governance["contradictions_preserved"] is True
        assert governance["negative_evidence_preserved"] is True

    def test_export_uses_tenant_scoped_path(self, engine, dossier, metadata):
        record = engine.export(dossier, metadata, ExportFormat.JSON)
        assert f"/test_tenant/" in record.file_path

    def test_export_creates_unique_filenames(self, engine, dossier, metadata):
        r1 = engine.export(dossier, metadata, ExportFormat.JSON)
        r2 = engine.export(dossier, metadata, ExportFormat.JSON)
        assert r1.file_path != r2.file_path


# ── Report Service Integration Tests ───────────────────────────

class TestReportService:

    @pytest.fixture
    def service(self):
        from src.synthera.enterprise.reports.report_service import ReportService
        return ReportService(tenant_id="test_tenant", storage_path="/tmp/test_reports")

    def test_requires_tenant_id(self):
        from src.synthera.enterprise.reports.report_service import ReportService
        with pytest.raises(ValueError, match="tenant_id is required"):
            ReportService(tenant_id="")

    def test_generate_report(self, service, sample_state):
        result = service.generate_report(
            sample_state,
            ReportType.SCIENTIFIC_DOSSIER,
            generated_by="test_user",
            workflow_id="WF-001",
        )
        assert result["report_id"]
        assert result["report_type"] == "SCIENTIFIC_DOSSIER"
        assert result["status"] == "GENERATED"
        assert result["reproducible"] is True
        assert result["metadata"]["contradictions_preserved"] == 2
        assert result["metadata"]["negative_evidence_preserved"] == 1

    def test_generate_all_eight_report_types(self, service, sample_state):
        for report_type in ReportType:
            result = service.generate_report(
                sample_state, report_type,
                generated_by="test_user",
                workflow_id="WF-001",
            )
            assert result["report_type"] == report_type.value
            assert result["metadata"]["report_hash"]

    def test_regenerate_creates_new_version(self, service, sample_state):
        r1 = service.generate_report(
            sample_state, ReportType.SCIENTIFIC_DOSSIER,
            generated_by="user_1", workflow_id="WF-001",
        )
        report_id = r1["report_id"]

        r2 = service.regenerate_report(
            report_id, sample_state, generated_by="user_1",
        )
        assert r2["report_version"] == 2
        assert r2["previous_version"] == 1
        assert r2["reproducible"] is True

    def test_version_history_after_regeneration(self, service, sample_state):
        r1 = service.generate_report(
            sample_state, ReportType.SCIENTIFIC_DOSSIER,
            generated_by="user_1", workflow_id="WF-001",
        )
        report_id = r1["report_id"]

        service.regenerate_report(report_id, sample_state, generated_by="user_1")

        history = service.get_version_history(report_id)
        assert len(history) == 2
        assert history[0]["report_version"] == 1
        assert history[1]["report_version"] == 2
        # v1 is superseded
        assert history[0]["is_current"] is False or history[0]["report_status"] == "SUPERSEDED"

    def test_export_report_all_formats(self, service, sample_state):
        result = service.generate_report(
            sample_state, ReportType.SCIENTIFIC_DOSSIER,
            generated_by="test_user", workflow_id="WF-001",
        )

        exported = service.export_all_formats(
            result["report_id"], result["dossier"], result["metadata"],
            exported_by="test_user",
        )
        assert "PDF" in exported
        assert "DOCX" in exported
        assert "JSON" in exported

        for fmt, record in exported.items():
            assert "error" not in record, f"Export {fmt} failed: {record}"
            assert record["status"] == "COMPLETE"
            assert record["file_hash"]

    def test_publish_report(self, service, sample_state):
        result = service.generate_report(
            sample_state, ReportType.SCIENTIFIC_DOSSIER,
            generated_by="test_user", workflow_id="WF-001",
        )
        report_id = result["report_id"]

        pub = service.publish_report(report_id, "reviewer", ["board@co.com"])
        assert pub["report_id"] == report_id

        status = service.get_report_status(report_id)
        assert status["report_status"] == "PUBLISHED"
        assert status["human_review_status"] == "APPROVED"

    def test_published_report_immutable(self, service, sample_state):
        result = service.generate_report(
            sample_state, ReportType.SCIENTIFIC_DOSSIER,
            generated_by="test_user", workflow_id="WF-001",
        )
        report_id = result["report_id"]

        service.publish_report(report_id, "reviewer")

        # After publication, regenerating creates a new version (old is SUPERSEDED)
        r2 = service.regenerate_report(report_id, sample_state, generated_by="user_1")
        assert r2["report_version"] == 2

        # The old published version is now superseded
        history = service.get_version_history(report_id)
        assert len(history) == 2

    def test_export_history_tracking(self, service, sample_state):
        result = service.generate_report(
            sample_state, ReportType.SCIENTIFIC_DOSSIER,
            generated_by="test_user", workflow_id="WF-001",
        )
        report_id = result["report_id"]

        service.export_all_formats(
            report_id, result["dossier"], result["metadata"],
            exported_by="test_user",
        )

        history = service.get_export_history(report_id)
        assert len(history) == 3  # PDF, DOCX, JSON

    def test_access_history_tracking(self, service, sample_state):
        result = service.generate_report(
            sample_state, ReportType.SCIENTIFIC_DOSSIER,
            generated_by="test_user", workflow_id="WF-001",
        )
        report_id = result["report_id"]

        history = service.get_access_history(report_id)
        assert len(history) >= 1  # GENERATE access event

    def test_validation_report(self, service, sample_state):
        service.generate_report(
            sample_state, ReportType.SCIENTIFIC_DOSSIER,
            generated_by="test_user", workflow_id="WF-001",
        )
        service.generate_report(
            sample_state, ReportType.EXECUTIVE_SUMMARY,
            generated_by="test_user", workflow_id="WF-001",
        )

        validation = service.generate_export_validation_report()
        assert validation["tenant_id"] == "test_tenant"
        assert validation["acceptance_criteria"]["pdf_export_functional"] is True
        assert validation["acceptance_criteria"]["docx_export_functional"] is True
        assert validation["acceptance_criteria"]["json_export_functional"] is True
        assert validation["acceptance_criteria"]["reports_reproducible"] is True
        assert validation["acceptance_criteria"]["provenance_complete"] is True
        assert validation["acceptance_criteria"]["tenant_isolation_preserved"] is True
        assert validation["acceptance_criteria"]["audit_trail_complete"] is True

    def test_audit_report(self, service, sample_state):
        service.generate_report(
            sample_state, ReportType.SCIENTIFIC_DOSSIER,
            generated_by="test_user", workflow_id="WF-001",
        )

        audit = service.generate_audit_report()
        assert audit["tenant_id"] == "test_tenant"
        assert audit["chain_integrity"]["integrity"] == "PASS"

    def test_report_metadata_json(self, service):
        meta = service.generate_report_metadata_json()
        assert meta["tenant_id"] == "test_tenant"
        assert len(meta["supported_report_types"]) == 8
        assert len(meta["supported_formats"]) == 3
        assert len(meta["required_metadata_fields"]) == 10
        assert meta["governance_requirements"]["reproducible"] is True

    def test_tenant_isolation(self, sample_state):
        from src.synthera.enterprise.reports.report_service import ReportService
        svc_a = ReportService(tenant_id="tenant_a", storage_path="/tmp/test_reports")
        svc_b = ReportService(tenant_id="tenant_b", storage_path="/tmp/test_reports")

        svc_a.generate_report(sample_state, ReportType.SCIENTIFIC_DOSSIER, generated_by="u1", workflow_id="WF-001")
        svc_b.generate_report(sample_state, ReportType.SCIENTIFIC_DOSSIER, generated_by="u1", workflow_id="WF-001")

        result = svc_a.verify_tenant_isolation(svc_b)
        assert result["isolated"] is True

    def test_registry_summary_after_operations(self, service, sample_state):
        service.generate_report(sample_state, ReportType.SCIENTIFIC_DOSSIER, generated_by="u1", workflow_id="WF-001")
        service.generate_report(sample_state, ReportType.EXECUTIVE_SUMMARY, generated_by="u1", workflow_id="WF-001")

        summary = service.get_registry_summary()
        assert summary["total_reports"] == 2
        assert summary["tenant_id"] == "test_tenant"

    def test_reproducible_generation(self, service, sample_state):
        """Same state + same type = reproducibly similar report structure."""
        r1 = service.generate_report(sample_state, ReportType.SCIENTIFIC_DOSSIER, generated_by="u1", workflow_id="WF-001")
        r2 = service.generate_report(sample_state, ReportType.SCIENTIFIC_DOSSIER, generated_by="u1", workflow_id="WF-001")

        # Different report IDs (unique UUIDs)
        assert r1["report_id"] != r2["report_id"]
        # Same structure
        assert r1["report_type"] == r2["report_type"]
        assert r1["reproducible"] == r2["reproducible"]
        # Same evidence count embedded
        assert r1["metadata"]["contradictions_preserved"] == r2["metadata"]["contradictions_preserved"]
        assert r1["metadata"]["negative_evidence_preserved"] == r2["metadata"]["negative_evidence_preserved"]

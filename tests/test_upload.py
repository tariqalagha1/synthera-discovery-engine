"""Tests for Customer Data Upload Portal — MISSION-P0-001."""
import json
import pytest

from src.synthera.enterprise.upload.upload_service import (
    UploadService, UploadSession, UploadStatus, _reject,
)
from src.synthera.enterprise.upload.validation_pipeline import (
    ValidationPipeline, ValidationReport, ValidationIssue, IssueSeverity,
)
from src.synthera.enterprise.upload.metadata_extractor import MetadataExtractor
from src.synthera.enterprise.upload.compound_normalizer import (
    CompoundNormalizer, NormalizedCompound,
)
from src.synthera.enterprise.upload.upload_audit_service import (
    UploadAuditService, UploadAuditEvent,
)


# ── Fixtures ───────────────────────────────────────────────────

@pytest.fixture
def service():
    return UploadService(tenant_id="test_tenant_001")

@pytest.fixture
def validator():
    return ValidationPipeline()

@pytest.fixture
def extractor():
    return MetadataExtractor()

@pytest.fixture
def normalizer():
    return CompoundNormalizer()

@pytest.fixture
def audit():
    return UploadAuditService(tenant_id="test_tenant_001")


# ── UploadService Tests ────────────────────────────────────────

class TestUploadService:

    def test_requires_tenant_id(self):
        with pytest.raises(ValueError, match="tenant_id is required"):
            UploadService(tenant_id="")

    def test_create_session(self, service):
        session = service.create_session("test_user")
        assert session.tenant_id == "test_tenant_001"
        assert session.uploaded_by == "test_user"
        assert session.status == UploadStatus.PENDING
        assert session.session_id
        assert session.session_hash
        assert service._audit.event_count == 1

    def test_validate_csv_file(self, service):
        session = service.create_session("test_user")
        csv_content = b"compound_name,smiles,indication\nMetformin,CN(C)C(=N)N=C(N)N,diabetes\nAspirin,CC(=O)Oc1ccccc1C(=O)O,pain\n"

        result = service.validate_file(session, "compounds.csv", csv_content)
        assert result["accepted"] is True
        assert result["format"] == "csv"
        assert result["records"] == 2
        assert result["can_proceed"] is True

    def test_validate_json_file(self, service):
        session = service.create_session("test_user")
        json_content = json.dumps([
            {"compound_name": "Metformin", "smiles": "CN(C)C(=N)N=C(N)N"},
            {"compound_name": "Sildenafil", "smiles": "CCCC1=NN(C)C(=O)C2=C1N=C(N2)C3=C(C=CC(=C3)S(=O)(=O)N4CCN(C)CC4)OCC"},
        ]).encode()

        result = service.validate_file(session, "compounds.json", json_content)
        assert result["accepted"] is True
        assert result["records"] == 2

    def test_reject_unsupported_format(self, service):
        session = service.create_session("test_user")
        result = service.validate_file(session, "data.bin", b"binary data")
        assert result["accepted"] is False
        assert "Unsupported format" in result["reason"]

    def test_reject_missing_compound_name(self, service):
        session = service.create_session("test_user")
        csv_content = b"smiles,indication\nCC(=O)Oc1ccccc1C(=O)O,pain\n"

        result = service.validate_file(session, "no_names.csv", csv_content)
        assert result["accepted"] is True  # file is accepted
        validation = result["validation"]
        assert validation["error_records"] > 0
        assert validation["completeness"] < 1.0

    def test_process_session(self, service):
        session = service.create_session("test_user")
        csv_content = b"compound_name,smiles,indication,development_stage,mechanism_of_action\nMetformin,CN(C)C(=N)N=C(N)N,diabetes,approved,AMPK activator\nAspirin,CC(=O)Oc1ccccc1C(=O)O,pain,approved,COX inhibitor\nSildenafil,CCCC1=NN(C)C(=O)C2=C1N=C(N2)C3=C(C=CC(=C3)S(=O)(=O)N4CCN(C)CC4)OCC,erectile dysfunction,approved,PDE5 inhibitor\n"

        service.validate_file(session, "compounds.csv", csv_content)
        processed = service.process_session(session)

        assert processed.status in (UploadStatus.COMPLETE, UploadStatus.PARTIAL)
        assert processed.total_records == 3
        assert len(processed.normalized_compounds) > 0
        assert processed.ingestion_report is not None
        assert processed.completed_at is not None

    def test_process_session_generates_report(self, service):
        session = service.create_session("test_user")
        csv_content = b"compound_name,smiles,indication\nMetformin,CN(C)C(=N)N=C(N)N,diabetes\n"

        service.validate_file(session, "compounds.csv", csv_content)
        processed = service.process_session(session)

        report = service.get_ingestion_report(processed)
        assert report["session_id"] == session.session_id
        assert report["summary"]["total_records"] == 1
        assert "normalization" in report

    def test_quota_status(self, service):
        status = service.get_quota_status()
        assert status["tenant_id"] == "test_tenant_001"
        assert status["quota_mb"] == 500
        assert status["remaining_mb"] > 0

    def test_audit_log(self, service):
        session = service.create_session("test_user")
        csv_content = b"compound_name,smiles\nTest,CC\n"
        service.validate_file(session, "test.csv", csv_content)

        audit_log = service.get_audit_log()
        assert len(audit_log) >= 2  # SESSION_CREATED + FILE_VALIDATED
        assert all(e["tenant_id"] == "test_tenant_001" for e in audit_log)

    def test_cannot_add_to_completed_session(self, service):
        session = service.create_session("test_user")
        session.status = UploadStatus.COMPLETE

        with pytest.raises(ValueError, match="Cannot add files"):
            service.validate_file(session, "test.csv", b"data")


# ── ValidationPipeline Tests ───────────────────────────────────

class TestValidationPipeline:

    def test_all_valid_records(self, validator):
        records = [
            {"compound_name": "Drug A", "smiles": "CC", "indication": "pain", "development_stage": "approved", "mechanism_of_action": "COX inhibitor"},
            {"compound_name": "Drug B", "smiles": "CCC", "indication": "inflammation", "development_stage": "phase_ii", "mechanism_of_action": "kinase inhibitor"},
        ]
        report = validator.validate(records)
        assert report.total_records == 2
        assert report.valid_records == 2
        assert report.error_records == 0
        assert report.warning_records == 0
        assert report.completeness >= 0.90

    def test_missing_mandatory_field(self, validator):
        records = [
            {"smiles": "CC", "indication": "pain"},
        ]
        report = validator.validate(records)
        assert report.error_records == 1
        assert any(i.field == "compound_name" and i.severity == IssueSeverity.ERROR for i in report.issues)

    def test_missing_recommended_field(self, validator):
        records = [
            {"compound_name": "Drug A"},
        ]
        report = validator.validate(records)
        assert report.valid_records == 0
        assert report.warning_records == 1
        assert any(i.severity == IssueSeverity.WARNING for i in report.issues)

    def test_invalid_smiles(self, validator):
        records = [
            {"compound_name": "Drug A", "smiles": "(((((bad"},
        ]
        report = validator.validate(records)
        assert any(i.field == "smiles" and i.severity == IssueSeverity.ERROR for i in report.issues)
        assert report.format_errors > 0

    def test_valid_smiles(self, validator):
        records = [
            {"compound_name": "Drug A", "smiles": "CC(=O)Oc1ccccc1C(=O)O"},
        ]
        report = validator.validate(records)
        assert report.format_errors == 0

    def test_duplicate_compound_names(self, validator):
        records = [
            {"compound_name": "Drug A", "smiles": "CC"},
            {"compound_name": "Drug A", "smiles": "CCC"},
        ]
        report = validator.validate(records)
        assert report.warning_records >= 1
        assert any("Duplicate" in i.message for i in report.issues)

    def test_unrecognized_development_stage(self, validator):
        records = [
            {"compound_name": "Drug A", "development_stage": "magic_phase"},
        ]
        report = validator.validate(records)
        assert any("Unrecognized development stage" in i.message for i in report.issues)

    def test_report_to_dict(self, validator):
        records = [{"compound_name": "Drug A"}]
        report = validator.validate(records)
        d = report.to_dict()
        assert d["total_records"] == 1
        assert "issues" in d
        assert "completeness" in d


# ── MetadataExtractor Tests ────────────────────────────────────

class TestMetadataExtractor:

    def test_parse_csv(self, extractor):
        content = b"compound_name,smiles,indication\nMetformin,CN(C)C(=N)N=C(N)N,diabetes\n"
        records = extractor.extract(content, "csv")
        assert len(records) == 1
        assert records[0]["compound_name"] == "Metformin"
        assert records[0]["smiles"] == "CN(C)C(=N)N=C(N)N"

    def test_parse_csv_with_aliases(self, extractor):
        content = b"drug,structure,disease\nAspirin,CC(=O)Oc1ccccc1C(=O)O,pain\n"
        records = extractor.extract(content, "csv")
        assert len(records) == 1
        assert records[0]["compound_name"] == "Aspirin"
        assert records[0]["smiles"] == "CC(=O)Oc1ccccc1C(=O)O"
        assert records[0]["indication"] == "pain"

    def test_parse_json(self, extractor):
        content = json.dumps([
            {"compound_name": "Sildenafil", "smiles": "CCOC1=CC=CC=C1"},
        ]).encode()
        records = extractor.extract(content, "json")
        assert len(records) == 1
        assert records[0]["compound_name"] == "Sildenafil"

    def test_parse_json_single_object(self, extractor):
        content = json.dumps({"compound_name": "Metformin"}).encode()
        records = extractor.extract(content, "json")
        assert len(records) == 1

    def test_parse_smiles_file(self, extractor):
        content = b"CCO ethanol\nCC(=O)Oc1ccccc1C(=O)O aspirin\nCN(C)C(=N)N=C(N)N metformin\n"
        records = extractor.extract(content, "smi")
        # Second and third lines have valid SMILES with special chars
        assert len(records) == 2
        assert any("aspirin" in r.get("compound_name", "") for r in records)
        assert any("metformin" in r.get("compound_name", "") for r in records)

    def test_parse_tsv(self, extractor):
        content = b"compound_name\tsmiles\nMetformin\tCN(C)C(=N)N=C(N)N\n"
        records = extractor.extract(content, "tsv")
        assert len(records) == 1

    def test_unsupported_format(self, extractor):
        with pytest.raises(ValueError, match="Unsupported format"):
            extractor.extract(b"data", "exe")


# ── CompoundNormalizer Tests ───────────────────────────────────

class TestCompoundNormalizer:

    def test_exact_match(self, normalizer):
        result = normalizer.normalize({"compound_name": "Metformin"})
        assert result.match_confidence == 1.0
        assert result.canonical_name == "Metformin"
        assert result.matched_ontology == "DrugBank"
        assert result.ontology_id == "DB00331"

    def test_case_insensitive_match(self, normalizer):
        result = normalizer.normalize({"compound_name": "metformin"})
        assert result.match_confidence == 1.0
        assert result.canonical_name == "Metformin"

    def test_salt_stripping(self, normalizer):
        result = normalizer.normalize({"compound_name": "Metformin hydrochloride"})
        assert result.canonical_name == "Metformin"

    def test_unknown_compound(self, normalizer):
        result = normalizer.normalize({"compound_name": "XY-99999-Unobtainium"})
        assert result.match_confidence == 0.0
        assert len(result.warnings) > 0

    def test_normalize_to_dict(self, normalizer):
        result = normalizer.normalize({"compound_name": "Sildenafil"})
        d = result.to_dict()
        assert d["canonical_name"] == "Sildenafil"
        assert d["match_confidence"] == 1.0
        assert "synonyms" in d

    def test_multiple_drugs(self, normalizer):
        drugs = ["Metformin", "Aspirin", "Sildenafil", "Semaglutide", "Colchicine"]
        for drug in drugs:
            result = normalizer.normalize({"compound_name": drug})
            assert result.match_confidence == 1.0, f"{drug} not matched"

    def test_naltrexone_with_synonym(self, normalizer):
        result = normalizer.normalize({"compound_name": "low-dose naltrexone"})
        # Should normalize to naltrexone after cleanup
        assert "naltrexone" in result.canonical_name.lower()


# ── UploadAuditService Tests ───────────────────────────────────

class TestUploadAuditService:

    def test_requires_tenant_id(self):
        with pytest.raises(ValueError, match="tenant_id is required"):
            UploadAuditService(tenant_id="")

    def test_log_event(self, audit):
        event = UploadAuditEvent(
            event_type="FILE_UPLOADED",
            tenant_id="test_tenant_001",
            session_id="sess-001",
            actor="test_user",
            detail={"filename": "test.csv", "records": 10},
        )
        logged = audit.log(event)
        assert logged.event_id
        assert logged.chain_hash
        assert audit.event_count == 1

    def test_chain_integrity(self, audit):
        for i in range(5):
            audit.log(UploadAuditEvent(
                event_type=f"EVENT_{i}",
                tenant_id="test_tenant_001",
                session_id="sess-001",
                actor="test_user",
            ))

        verification = audit.verify_integrity()
        assert verification["status"] == "INTACT"
        assert verification["events"] == 5
        assert verification["chain_breaks"] == 0

    def test_export(self, audit):
        audit.log(UploadAuditEvent(
            event_type="TEST",
            tenant_id="test_tenant_001",
            session_id="sess-001",
            actor="test_user",
        ))
        exported = audit.export()
        assert len(exported) == 1
        assert exported[0]["event_type"] == "TEST"
        assert exported[0]["tenant_id"] == "test_tenant_001"

    def test_export_json(self, audit):
        audit.log(UploadAuditEvent(
            event_type="TEST",
            tenant_id="test_tenant_001",
            session_id="sess-001",
            actor="test_user",
        ))
        json_str = audit.export_json()
        parsed = json.loads(json_str)
        assert len(parsed) == 1

    def test_chain_tamper_detection(self, audit):
        audit.log(UploadAuditEvent(
            event_type="EVENT_1",
            tenant_id="test_tenant_001",
            session_id="sess-001",
            actor="test_user",
        ))

        # Simulate tampering
        audit._events[0].chain_hash = "0000000000000000"

        verification = audit.verify_integrity()
        assert verification["status"] == "TAMPERED"


# ── Duplicate Detection Tests ──────────────────────────────────

class TestDuplicateDetection:

    def test_duplicate_across_files(self, service):
        session = service.create_session("test_user")
        csv1 = b"compound_name,smiles\nMetformin,CN(C)C(=N)N=C(N)N\n"
        csv2 = b"compound_name,smiles\nMetformin,CN(C)C(=N)N=C(N)N\n"

        service.validate_file(session, "batch1.csv", csv1)
        service.validate_file(session, "batch2.csv", csv2)
        processed = service.process_session(session)

        assert len(processed.duplicates_detected) > 0
        assert processed.duplicates_detected[0]["action"] == "FLAGGED_DUPLICATE"

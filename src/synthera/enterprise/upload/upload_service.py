"""UploadService — secure multi-format file upload with validation-on-upload."""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from .validation_pipeline import ValidationPipeline
from .metadata_extractor import MetadataExtractor
from .compound_normalizer import CompoundNormalizer, NormalizedCompound
from .upload_audit_service import UploadAuditService, UploadAuditEvent


class UploadStatus(str, Enum):
    PENDING = "PENDING"
    VALIDATING = "VALIDATING"
    NORMALIZING = "NORMALIZING"
    COMPLETE = "COMPLETE"
    REJECTED = "REJECTED"
    PARTIAL = "PARTIAL"


ALLOWED_FORMATS = frozenset({"csv", "xlsx", "json", "sdf", "smi", "pdf", "tsv"})
MAX_FILE_SIZE_MB = 50
MAX_FILES_PER_UPLOAD = 20
MAX_UPLOAD_SIZE_PER_TENANT_MB = 500
MIN_COMPLETENESS_FOR_CONTINUE = 0.60


@dataclass
class UploadSession:
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str = ""
    uploaded_by: str = ""
    status: UploadStatus = UploadStatus.PENDING
    files: list[dict[str, Any]] = field(default_factory=list)
    validation_report: Optional[dict[str, Any]] = None
    normalized_compounds: list[dict[str, Any]] = field(default_factory=list)
    duplicates_detected: list[dict[str, Any]] = field(default_factory=list)
    ingestion_report: Optional[dict[str, Any]] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: Optional[str] = None
    total_records: int = 0
    valid_records: int = 0
    warning_records: int = 0
    error_records: int = 0
    completeness_score: float = 0.0
    session_hash: str = ""


class UploadService:
    """
    Core upload orchestration service — tenant-scoped, fully audited.

    No architecture redesign. No schema changes. No control plane changes.
    """

    MANDATORY_FIELDS = ["compound_name"]
    RECOMMENDED_FIELDS = ["smiles", "indication", "development_stage", "mechanism_of_action"]

    def __init__(self, tenant_id: str, storage_path: str = "/data/uploads"):
        if not tenant_id:
            raise ValueError("tenant_id is required for tenant isolation")
        self.tenant_id = tenant_id
        self.storage_path = Path(storage_path) / tenant_id
        self._validator = ValidationPipeline()
        self._extractor = MetadataExtractor()
        self._normalizer = CompoundNormalizer()
        self._audit = UploadAuditService(tenant_id)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self._known_compounds: dict[str, NormalizedCompound] = {}

    def create_session(self, uploaded_by: str) -> UploadSession:
        session = UploadSession(tenant_id=self.tenant_id, uploaded_by=uploaded_by)
        session.session_hash = self._hash_session(session)
        self._audit.log(UploadAuditEvent(
            event_type="SESSION_CREATED", tenant_id=self.tenant_id,
            session_id=session.session_id, actor=uploaded_by,
            detail={"status": "PENDING"},
        ))
        return session

    def validate_file(
        self, session: UploadSession, filename: str, content: bytes,
        file_format: Optional[str] = None,
    ) -> dict[str, Any]:
        if session.status in (UploadStatus.COMPLETE, UploadStatus.REJECTED):
            raise ValueError(f"Cannot add files to {session.status.value} session")

        detected_format = file_format or self._detect_format(filename)
        if detected_format not in ALLOWED_FORMATS:
            return _reject(f"Unsupported format: {detected_format}")

        size_mb = len(content) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            return _reject(f"File exceeds {MAX_FILE_SIZE_MB}MB limit ({size_mb:.1f}MB)")

        if not self._check_quota(size_mb):
            return _reject("Tenant upload quota exceeded")

        try:
            records = self._extractor.extract(content, detected_format)
        except Exception as exc:
            return _reject(f"Failed to parse file: {str(exc)}")

        if not records:
            return _reject("File contains zero parseable records")

        validation = self._validator.validate(records)

        file_entry = {
            "filename": filename, "format": detected_format,
            "size_bytes": len(content), "size_mb": round(size_mb, 2),
            "record_count": len(records),
            "content_hash": hashlib.sha256(content).hexdigest(),
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
            "validation": validation.to_dict(),
        }
        session.files.append(file_entry)
        session.total_records += validation.total_records
        session.valid_records += validation.valid_records
        session.warning_records += validation.warning_records
        session.error_records += validation.error_records

        stored_path = self._store_file(filename, content)
        file_entry["stored_path"] = str(stored_path)
        self._audit.log(UploadAuditEvent(
            event_type="FILE_VALIDATED", tenant_id=self.tenant_id,
            session_id=session.session_id, actor=session.uploaded_by,
            detail={"filename": filename, "format": detected_format,
                    "records": len(records), "valid": validation.valid_records,
                    "warnings": validation.warning_records, "errors": validation.error_records},
        ))
        return {
            "accepted": True, "filename": filename, "format": detected_format,
            "records": len(records), "validation": validation.to_dict(),
            "can_proceed": validation.error_records == 0 or validation.completeness >= MIN_COMPLETENESS_FOR_CONTINUE,
            "completeness": validation.completeness,
        }

    def process_session(self, session: UploadSession) -> UploadSession:
        if not session.files:
            session.status = UploadStatus.REJECTED
            return session
        session.status = UploadStatus.NORMALIZING

        all_records: list[dict[str, Any]] = []
        for fe in session.files:
            fp = Path(fe.get("stored_path", self.storage_path / fe["filename"]))
            if fp.exists():
                try:
                    all_records.extend(self._extractor.extract(fp.read_bytes(), fe["format"]))
                except Exception:
                    continue

        normalized: list[NormalizedCompound] = []
        duplicates: list[dict[str, Any]] = []
        for record in all_records:
            try:
                compound = self._normalizer.normalize(record)
                normalized.append(compound)
                key = compound.canonical_name.lower().strip()
                if key in self._known_compounds:
                    duplicates.append({
                        "compound_name": compound.original_name,
                        "canonical_name": compound.canonical_name,
                        "matched_against": self._known_compounds[key].canonical_name,
                        "match_confidence": compound.match_confidence,
                        "action": "FLAGGED_DUPLICATE",
                    })
                else:
                    self._known_compounds[key] = compound
            except Exception:
                continue

        session.normalized_compounds = [c.to_dict() for c in normalized]
        session.duplicates_detected = duplicates

        if session.total_records > 0:
            mandatory_score = 1.0 if session.error_records == 0 else 0.5
            rec_warn = session.warning_records / max(session.total_records, 1)
            recommended_score = max(0, 1.0 - rec_warn)
            fmt_ok = all(f.get("validation", {}).get("format_errors", 0) == 0 for f in session.files)
            format_score = 1.0 if fmt_ok else 0.75
            session.completeness_score = round(mandatory_score * 0.50 + recommended_score * 0.30 + format_score * 0.20, 2)
        else:
            session.completeness_score = 0.0

        session.ingestion_report = self._generate_report(session)
        if session.error_records > 0 and session.completeness_score < MIN_COMPLETENESS_FOR_CONTINUE:
            session.status = UploadStatus.REJECTED
        elif session.warning_records > 0:
            session.status = UploadStatus.PARTIAL
        else:
            session.status = UploadStatus.COMPLETE

        session.completed_at = datetime.now(timezone.utc).isoformat()
        session.session_hash = self._hash_session(session)
        self._audit.log(UploadAuditEvent(
            event_type="SESSION_PROCESSED", tenant_id=self.tenant_id,
            session_id=session.session_id, actor="system",
            detail={"status": session.status.value, "total_records": session.total_records,
                    "valid": session.valid_records, "warnings": session.warning_records,
                    "errors": session.error_records, "duplicates": len(duplicates),
                    "completeness": session.completeness_score},
        ))
        return session

    def get_ingestion_report(self, session: UploadSession) -> dict[str, Any]:
        if session.ingestion_report is None:
            return {"error": "Session not yet processed"}
        return session.ingestion_report

    def get_audit_log(self) -> list[dict[str, Any]]:
        return self._audit.export()

    def get_quota_status(self) -> dict[str, Any]:
        used = sum(f.stat().st_size for f in self.storage_path.rglob("*") if f.is_file())
        used_mb = used / (1024 * 1024)
        return {"tenant_id": self.tenant_id, "used_mb": round(used_mb, 2),
                "quota_mb": MAX_UPLOAD_SIZE_PER_TENANT_MB,
                "remaining_mb": round(MAX_UPLOAD_SIZE_PER_TENANT_MB - used_mb, 2),
                "usage_pct": round(used_mb / MAX_UPLOAD_SIZE_PER_TENANT_MB * 100, 1)}

    def _detect_format(self, filename: str) -> str:
        ext = Path(filename).suffix.lower().lstrip(".")
        mapping = {"csv": "csv", "tsv": "tsv", "xlsx": "xlsx", "xls": "xlsx",
                   "json": "json", "sdf": "sdf", "mol": "sdf",
                   "smi": "smi", "smiles": "smi", "pdf": "pdf"}
        return mapping.get(ext, ext)

    def _check_quota(self, additional_mb: float) -> bool:
        return self.get_quota_status()["remaining_mb"] >= additional_mb

    def _store_file(self, filename: str, content: bytes) -> Path:
        safe = re.sub(r"[^a-zA-Z0-9_.-]", "_", filename)
        fp = self.storage_path / f"{uuid.uuid4().hex[:8]}_{safe}"
        fp.write_bytes(content)
        return fp

    def _generate_report(self, session: UploadSession) -> dict[str, Any]:
        return {
            "session_id": session.session_id, "tenant_id": session.tenant_id,
            "uploaded_by": session.uploaded_by, "status": session.status.value,
            "created_at": session.created_at, "completed_at": session.completed_at,
            "files": [{"filename": f["filename"], "format": f["format"],
                       "records": f["record_count"], "validation": f.get("validation", {})}
                      for f in session.files],
            "summary": {"total_records": session.total_records, "valid_records": session.valid_records,
                        "warning_records": session.warning_records, "error_records": session.error_records,
                        "completeness_score": session.completeness_score,
                        "can_proceed": session.completeness_score >= MIN_COMPLETENESS_FOR_CONTINUE},
            "normalization": {
                "compounds_normalized": len(session.normalized_compounds),
                "high_confidence": sum(1 for c in session.normalized_compounds if c.get("match_confidence", 0) >= 0.90),
                "ambiguous": sum(1 for c in session.normalized_compounds if 0.70 <= c.get("match_confidence", 0) < 0.90),
                "unmatched": sum(1 for c in session.normalized_compounds if c.get("match_confidence", 0) < 0.70),
            },
            "duplicates_detected": len(session.duplicates_detected),
            "duplicates": session.duplicates_detected,
            "session_hash": session.session_hash,
        }

    @staticmethod
    def _hash_session(session: UploadSession) -> str:
        content = json.dumps({"session_id": session.session_id, "tenant_id": session.tenant_id,
                              "total_records": session.total_records, "status": session.status.value,
                              "completeness": session.completeness_score}, sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()[:16]


def _reject(reason: str) -> dict[str, Any]:
    return {"accepted": False, "reason": reason, "can_proceed": False}

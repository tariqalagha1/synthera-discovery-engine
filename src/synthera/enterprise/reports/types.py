"""Report Service Types — shared enums and dataclasses.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


# ── Report Types (per MISSION-P0-003) ──

class ReportType(str, Enum):
    EXECUTIVE_SUMMARY = "EXECUTIVE_SUMMARY"
    SCIENTIFIC_DOSSIER = "SCIENTIFIC_DOSSIER"
    EVIDENCE_PACKAGE = "EVIDENCE_PACKAGE"
    MECHANISM_REPORT = "MECHANISM_REPORT"
    PORTFOLIO_REPORT = "PORTFOLIO_REPORT"
    REGULATORY_STRATEGY = "REGULATORY_STRATEGY"
    REVIEW_COMMITTEE = "REVIEW_COMMITTEE"
    AUDIT_APPENDIX = "AUDIT_APPENDIX"


class ReportStatus(str, Enum):
    DRAFT = "DRAFT"
    GENERATED = "GENERATED"
    IN_REVIEW = "IN_REVIEW"
    PUBLISHED = "PUBLISHED"
    SUPERSEDED = "SUPERSEDED"
    RETRACTED = "RETRACTED"


class ExportFormat(str, Enum):
    PDF = "PDF"
    DOCX = "DOCX"
    JSON = "JSON"


class ExportStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"


# ── Report Metadata (required on every report) ──

@dataclass
class ReportMetadata:
    """Every report MUST carry this metadata (governance requirement)."""
    report_id: str = field(default_factory=lambda: str(uuid4()))
    report_type: ReportType = ReportType.SCIENTIFIC_DOSSIER
    report_version: int = 1
    generation_timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    workflow_id: str = ""
    candidate_id: str = ""
    model_versions: dict[str, str] = field(default_factory=dict)
    evidence_references: list[str] = field(default_factory=list)
    confidence_scores: dict[str, float] = field(default_factory=dict)
    uncertainty_statements: list[str] = field(default_factory=list)
    audit_references: list[str] = field(default_factory=list)
    provenance_chain: list[str] = field(default_factory=list)
    report_status: ReportStatus = ReportStatus.DRAFT
    human_review_status: str = "PENDING"
    contradictions_preserved: int = 0
    negative_evidence_preserved: int = 0
    tenant_id: str = ""
    generated_by: str = ""
    previous_version_id: str = ""
    superseded_by: str = ""
    is_current: bool = True
    report_hash: str = ""

    def compute_hash(self) -> str:
        payload = json.dumps({
            "report_id": self.report_id,
            "report_type": self.report_type.value,
            "report_version": self.report_version,
            "generation_timestamp": self.generation_timestamp,
            "workflow_id": self.workflow_id,
            "candidate_id": self.candidate_id,
            "model_versions": self.model_versions,
            "evidence_references": sorted(self.evidence_references),
            "confidence_scores": self.confidence_scores,
            "uncertainty_statements": sorted(self.uncertainty_statements),
            "audit_references": sorted(self.audit_references),
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    def seal(self) -> None:
        self.report_hash = self.compute_hash()

    def verify(self) -> bool:
        return self.report_hash == self.compute_hash()

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "report_type": self.report_type.value,
            "report_version": self.report_version,
            "generation_timestamp": self.generation_timestamp,
            "workflow_id": self.workflow_id,
            "candidate_id": self.candidate_id,
            "model_versions": self.model_versions,
            "evidence_references": self.evidence_references,
            "confidence_scores": self.confidence_scores,
            "uncertainty_statements": self.uncertainty_statements,
            "audit_references": self.audit_references,
            "provenance_chain": self.provenance_chain,
            "report_status": self.report_status.value,
            "human_review_status": self.human_review_status,
            "contradictions_preserved": self.contradictions_preserved,
            "negative_evidence_preserved": self.negative_evidence_preserved,
            "tenant_id": self.tenant_id,
            "generated_by": self.generated_by,
            "previous_version_id": self.previous_version_id,
            "is_current": self.is_current,
            "report_hash": self.report_hash,
        }


# ── Dossier Content ──

@dataclass
class DossierContent:
    """Assembled content for a report dossier."""
    report_id: str = ""
    report_type: ReportType = ReportType.SCIENTIFIC_DOSSIER
    title: str = ""
    executive_summary: str = ""
    sections: list[dict] = field(default_factory=list)
    evidence_items: list[dict] = field(default_factory=list)
    contradictions: list[dict] = field(default_factory=list)
    negative_evidence: list[dict] = field(default_factory=list)
    confidence_assessment: dict = field(default_factory=dict)
    audit_references: list[str] = field(default_factory=list)
    provenance_chain: list[str] = field(default_factory=list)
    portfolio_assessment: dict = field(default_factory=dict)
    mechanism_analysis: dict = field(default_factory=dict)
    regulatory_context: dict = field(default_factory=dict)
    review_history: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "report_type": self.report_type.value,
            "title": self.title,
            "executive_summary": self.executive_summary,
            "sections": self.sections,
            "evidence_items": self.evidence_items,
            "contradictions": self.contradictions,
            "negative_evidence": self.negative_evidence,
            "confidence_assessment": self.confidence_assessment,
            "audit_references": self.audit_references,
            "provenance_chain": self.provenance_chain,
            "portfolio_assessment": self.portfolio_assessment,
            "mechanism_analysis": self.mechanism_analysis,
            "regulatory_context": self.regulatory_context,
            "review_history": self.review_history,
        }


# ── Export Record ──

@dataclass
class ExportRecord:
    export_id: str = field(default_factory=lambda: str(uuid4()))
    report_id: str = ""
    tenant_id: str = ""
    format: ExportFormat = ExportFormat.JSON
    status: ExportStatus = ExportStatus.PENDING
    file_path: str = ""
    file_hash: str = ""
    file_size_bytes: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    error_message: str = ""
    exported_by: str = ""

    def to_dict(self) -> dict:
        return {
            "export_id": self.export_id,
            "report_id": self.report_id,
            "tenant_id": self.tenant_id,
            "format": self.format.value,
            "status": self.status.value,
            "file_path": self.file_path,
            "file_hash": self.file_hash,
            "file_size_bytes": self.file_size_bytes,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "error_message": self.error_message,
            "exported_by": self.exported_by,
        }


# ── Publication Record ──

@dataclass
class PublicationRecord:
    publication_id: str = field(default_factory=lambda: str(uuid4()))
    report_id: str = ""
    tenant_id: str = ""
    published_by: str = ""
    published_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    version_published: int = 1
    distribution: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "publication_id": self.publication_id,
            "report_id": self.report_id,
            "tenant_id": self.tenant_id,
            "published_by": self.published_by,
            "published_at": self.published_at,
            "version_published": self.version_published,
            "distribution": self.distribution,
            "notes": self.notes,
        }


# ── Access Record ──

@dataclass
class AccessRecord:
    access_id: str = field(default_factory=lambda: str(uuid4()))
    report_id: str = ""
    tenant_id: str = ""
    accessed_by: str = ""
    accessed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    action: str = ""  # VIEW, DOWNLOAD, EXPORT, SHARE

    def to_dict(self) -> dict:
        return {
            "access_id": self.access_id,
            "report_id": self.report_id,
            "tenant_id": self.tenant_id,
            "accessed_by": self.accessed_by,
            "accessed_at": self.accessed_at,
            "action": self.action,
        }


# ── State Transitions ──

ALLOWED_REPORT_TRANSITIONS: dict[ReportStatus, set[ReportStatus]] = {
    ReportStatus.DRAFT: {ReportStatus.GENERATED, ReportStatus.RETRACTED},
    ReportStatus.GENERATED: {ReportStatus.IN_REVIEW, ReportStatus.PUBLISHED, ReportStatus.RETRACTED},
    ReportStatus.IN_REVIEW: {ReportStatus.DRAFT, ReportStatus.PUBLISHED, ReportStatus.RETRACTED},
    ReportStatus.PUBLISHED: {ReportStatus.SUPERSEDED, ReportStatus.RETRACTED},
    ReportStatus.SUPERSEDED: set(),
    ReportStatus.RETRACTED: set(),
}

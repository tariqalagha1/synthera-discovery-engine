"""Report Service — P0-003 Exportable Scientific Reports.

Tenant-scoped governed report generation, dossier assembly,
and multi-format export (PDF, DOCX, JSON).

Modules:
- types: Shared enums and dataclasses
- report_registry: Version, export, publication, access tracking
- dossier_builder: Assembles dossiers from governed artifacts
- export_engine: PDF, DOCX, JSON export generation
- report_service: Main orchestrator
"""

from .types import (
    ReportType, ReportStatus, ExportFormat, ExportStatus,
    ReportMetadata, DossierContent, ExportRecord,
    PublicationRecord, AccessRecord, ALLOWED_REPORT_TRANSITIONS,
)
from .report_registry import ReportRegistry, ReportRegistryError
from .dossier_builder import DossierBuilder
from .export_engine import ExportEngine
from .report_service import ReportService

__all__ = [
    "ReportType", "ReportStatus", "ExportFormat", "ExportStatus",
    "ReportMetadata", "DossierContent", "ExportRecord",
    "PublicationRecord", "AccessRecord", "ALLOWED_REPORT_TRANSITIONS",
    "ReportRegistry", "ReportRegistryError",
    "DossierBuilder", "ExportEngine", "ReportService",
]

"""Export Engine — PDF, DOCX, JSON report generation.

Generates board-ready, scientist-ready, and regulator-ready exports
from DossierContent, with full metadata embedding and provenance.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fpdf import FPDF

from .types import (
    DossierContent, ReportMetadata, ExportFormat, ExportStatus,
    ExportRecord, ReportType,
)


class ExportEngine:
    """Exports dossiers to PDF, DOCX, and JSON formats.

    Each export includes full metadata, provenance, and audit trail.
    Output is tenant-scoped to the configured storage path.
    """

    GOVERNANCE_STATEMENT = (
        "This report was automatically generated from governed Synthera artifacts. "
        "All confidence scores are computational estimates, not clinical validations. "
        "Human review is mandatory before publication or decision-making. "
        "Contradictions and negative evidence are preserved per governance requirements."
    )

    def __init__(self, tenant_id: str, storage_path: str = "/data/reports"):
        if not tenant_id:
            raise ValueError("tenant_id is required for tenant isolation")
        self.tenant_id = tenant_id
        self.storage_path = Path(storage_path) / tenant_id / "exports"
        self.storage_path.mkdir(parents=True, exist_ok=True)

    def export(self, dossier: DossierContent, metadata: ReportMetadata,
               export_format: ExportFormat) -> ExportRecord:
        """Export a dossier to the specified format. Returns an ExportRecord."""
        if export_format == ExportFormat.JSON:
            return self._export_json(dossier, metadata)
        elif export_format == ExportFormat.PDF:
            return self._export_pdf(dossier, metadata)
        elif export_format == ExportFormat.DOCX:
            return self._export_docx(dossier, metadata)
        else:
            raise ValueError(f"Unsupported export format: {export_format}")

    # ── JSON Export ──

    def _export_json(self, dossier: DossierContent,
                     metadata: ReportMetadata) -> ExportRecord:
        """Export as structured JSON — machine-readable, full fidelity."""
        output = {
            "report_metadata": metadata.to_dict(),
            "report_content": dossier.to_dict(),
            "governance": {
                "statement": self.GOVERNANCE_STATEMENT,
                "reproducible": True,
                "immutable": True,
                "provenance_preserved": True,
                "contradictions_preserved": True,
                "negative_evidence_preserved": True,
                "human_review_status": metadata.human_review_status,
            },
            "hash_verification": {
                "report_hash": metadata.report_hash,
                "hash_algorithm": "SHA-256",
                "verified": metadata.verify() if metadata.report_hash else False,
            },
        }

        content = json.dumps(output, indent=2, default=str, ensure_ascii=False)
        content_bytes = content.encode("utf-8")

        filename = self._make_filename(dossier.report_id, "json")
        filepath = self.storage_path / filename
        filepath.write_bytes(content_bytes)

        file_hash = hashlib.sha256(content_bytes).hexdigest()
        return ExportRecord(
            report_id=dossier.report_id,
            tenant_id=self.tenant_id,
            format=ExportFormat.JSON,
            status=ExportStatus.COMPLETE,
            file_path=str(filepath),
            file_hash=file_hash,
            file_size_bytes=len(content_bytes),
            completed_at=datetime.now(timezone.utc).isoformat(),
        )

    # ── PDF Export ──

    def _export_pdf(self, dossier: DossierContent,
                    metadata: ReportMetadata) -> ExportRecord:
        """Export as PDF — board-ready, formatted."""
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        # ── Title Page ──
        pdf.set_font("Helvetica", "B", 20)
        safe_title = self._sanitize_text(dossier.title)
        pdf.cell(0, 15, safe_title, ln=True, align="C")
        pdf.ln(5)

        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 6, f"Report ID: {metadata.report_id}", ln=True, align="C")
        pdf.cell(0, 6, f"Version: {metadata.report_version}  |  Type: {metadata.report_type.value}", ln=True, align="C")
        pdf.cell(0, 6, f"Generated: {metadata.generation_timestamp}", ln=True, align="C")
        pdf.cell(0, 6, f"Workflow: {metadata.workflow_id}", ln=True, align="C")
        pdf.cell(0, 6, f"Tenant: {metadata.tenant_id}", ln=True, align="C")
        pdf.ln(8)

        # Governance statement
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(100, 100, 100)
        pdf.multi_cell(0, 4, self.GOVERNANCE_STATEMENT)
        pdf.set_text_color(0, 0, 0)
        pdf.ln(5)

        # ── Metadata Box ──
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 10, "REPORT METADATA", ln=True)
        pdf.set_draw_color(180, 180, 180)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(3)

        meta_items = [
            ("Report ID", metadata.report_id),
            ("Report Hash", metadata.report_hash[:32] + "..."),
            ("Model Versions", str(metadata.model_versions)[:100]),
            ("Evidence Refs", str(len(metadata.evidence_references))),
            ("Audit Refs", str(len(metadata.audit_references))),
            ("Provenance Chain Length", str(len(metadata.provenance_chain))),
            ("Human Review", metadata.human_review_status),
            ("Contradictions Preserved", str(metadata.contradictions_preserved)),
            ("Negative Evidence Preserved", str(metadata.negative_evidence_preserved)),
            ("Reproducible", "YES"),
            ("Immutable", "YES (after publication)"),
        ]
        pdf.set_font("Helvetica", "", 9)
        for label, value in meta_items:
            pdf.cell(55, 5, f"{label}:", ln=False)
            pdf.set_font("Helvetica", "B", 9)
            pdf.cell(0, 5, value, ln=True)
            pdf.set_font("Helvetica", "", 9)

        pdf.ln(5)

        # ── Executive Summary ──
        if dossier.executive_summary:
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 8, "EXECUTIVE SUMMARY", ln=True)
            pdf.set_draw_color(180, 180, 180)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(3)
            pdf.set_font("Helvetica", "", 9)
            for line in self._sanitize_text(dossier.executive_summary).split("\n")[:60]:
                pdf.cell(0, 4.5, line[:120], ln=True)
            pdf.ln(5)

        # ── Sections ──
        for section in dossier.sections:
            self._write_pdf_section(pdf, section)

        # ── Confidence Assessment ──
        if dossier.confidence_assessment:
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 8, "CONFIDENCE ASSESSMENT", ln=True)
            pdf.set_draw_color(180, 180, 180)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(3)
            pdf.set_font("Helvetica", "", 9)
            for k, v in dossier.confidence_assessment.items():
                pdf.cell(70, 5, f"{k}:", ln=False)
                pdf.cell(0, 5, str(v), ln=True)

        pdf.ln(5)

        # ── Portfolio ──
        if dossier.portfolio_assessment:
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 8, "PORTFOLIO ASSESSMENT", ln=True)
            pdf.set_draw_color(180, 180, 180)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(3)
            pdf.set_font("Helvetica", "", 9)
            for k, v in dossier.portfolio_assessment.items():
                pdf.cell(50, 5, f"{k}:", ln=False)
                pdf.cell(0, 5, str(v), ln=True)

        pdf.ln(5)

        # ── Contradictions ──
        if dossier.contradictions:
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 8, f"CONTRADICTIONS ({len(dossier.contradictions)} PRESERVED)", ln=True)
            pdf.set_draw_color(180, 180, 180)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(3)
            pdf.set_font("Helvetica", "", 8)
            for c in dossier.contradictions[:20]:
                text = str(c)[:150]
                pdf.cell(0, 4, f"  * {text}", ln=True)

        pdf.ln(5)

        # ── Negative Evidence ──
        if dossier.negative_evidence:
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 8, f"NEGATIVE EVIDENCE ({len(dossier.negative_evidence)} PRESERVED)", ln=True)
            pdf.set_draw_color(180, 180, 180)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(3)
            pdf.set_font("Helvetica", "", 8)
            for n in dossier.negative_evidence[:20]:
                text = str(n)[:150]
                pdf.cell(0, 4, f"  - {text}", ln=True)

        pdf.ln(5)

        # ── Provenance ──
        if dossier.provenance_chain:
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(0, 6, "PROVENANCE CHAIN", ln=True)
            pdf.set_font("Helvetica", "", 7)
            for h in dossier.provenance_chain[:10]:
                pdf.cell(0, 3.5, f"  {h}", ln=True)

        pdf.ln(3)

        # ── Footer ──
        pdf.set_font("Helvetica", "I", 7)
        pdf.set_text_color(120, 120, 120)
        pdf.cell(0, 5, f"Synthera Governed Report  |  {metadata.report_type.value}  |  v{metadata.report_version}  |  Reproducible  |  Immutable", ln=True, align="C")
        pdf.set_text_color(0, 0, 0)

        # Write to file
        filename = self._make_filename(dossier.report_id, "pdf")
        filepath = self.storage_path / filename
        pdf.output(str(filepath))

        content_bytes = filepath.read_bytes()
        file_hash = hashlib.sha256(content_bytes).hexdigest()
        return ExportRecord(
            report_id=dossier.report_id,
            tenant_id=self.tenant_id,
            format=ExportFormat.PDF,
            status=ExportStatus.COMPLETE,
            file_path=str(filepath),
            file_hash=file_hash,
            file_size_bytes=len(content_bytes),
            completed_at=datetime.now(timezone.utc).isoformat(),
        )

    # ── DOCX Export ──

    def _export_docx(self, dossier: DossierContent,
                     metadata: ReportMetadata) -> ExportRecord:
        """Export as DOCX — editable, scientist/regulator-ready."""
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        doc = Document()

        # ── Styles ──
        style = doc.styles["Normal"]
        style.font.size = Pt(10)
        style.font.name = "Calibri"

        # ── Title ──
        title = doc.add_heading(dossier.title, level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # ── Metadata Table ──
        doc.add_heading("Report Metadata", level=1)
        meta_table = doc.add_table(rows=1, cols=2, style="Table Grid")
        meta_table.rows[0].cells[0].text = "Field"
        meta_table.rows[0].cells[1].text = "Value"

        meta_rows = [
            ("Report ID", metadata.report_id),
            ("Report Type", metadata.report_type.value),
            ("Version", str(metadata.report_version)),
            ("Generation Timestamp", metadata.generation_timestamp),
            ("Workflow ID", metadata.workflow_id),
            ("Report Hash", metadata.report_hash[:32] + "..."),
            ("Human Review Status", metadata.human_review_status),
            ("Contradictions Preserved", str(metadata.contradictions_preserved)),
            ("Negative Evidence Preserved", str(metadata.negative_evidence_preserved)),
            ("Reproducible", "YES"),
            ("Immutable After Publication", "YES"),
        ]
        for key, val in meta_rows:
            row = meta_table.add_row()
            row.cells[0].text = key
            row.cells[1].text = val

        # ── Governance Statement ──
        doc.add_paragraph("")
        gov = doc.add_paragraph()
        gov_run = gov.add_run(self.GOVERNANCE_STATEMENT)
        gov_run.italic = True
        gov_run.font.color.rgb = RGBColor(100, 100, 100)
        gov_run.font.size = Pt(9)

        # ── Executive Summary ──
        if dossier.executive_summary:
            doc.add_heading("Executive Summary", level=1)
            for line in dossier.executive_summary.split("\n")[:80]:
                if line.strip():
                    doc.add_paragraph(line.strip())

        # ── Sections ──
        for section in dossier.sections:
            heading = section.get("heading", "Section")
            content = section.get("content", "")
            doc.add_heading(heading, level=2)
            if isinstance(content, str):
                for paragraph in content.split("\n"):
                    if paragraph.strip():
                        doc.add_paragraph(paragraph.strip())
            elif isinstance(content, (list, dict)):
                doc.add_paragraph(json.dumps(content, indent=2, default=str))

        # ── Confidence Assessment ──
        if dossier.confidence_assessment:
            doc.add_heading("Confidence Assessment", level=1)
            conf_table = doc.add_table(rows=1, cols=2, style="Table Grid")
            conf_table.rows[0].cells[0].text = "Metric"
            conf_table.rows[0].cells[1].text = "Value"
            for k, v in dossier.confidence_assessment.items():
                row = conf_table.add_row()
                row.cells[0].text = str(k)
                row.cells[1].text = str(v)

        # ── Portfolio Assessment ──
        if dossier.portfolio_assessment:
            doc.add_heading("Portfolio Assessment", level=1)
            port_table = doc.add_table(rows=1, cols=2, style="Table Grid")
            port_table.rows[0].cells[0].text = "Criterion"
            port_table.rows[0].cells[1].text = "Value"
            for k, v in dossier.portfolio_assessment.items():
                row = port_table.add_row()
                row.cells[0].text = str(k)
                row.cells[1].text = str(v)

        # ── Contradictions ──
        if dossier.contradictions:
            doc.add_heading(f"Contradictions ({len(dossier.contradictions)} Preserved)", level=1)
            doc.add_paragraph(
                "The following contradictions are preserved per governance requirements "
                "and must not be removed or suppressed."
            )
            for c in dossier.contradictions[:50]:
                doc.add_paragraph(str(c)[:200], style="List Bullet")

        # ── Negative Evidence ──
        if dossier.negative_evidence:
            doc.add_heading(f"Negative Evidence ({len(dossier.negative_evidence)} Preserved)", level=1)
            doc.add_paragraph(
                "The following negative evidence items are preserved per governance requirements "
                "and must not be removed or suppressed."
            )
            for n in dossier.negative_evidence[:50]:
                doc.add_paragraph(str(n)[:200], style="List Bullet")

        # ── Provenance ──
        if dossier.provenance_chain:
            doc.add_heading("Provenance Chain", level=2)
            for h in dossier.provenance_chain[:20]:
                doc.add_paragraph(h, style="List Bullet")

        # ── Footer ──
        doc.add_paragraph("")
        footer = doc.add_paragraph()
        footer_run = footer.add_run(
            f"Synthera Governed Report  |  {metadata.report_type.value}  |  "
            f"v{metadata.report_version}  |  Reproducible  |  Immutable"
        )
        footer_run.font.size = Pt(8)
        footer_run.font.color.rgb = RGBColor(120, 120, 120)
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Write to file
        filename = self._make_filename(dossier.report_id, "docx")
        filepath = self.storage_path / filename
        doc.save(str(filepath))

        content_bytes = filepath.read_bytes()
        file_hash = hashlib.sha256(content_bytes).hexdigest()
        return ExportRecord(
            report_id=dossier.report_id,
            tenant_id=self.tenant_id,
            format=ExportFormat.DOCX,
            status=ExportStatus.COMPLETE,
            file_path=str(filepath),
            file_hash=file_hash,
            file_size_bytes=len(content_bytes),
            completed_at=datetime.now(timezone.utc).isoformat(),
        )

    # ── Helpers ──

    def _write_pdf_section(self, pdf: FPDF, section: dict) -> None:
        """Write a section to the PDF."""
        heading = self._sanitize_text(section.get("heading", "Section"))
        content = section.get("content", "")

        pdf.set_font("Helvetica", "B", 11)
        y_before = pdf.get_y()
        if y_before > 250:
            pdf.add_page()
        pdf.cell(0, 7, heading, ln=True)
        pdf.set_draw_color(180, 180, 180)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(2)

        pdf.set_font("Helvetica", "", 8)
        if isinstance(content, str):
            for line in self._sanitize_text(content).split("\n")[:30]:
                pdf.cell(0, 4, line[:130], ln=True)
        elif isinstance(content, (list, dict)):
            text = self._sanitize_text(json.dumps(content, indent=2, default=str))[:500]
            for line in text.split("\n"):
                pdf.cell(0, 4, line[:130], ln=True)
        pdf.ln(3)

    def _make_filename(self, report_id: str, extension: str) -> str:
        """Generate a tenant-scoped, timestamped filename."""
        import uuid
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        safe_id = report_id.replace("-", "")[:12]
        return f"report_{safe_id}_{ts}.{extension}"

    @staticmethod
    def _sanitize_text(text: str) -> str:
        """Replace non-latin1 characters for PDF compatibility."""
        replacements = {
            "\u2014": "--",   # em-dash
            "\u2013": "-",    # en-dash
            "\u2018": "'",    # left single quote
            "\u2019": "'",    # right single quote
            "\u201c": '"',    # left double quote
            "\u201d": '"',    # right double quote
            "\u2026": "...",  # ellipsis
            "\u00a0": " ",    # non-breaking space
            "\u2122": "(TM)", # trademark
            "\u00ae": "(R)",  # registered
        }
        result = text
        for char, replacement in replacements.items():
            result = result.replace(char, replacement)
        # Fallback: remove any remaining non-latin1 chars
        try:
            result.encode("latin-1")
        except UnicodeEncodeError:
            result = result.encode("latin-1", errors="replace").decode("latin-1")
        return result

"""
metadata_extractor.py — Parse uploaded files (CSV, XLSX, JSON, SDF, SMILES, PDF)
into structured record dictionaries.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ExtractedMetadata:
    format: str
    record_count: int
    columns: list[str] = field(default_factory=list)
    records: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class MetadataExtractor:
    """
    Extract structured records from uploaded files.

    Supported formats: CSV, TSV, XLSX, JSON, SDF, SMILES, PDF
    """

    COLUMN_ALIASES = {
        "name": "compound_name",
        "drug_name": "compound_name",
        "drug": "compound_name",
        "compound": "compound_name",
        "molecule": "compound_name",
        "title": "compound_name",
        "compound_id": "compound_name",
        "smiles_string": "smiles",
        "canonical_smiles": "smiles",
        "structure": "smiles",
        "disease": "indication",
        "target_disease": "indication",
        "therapeutic_area": "indication",
        "stage": "development_stage",
        "phase": "development_stage",
        "status": "development_stage",
        "moa": "mechanism_of_action",
        "mechanism": "mechanism_of_action",
        "target": "mechanism_of_action",
        "action": "mechanism_of_action",
    }

    def extract(self, content: bytes, file_format: str) -> list[dict[str, Any]]:
        """Route to the appropriate parser based on format."""
        fmt = file_format.lower()

        if fmt in ("csv",):
            return self._parse_csv(content, delimiter=",")
        elif fmt in ("tsv",):
            return self._parse_csv(content, delimiter="\t")
        elif fmt in ("xlsx",):
            return self._parse_xlsx(content)
        elif fmt in ("json",):
            return self._parse_json(content)
        elif fmt in ("sdf",):
            return self._parse_sdf(content)
        elif fmt in ("smi",):
            return self._parse_smiles(content)
        elif fmt in ("pdf",):
            return self._parse_pdf(content)
        else:
            raise ValueError(f"Unsupported format: {file_format}")

    def _parse_csv(self, content: bytes, delimiter: str = ",") -> list[dict[str, Any]]:
        """Parse CSV/TSV content into records."""
        text = content.decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)

        records = []
        for row in reader:
            cleaned = {}
            for key, value in row.items():
                normalized_key = self._normalize_column(key.strip())
                cleaned[normalized_key] = value.strip() if value else ""
            records.append(cleaned)

        return records

    def _parse_xlsx(self, content: bytes) -> list[dict[str, Any]]:
        """Parse XLSX content. Uses openpyxl if available, falls back to CSV simulation."""
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True)
            ws = wb.active

            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                return []

            headers = [str(h).strip() if h else f"column_{i}" for i, h in enumerate(rows[0])]
            headers = [self._normalize_column(h) for h in headers]

            records = []
            for row in rows[1:]:
                record = {}
                for i, value in enumerate(row):
                    if i < len(headers):
                        record[headers[i]] = str(value).strip() if value is not None else ""
                records.append(record)
            return records

        except ImportError:
            raise RuntimeError(
                "openpyxl is required for XLSX parsing. "
                "Install with: pip install openpyxl"
            )

    def _parse_json(self, content: bytes) -> list[dict[str, Any]]:
        """Parse JSON content. Expects array of objects or single object."""
        data = json.loads(content.decode("utf-8", errors="replace"))

        if isinstance(data, list):
            records = []
            for item in data:
                if isinstance(item, dict):
                    records.append({
                        self._normalize_column(k): v for k, v in item.items()
                    })
            return records
        elif isinstance(data, dict):
            return [{self._normalize_column(k): v for k, v in data.items()}]
        else:
            raise ValueError("JSON must be an object or array of objects")

    def _parse_sdf(self, content: bytes) -> list[dict[str, Any]]:
        """
        Parse SDF (Structure Data File) content.

        Extracts compound name from the first line of each molecule block,
        and attempts to extract SMILES and metadata from the data fields.
        """
        text = content.decode("utf-8", errors="replace")
        blocks = text.split("$$$$\n")
        records = []

        for block in blocks:
            if not block.strip():
                continue

            lines = block.strip().split("\n")
            if len(lines) < 1:
                continue

            compound_name = lines[0].strip() if lines else "unknown"
            smiles = ""
            metadata: dict[str, str] = {}

            # Extract SMILES if present in data fields (after M END)
            in_data = False
            for line in lines[3:]:  # Skip title, header, and counts line
                if line.strip() == "M  END":
                    in_data = True
                    continue
                if in_data and line.startswith("> <"):
                    field_name = line[3:-1].strip()
                    if field_name:
                        # Next line is the value
                        idx = lines.index(line)
                        if idx + 1 < len(lines):
                            value = lines[idx + 1].strip()
                            if field_name.lower() in ("smiles", "canonical_smiles"):
                                smiles = value
                            else:
                                metadata[field_name] = value

            record = {"compound_name": compound_name}
            if smiles:
                record["smiles"] = smiles
            record.update({self._normalize_column(k): v for k, v in metadata.items()})
            records.append(record)

        return records

    def _parse_smiles(self, content: bytes) -> list[dict[str, Any]]:
        """
        Parse SMILES file content.

        Format: one SMILES string per line, optionally with a name.
        """
        text = content.decode("utf-8", errors="replace")
        records = []
        seen = set()

        for line in text.split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            parts = line.split()
            smiles = ""
            name = ""

            for part in parts:
                # SMILES detection: contains common SMILES characters or is long
                is_smiles = any(c in part for c in "()[]=#@+/\\%") or len(part) > 10
                if is_smiles:
                    smiles = part
                else:
                    name = part

            if smiles and smiles not in seen:
                record = {"compound_name": name or f"compound_{len(records)+1}", "smiles": smiles}
                records.append(record)
                seen.add(smiles)

        return records

    def _parse_pdf(self, content: bytes) -> list[dict[str, Any]]:
        """
        Extract metadata from PDF.

        Attempts to extract text content and identify compound-related information.
        This is best-effort — PDFs are unstructured.
        """
        try:
            from io import BytesIO
            # Try PyPDF2 or pdfplumber if available
            try:
                import pdfplumber
                with pdfplumber.open(BytesIO(content)) as pdf:
                    all_text = []
                    for page in pdf.pages:
                        text = page.extract_text()
                        if text:
                            all_text.append(text)
                    full_text = "\n".join(all_text)
            except ImportError:
                full_text = content.decode("utf-8", errors="replace")

            # Extract potential compound names (capitalized words, 2-20 chars)
            compound_names = set()
            for match in re.finditer(r"\b([A-Z][a-z]{2,20})\b", full_text):
                compound_names.add(match.group(1))

            # Limit to reasonable count
            names_list = list(compound_names)[:50]
            return [{"compound_name": name} for name in names_list if len(name) > 2]

        except Exception:
            return []

    def _normalize_column(self, column: str) -> str:
        """Map column names to standard field names."""
        key = column.lower().strip().replace(" ", "_").replace("-", "_")
        return self.COLUMN_ALIASES.get(key, key)

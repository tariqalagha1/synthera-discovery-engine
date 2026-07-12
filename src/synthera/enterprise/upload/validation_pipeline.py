"""
validation_pipeline.py — Validate uploaded records against mandatory fields,
recommended fields, and compound integrity rules.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class IssueSeverity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass
class ValidationIssue:
    severity: IssueSeverity
    field: str
    message: str
    record_index: int
    suggested_fix: str = ""


@dataclass
class ValidationReport:
    total_records: int = 0
    valid_records: int = 0
    warning_records: int = 0
    error_records: int = 0
    issues: list[ValidationIssue] = field(default_factory=list)
    completeness: float = 0.0
    format_errors: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_records": self.total_records,
            "valid_records": self.valid_records,
            "warning_records": self.warning_records,
            "error_records": self.error_records,
            "issues": [
                {"severity": i.severity.value, "field": i.field,
                 "message": i.message, "record_index": i.record_index,
                 "suggested_fix": i.suggested_fix}
                for i in self.issues
            ],
            "completeness": self.completeness,
            "format_errors": self.format_errors,
        }


class ValidationPipeline:
    """
    Validation rules engine for uploaded compound data.

    Checks:
    - Mandatory fields present and non-empty
    - Recommended fields present (warn if missing)
    - SMILES strings are syntactically valid
    - Compound names are not empty/whitespace-only
    - Development stage is a recognized value
    - Duplicate records within the upload batch
    """

    VALID_DEVELOPMENT_STAGES = {
        "discovery", "preclinical", "phase_i", "phase_ii", "phase_iii",
        "approved", "marketed", "shelved", "failed", "terminated",
        "phase 1", "phase 2", "phase 3", "phase i", "phase ii", "phase iii",
        "ind", "nda", "ind-enabling",
    }

    MANDATORY_FIELDS = ["compound_name"]
    RECOMMENDED_FIELDS = ["smiles", "indication", "development_stage", "mechanism_of_action"]

    def validate(self, records: list[dict[str, Any]]) -> ValidationReport:
        """
        Validate a list of records.

        Returns a ValidationReport with issues, counts, and completeness.
        """
        report = ValidationReport()
        report.total_records = len(records)

        seen_compounds: set[str] = set()

        for idx, record in enumerate(records):
            record_has_error = False
            record_has_warning = False

            # Mandatory fields
            for field in self.MANDATORY_FIELDS:
                value = record.get(field)
                if value is None or (isinstance(value, str) and not value.strip()):
                    report.issues.append(ValidationIssue(
                        severity=IssueSeverity.ERROR,
                        field=field,
                        message=f"Missing mandatory field: {field}",
                        record_index=idx,
                        suggested_fix=f"Provide a value for {field}",
                    ))
                    record_has_error = True

            # Recommended fields
            for field in self.RECOMMENDED_FIELDS:
                value = record.get(field)
                if value is None or (isinstance(value, str) and not value.strip()):
                    report.issues.append(ValidationIssue(
                        severity=IssueSeverity.WARNING,
                        field=field,
                        message=f"Recommended field missing: {field}",
                        record_index=idx,
                        suggested_fix=f"Provide a value for {field} to improve evidence quality",
                    ))
                    record_has_warning = True

            # SMILES validation
            smiles = record.get("smiles", "")
            if smiles and isinstance(smiles, str) and smiles.strip():
                if not self._validate_smiles_syntax(smiles.strip()):
                    report.issues.append(ValidationIssue(
                        severity=IssueSeverity.ERROR,
                        field="smiles",
                        message=f"Invalid SMILES syntax: {smiles[:50]}",
                        record_index=idx,
                        suggested_fix="Check SMILES string for balanced parentheses and valid atom symbols",
                    ))
                    record_has_error = True
                    report.format_errors += 1

            # Duplicate detection within batch
            compound_name = str(record.get("compound_name", "")).lower().strip()
            if compound_name:
                if compound_name in seen_compounds:
                    report.issues.append(ValidationIssue(
                        severity=IssueSeverity.WARNING,
                        field="compound_name",
                        message=f"Duplicate compound name: {record.get('compound_name')}",
                        record_index=idx,
                        suggested_fix="Remove duplicate or merge records",
                    ))
                    record_has_warning = True
                seen_compounds.add(compound_name)

            # Development stage validation
            dev_stage = str(record.get("development_stage", "")).lower().strip()
            if dev_stage and dev_stage not in self.VALID_DEVELOPMENT_STAGES:
                report.issues.append(ValidationIssue(
                    severity=IssueSeverity.WARNING,
                    field="development_stage",
                    message=f"Unrecognized development stage: {record.get('development_stage')}",
                    record_index=idx,
                    suggested_fix=f"Use one of: {', '.join(sorted(self.VALID_DEVELOPMENT_STAGES))}",
                ))
                record_has_warning = True

            # Count
            if record_has_error:
                report.error_records += 1
            elif record_has_warning:
                report.warning_records += 1
            else:
                report.valid_records += 1

        # Compute completeness
        total_fields = len(self.MANDATORY_FIELDS) + len(self.RECOMMENDED_FIELDS)
        total_checks = report.total_records * total_fields if report.total_records > 0 else 1
        missing = report.error_records * len(self.MANDATORY_FIELDS) + report.warning_records
        report.completeness = round(max(0.0, 1.0 - (missing / total_checks)), 2)

        return report

    @staticmethod
    def _validate_smiles_syntax(smiles: str) -> bool:
        """
        Basic SMILES syntax validation.

        Checks:
        - Contains only valid SMILES characters
        - Has balanced parentheses
        - Not empty
        """
        if not smiles:
            return False

        # Check for balanced parentheses
        depth = 0
        for char in smiles:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            if depth < 0:
                return False

        if depth != 0:
            return False

        # Check for valid SMILES characters (basic set)
        valid_chars = set("BCNOPSFbcnopsfI1234567890[]()=#@+-./\\%HhLlRr")
        for char in smiles:
            if char not in valid_chars and not char.isalpha():
                # Allow some flexibility for complex SMILES
                if char not in ".,:;'\" \t":
                    return False

        return True

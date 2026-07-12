"""Schema Normalization Engine — VS-0010.

Normalizes external source records into Synthera's internal evidence schema.
Each source domain has a normalization profile that maps source fields
to canonical Synthera fields with transformation rules.

Normalization is versioned — transformations are traceable.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import uuid4

from synthera.enterprise.integration import SourceDomain


class NormalizationStatus(str, Enum):
    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


@dataclass
class NormalizedRecord:
    record_id: str = field(default_factory=lambda: str(uuid4()))
    source_id: str = ""
    source_record_id: str = ""
    domain: SourceDomain = SourceDomain.LITERATURE
    normalized_data: dict = field(default_factory=dict)
    transformations_applied: list[str] = field(default_factory=list)
    normalization_version: str = "1.0"
    normalized_at: datetime = field(default_factory=datetime.utcnow)
    status: NormalizationStatus = NormalizationStatus.SUCCESS
    errors: list[str] = field(default_factory=list)


@dataclass
class NormalizationProfile:
    """Maps external source fields to canonical Synthera fields."""
    profile_id: str
    source_id: str
    domain: SourceDomain
    field_mappings: dict[str, str]  # source_field → synthera_field
    transformations: dict[str, str]  # field → transformation (e.g., "lowercase", "date_iso")
    required_fields: list[str] = field(default_factory=list)
    version: str = "1.0"


class NormalizationError(Exception):
    pass


class SchemaNormalizationEngine:
    """Normalizes external records into Synthera's canonical schema.

    Each source gets a normalization profile. Missing fields are flagged.
    Transformations are recorded for auditability.
    """

    # Standard normalization profiles per domain
    DOMAIN_PROFILES = {
        SourceDomain.LITERATURE: NormalizationProfile(
            profile_id="PROF-LIT-001",
            source_id="*",
            domain=SourceDomain.LITERATURE,
            field_mappings={
                "title": "title",
                "abstract": "abstract",
                "publication_date": "publication_date",
                "authors": "authors",
                "journal": "journal",
                "doi": "doi",
                "pmid": "pmid",
                "pmcid": "pmcid",
            },
            transformations={
                "publication_date": "to_iso_date",
                "title": "strip_whitespace",
                "abstract": "strip_whitespace",
            },
            required_fields=["title", "publication_date"],
        ),
        SourceDomain.CLINICAL_TRIALS: NormalizationProfile(
            profile_id="PROF-CT-001",
            source_id="*",
            domain=SourceDomain.CLINICAL_TRIALS,
            field_mappings={
                "nct_id": "trial_id",
                "brief_title": "title",
                "brief_summary": "description",
                "phase": "phase",
                "status": "status",
                "condition": "condition",
                "intervention": "intervention",
                "start_date": "start_date",
                "completion_date": "completion_date",
            },
            transformations={
                "start_date": "to_iso_date",
                "completion_date": "to_iso_date",
            },
            required_fields=["nct_id", "brief_title"],
        ),
        SourceDomain.MOLECULAR: NormalizationProfile(
            profile_id="PROF-MOL-001",
            source_id="*",
            domain=SourceDomain.MOLECULAR,
            field_mappings={
                "molecule_chembl_id": "molecule_id",
                "pref_name": "name",
                "molecule_type": "type",
                "max_phase": "max_clinical_phase",
                "smiles": "smiles",
                "inchi_key": "inchi_key",
            },
            transformations={},
            required_fields=["molecule_chembl_id"],
        ),
        SourceDomain.BIOLOGICAL: NormalizationProfile(
            profile_id="PROF-BIO-001",
            source_id="*",
            domain=SourceDomain.BIOLOGICAL,
            field_mappings={
                "uniprot_id": "protein_id",
                "protein_name": "name",
                "gene_name": "gene",
                "organism": "organism",
                "function": "function",
                "pathway": "pathway",
            },
            transformations={},
            required_fields=["uniprot_id", "protein_name"],
        ),
        SourceDomain.REGULATORY: NormalizationProfile(
            profile_id="PROF-REG-001",
            source_id="*",
            domain=SourceDomain.REGULATORY,
            field_mappings={
                "application_number": "application_id",
                "sponsor_name": "sponsor",
                "drug_name": "drug_name",
                "active_ingredients": "active_ingredients",
                "approval_date": "approval_date",
                "indication": "indication",
            },
            transformations={"approval_date": "to_iso_date"},
            required_fields=["application_number", "drug_name"],
        ),
        SourceDomain.PHARMACOVIGILANCE: NormalizationProfile(
            profile_id="PROF-PV-001",
            source_id="*",
            domain=SourceDomain.PHARMACOVIGILANCE,
            field_mappings={
                "safetyreportid": "report_id",
                "drug_name": "drug_name",
                "reaction": "adverse_event",
                "serious": "is_serious",
                "report_date": "report_date",
                "reporter_country": "country",
            },
            transformations={"report_date": "to_iso_date"},
            required_fields=["safetyreportid", "drug_name", "reaction"],
        ),
    }

    def __init__(self):
        self._profiles: dict[str, NormalizationProfile] = {}
        self._normalized: list[NormalizedRecord] = []

    def get_profile(self, domain: SourceDomain) -> NormalizationProfile:
        profile = self.DOMAIN_PROFILES.get(domain)
        if profile is None:
            raise NormalizationError(f"No normalization profile for domain {domain}")
        return profile

    def normalize(self, source_id: str, domain: SourceDomain,
                  records: list[dict]) -> list[NormalizedRecord]:
        """Normalize a batch of records from an external source."""
        profile = self.get_profile(domain)
        results = []

        for record in records:
            nr = self._normalize_one(source_id, record, profile)
            results.append(nr)
            self._normalized.append(nr)

        return results

    def _normalize_one(self, source_id: str, record: dict,
                       profile: NormalizationProfile) -> NormalizedRecord:
        source_record_id = str(record.get(list(profile.field_mappings.keys())[0], ""))
        nr = NormalizedRecord(
            source_id=source_id,
            source_record_id=source_record_id,
            domain=profile.domain,
            normalization_version=profile.version,
        )

        # Apply field mappings
        for src_field, syn_field in profile.field_mappings.items():
            if src_field in record:
                nr.normalized_data[syn_field] = self._apply_transformation(
                    syn_field, record[src_field], profile
                )
                nr.transformations_applied.append(f"mapped:{src_field}→{syn_field}")

        # Check required fields
        for req_field in profile.required_fields:
            syn_field = profile.field_mappings.get(req_field, req_field)
            if syn_field not in nr.normalized_data:
                nr.errors.append(f"Missing required field: {req_field}")
                nr.status = NormalizationStatus.PARTIAL

        if nr.errors:
            nr.status = NormalizationStatus.PARTIAL

        return nr

    def _apply_transformation(self, field: str, value: str,
                              profile: NormalizationProfile) -> str:
        transform = profile.transformations.get(field, "")
        if transform == "to_iso_date":
            return self._to_iso_date(value)
        elif transform == "strip_whitespace":
            return str(value).strip()
        elif transform == "lowercase":
            return str(value).lower()
        return value

    def _to_iso_date(self, value: str) -> str:
        """Best-effort date normalization to ISO 8601."""
        import re
        v = str(value).strip()
        # Already ISO-ish
        if re.match(r'^\d{4}-\d{2}-\d{2}', v):
            return v[:10]
        # YYYYMMDD
        if re.match(r'^\d{8}$', v):
            return f"{v[:4]}-{v[4:6]}-{v[6:8]}"
        # YYYY
        if re.match(r'^\d{4}$', v):
            return f"{v}-01-01"
        return v

    def get_normalization_history(self, source_id: str) -> list[NormalizedRecord]:
        return [nr for nr in self._normalized if nr.source_id == source_id]

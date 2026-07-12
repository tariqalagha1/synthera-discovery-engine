"""Knowledge Registries — shared enums, dataclasses, and types.

Infrastructure domain. No architecture redesign. No schema modifications.
No control plane changes. Tenant-isolated. Append-only with SHA-256 chain.
"""

from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


# ── Entry Categories ──

class EntryCategory(str, Enum):
    DRUG_DISEASE_PAIR = "DRUG_DISEASE_PAIR"
    MECHANISM = "MECHANISM"
    BIOMARKER = "BIOMARKER"
    TARGET = "TARGET"
    PATHWAY = "PATHWAY"
    POPULATION_SIGNAL = "POPULATION_SIGNAL"
    SAFETY_SIGNAL = "SAFETY_SIGNAL"
    CONTRADICTION = "CONTRADICTION"
    NEGATIVE_EVIDENCE = "NEGATIVE_EVIDENCE"
    DISCOVERY_HYPOTHESIS = "DISCOVERY_HYPOTHESIS"
    FAILED_HYPOTHESIS = "FAILED_HYPOTHESIS"
    TRANSLATIONAL_FINDING = "TRANSLATIONAL_FINDING"
    ENDPOINT = "ENDPOINT"
    DOSING_SIGNAL = "DOSING_SIGNAL"
    COMBINATION_SIGNAL = "COMBINATION_SIGNAL"


class EvidenceStrength(str, Enum):
    STRONG = "STRONG"           # Multiple independent sources agree
    MODERATE = "MODERATE"       # Single source or mixed signals
    WEAK = "WEAK"               # Low confidence or sparse evidence
    CONTRADICTED = "CONTRADICTED"  # Competing evidence exists
    UNKNOWN = "UNKNOWN"


class SourceDomain(str, Enum):
    LITERATURE = "LITERATURE"
    ETHNOMEDICINE = "ETHNOMEDICINE"
    RWE = "RWE"
    SERENDIPITY = "SERENDIPITY"
    MECHANISM = "MECHANISM"
    OMICS = "OMICS"
    PORTFOLIO = "PORTFOLIO"
    REGULATORY = "REGULATORY"
    TRANSLATIONAL = "TRANSLATIONAL"
    DEEPCHEM = "DEEPCHEM"
    TXGNN = "TXGNN"
    TDC = "TDC"


# ── Core Types ──

@dataclass
class RegistryEntry:
    """A single knowledge registry entry — cross-candidate reusable evidence."""
    entry_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    category: EntryCategory = EntryCategory.DRUG_DISEASE_PAIR
    drug_name: str = ""
    disease_name: str = ""
    target: str = ""
    mechanism: str = ""
    biomarker: str = ""
    evidence_strength: EvidenceStrength = EvidenceStrength.UNKNOWN
    source_domains: list[SourceDomain] = field(default_factory=list)
    source_candidates: list[str] = field(default_factory=list)  # workflow IDs
    confidence: float = 0.0
    supporting_count: int = 0
    contradicting_count: int = 0
    key_finding: str = ""
    provenance: dict = field(default_factory=dict)   # source evidence references
    tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = ""
    version: int = 1

    def to_dict(self) -> dict:
        return {
            "entry_id": self.entry_id,
            "tenant_id": self.tenant_id,
            "category": self.category.value,
            "drug_name": self.drug_name,
            "disease_name": self.disease_name,
            "target": self.target,
            "mechanism": self.mechanism,
            "biomarker": self.biomarker,
            "evidence_strength": self.evidence_strength.value,
            "source_domains": [d.value for d in self.source_domains],
            "source_candidates": self.source_candidates,
            "confidence": self.confidence,
            "supporting_count": self.supporting_count,
            "contradicting_count": self.contradicting_count,
            "key_finding": self.key_finding,
            "provenance": self.provenance,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "version": self.version,
        }

    def compute_fingerprint(self) -> str:
        """Stable fingerprint for deduplication."""
        key = (
            self.tenant_id,
            self.category.value,
            self.drug_name.lower(),
            self.disease_name.lower(),
            self.target.lower(),
            self.mechanism.lower(),
            self.biomarker.lower(),
        )
        return hashlib.sha256(str(key).encode()).hexdigest()


@dataclass
class RegistryAuditEvent:
    """Append-only audit event for registry mutations."""
    event_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    event_type: str = ""        # "ENTRY_CREATED", "ENTRY_UPDATED", "ENTRY_ENRICHED"
    entry_id: str = ""
    entry_category: str = ""
    detail: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    previous_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "tenant_id": self.tenant_id,
            "event_type": self.event_type,
            "entry_id": self.entry_id,
            "entry_category": self.entry_category,
            "detail": self.detail,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
        }

    def compute_hash(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, default=str)
        return hashlib.sha256(payload.encode()).hexdigest()


@dataclass
class RegistryQuery:
    """Query parameters for searching the registry."""
    tenant_id: str = ""
    category: EntryCategory | None = None
    drug_name: str = ""
    disease_name: str = ""
    target: str = ""
    mechanism: str = ""
    biomarker: str = ""
    evidence_strength: EntryCategory | None = None  # Filter by min strength
    source_domain: SourceDomain | None = None
    tags: list[str] = field(default_factory=list)
    min_confidence: float = 0.0
    limit: int = 50
    offset: int = 0

    def to_dict(self) -> dict:
        return {
            "tenant_id": self.tenant_id,
            "category": self.category.value if self.category else None,
            "drug_name": self.drug_name,
            "disease_name": self.disease_name,
            "target": self.target,
            "mechanism": self.mechanism,
            "biomarker": self.biomarker,
            "tags": self.tags,
            "min_confidence": self.min_confidence,
            "limit": self.limit,
            "offset": self.offset,
        }


@dataclass
class RegistryQueryResult:
    """Paginated query result."""
    query: RegistryQuery = field(default_factory=RegistryQuery)
    matches: list[RegistryEntry] = field(default_factory=list)
    total_matches: int = 0
    returned: int = 0
    query_time_ms: float = 0.0

    def to_dict(self) -> dict:
        return {
            "query": self.query.to_dict(),
            "matches": [m.to_dict() for m in self.matches],
            "total_matches": self.total_matches,
            "returned": self.returned,
            "query_time_ms": self.query_time_ms,
        }


@dataclass
class RegistryAnalytics:
    """Institutional memory metrics."""
    tenant_id: str = ""
    total_entries: int = 0
    by_category: dict[str, int] = field(default_factory=dict)
    by_strength: dict[str, int] = field(default_factory=dict)
    by_source_domain: dict[str, int] = field(default_factory=dict)
    unique_drugs: int = 0
    unique_diseases: int = 0
    unique_mechanisms: int = 0
    unique_targets: int = 0
    unique_biomarkers: int = 0
    cross_referenced_entries: int = 0  # Entries enriched from multiple candidates
    reuse_rate: float = 0.0            # Fraction of entries that have enriched prior entries
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "tenant_id": self.tenant_id,
            "total_entries": self.total_entries,
            "by_category": self.by_category,
            "by_strength": self.by_strength,
            "by_source_domain": self.by_source_domain,
            "unique_drugs": self.unique_drugs,
            "unique_diseases": self.unique_diseases,
            "unique_mechanisms": self.unique_mechanisms,
            "unique_targets": self.unique_targets,
            "unique_biomarkers": self.unique_biomarkers,
            "cross_referenced_entries": self.cross_referenced_entries,
            "reuse_rate": self.reuse_rate,
            "generated_at": self.generated_at,
        }


# ── Exceptions ──

class RegistryError(Exception):
    """Base registry exception."""
    pass


class RegistryDuplicateError(RegistryError):
    """Duplicate entry detected."""
    pass


class RegistryQueryError(RegistryError):
    """Invalid query."""
    pass

"""External Knowledge Integration Layer — VS-0010.

Source registry, adapter registry, and adapter interface contract.
Defines 20+ external scientific sources across 6 domains,
each with versioned adapters and health monitoring.

Adapters are data-plane components only — they may not publish,
route, escalate, or modify rankings.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from uuid import uuid4
from abc import ABC, abstractmethod
from typing import Any


class SourceDomain(str, Enum):
    LITERATURE = "LITERATURE"
    CLINICAL_TRIALS = "CLINICAL_TRIALS"
    MOLECULAR = "MOLECULAR"
    BIOLOGICAL = "BIOLOGICAL"
    REGULATORY = "REGULATORY"
    PHARMACOVIGILANCE = "PHARMACOVIGILANCE"


class SourceStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"
    RATE_LIMITED = "RATE_LIMITED"
    MAINTENANCE = "MAINTENANCE"


class AdapterType(str, Enum):
    REST_API = "REST_API"
    FTP_DOWNLOAD = "FTP_DOWNLOAD"
    GRAPHQL = "GRAPHQL"
    BULK_EXPORT = "BULK_EXPORT"
    STREAMING = "STREAMING"


# ── Source Definition ──

@dataclass
class ExternalSource:
    source_id: str
    name: str
    domain: SourceDomain
    base_url: str
    adapter_type: AdapterType = AdapterType.REST_API
    rate_limit_rpm: int = 60  # requests per minute
    requires_auth: bool = True
    status: SourceStatus = SourceStatus.HEALTHY
    last_synced_at: datetime | None = None
    sync_frequency_hours: int = 24
    freshness_threshold_hours: int = 48  # data considered stale after this
    registered_at: datetime = field(default_factory=datetime.utcnow)
    metadata: dict = field(default_factory=dict)

    def is_fresh(self) -> bool:
        if self.last_synced_at is None:
            return False
        return (datetime.utcnow() - self.last_synced_at) < timedelta(hours=self.freshness_threshold_hours)

    def freshness_score(self) -> float:
        if self.last_synced_at is None:
            return 0.0
        elapsed = (datetime.utcnow() - self.last_synced_at).total_seconds() / 3600
        if elapsed <= 0:
            return 1.0
        return max(0.0, 1.0 - elapsed / self.freshness_threshold_hours)


# ── Adapter Result ──

@dataclass
class AdapterResult:
    source_id: str
    records: list[dict]
    total_fetched: int
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    adapter_version: str = "1.0"
    retrieval_timestamp: datetime = field(default_factory=datetime.utcnow)
    is_partial: bool = False


# ── Adapter Interface ──

class SourceAdapter(ABC):
    """Abstract adapter interface. All external source adapters implement this.

    Governance: Adapters are data-plane components only.
    They may not publish conclusions, route workflows, trigger escalation,
    or modify rankings.
    """

    source_id: str = ""
    adapter_version: str = "1.0"

    @abstractmethod
    def fetch(self, query: dict | None = None) -> AdapterResult:
        """Fetch records from the external source."""
        ...

    @abstractmethod
    def health_check(self) -> SourceStatus:
        """Check if the source is reachable and responding."""
        ...

    def normalize(self, record: dict) -> dict:
        """Normalize a raw record into Synthera's schema."""
        return record


# ── Source Registry ──

class SourceRegistry:
    """Registry of all external knowledge sources available to Synthera.

    Sources are registered with metadata, adapter bindings, and health status.
    """

    # Canonical source catalog
    SOURCES = {
        # Literature
        "pubmed": ("PubMed", SourceDomain.LITERATURE, "https://eutils.ncbi.nlm.nih.gov", AdapterType.REST_API),
        "europe_pmc": ("Europe PMC", SourceDomain.LITERATURE, "https://www.ebi.ac.uk/europepmc", AdapterType.REST_API),
        "crossref": ("CrossRef", SourceDomain.LITERATURE, "https://api.crossref.org", AdapterType.REST_API),
        "openalex": ("OpenAlex", SourceDomain.LITERATURE, "https://api.openalex.org", AdapterType.REST_API),
        # Clinical Trials
        "clinicaltrials_gov": ("ClinicalTrials.gov", SourceDomain.CLINICAL_TRIALS, "https://clinicaltrials.gov/api", AdapterType.REST_API),
        "ictrp": ("WHO ICTRP", SourceDomain.CLINICAL_TRIALS, "https://trialsearch.who.int", AdapterType.REST_API),
        # Molecular
        "chembl": ("ChEMBL", SourceDomain.MOLECULAR, "https://www.ebi.ac.uk/chembl/api", AdapterType.REST_API),
        "drugbank": ("DrugBank", SourceDomain.MOLECULAR, "https://go.drugbank.com", AdapterType.REST_API),
        "pubchem": ("PubChem", SourceDomain.MOLECULAR, "https://pubchem.ncbi.nlm.nih.gov/rest", AdapterType.REST_API),
        # Biological
        "uniprot": ("UniProt", SourceDomain.BIOLOGICAL, "https://rest.uniprot.org", AdapterType.REST_API),
        "reactome": ("Reactome", SourceDomain.BIOLOGICAL, "https://reactome.org/ContentService", AdapterType.REST_API),
        "kegg": ("KEGG", SourceDomain.BIOLOGICAL, "https://rest.kegg.jp", AdapterType.REST_API),
        "open_targets": ("Open Targets", SourceDomain.BIOLOGICAL, "https://api.platform.opentargets.org", AdapterType.GRAPHQL),
        "disgenet": ("DisGeNET", SourceDomain.BIOLOGICAL, "https://www.disgenet.org/api", AdapterType.REST_API),
        # Regulatory
        "fda": ("FDA", SourceDomain.REGULATORY, "https://api.fda.gov", AdapterType.REST_API),
        "ema": ("EMA", SourceDomain.REGULATORY, "https://www.ema.europa.eu", AdapterType.REST_API),
        # Pharmacovigilance
        "faers": ("FAERS", SourceDomain.PHARMACOVIGILANCE, "https://api.fda.gov/drug/event", AdapterType.REST_API),
        "eudravigilance": ("EudraVigilance", SourceDomain.PHARMACOVIGILANCE, "https://www.adrreports.eu", AdapterType.REST_API),
    }

    def __init__(self):
        self._sources: dict[str, ExternalSource] = {}
        self._adapters: dict[str, SourceAdapter] = {}
        self._sync_log: list[dict] = []

    def register_all(self) -> dict[str, ExternalSource]:
        """Register all canonical sources."""
        for source_id, (name, domain, url, adapter_type) in self.SOURCES.items():
            if source_id not in self._sources:
                self._sources[source_id] = ExternalSource(
                    source_id=source_id,
                    name=name,
                    domain=domain,
                    base_url=url,
                    adapter_type=adapter_type,
                )
        return self._sources

    def register(self, source_id: str, name: str, domain: SourceDomain,
                 base_url: str, adapter_type: AdapterType = AdapterType.REST_API,
                 rate_limit_rpm: int = 60, requires_auth: bool = True,
                 sync_frequency_hours: int = 24) -> ExternalSource:
        s = ExternalSource(
            source_id=source_id, name=name, domain=domain,
            base_url=base_url, adapter_type=adapter_type,
            rate_limit_rpm=rate_limit_rpm, requires_auth=requires_auth,
            sync_frequency_hours=sync_frequency_hours,
        )
        self._sources[source_id] = s
        return s

    def get(self, source_id: str) -> ExternalSource:
        s = self._sources.get(source_id)
        if s is None:
            raise KeyError(f"Source '{source_id}' not registered")
        return s

    def bind_adapter(self, source_id: str, adapter: SourceAdapter) -> None:
        if source_id not in self._sources:
            raise KeyError(f"Source '{source_id}' not registered — register first")
        self._adapters[source_id] = adapter

    def get_adapter(self, source_id: str) -> SourceAdapter:
        a = self._adapters.get(source_id)
        if a is None:
            raise KeyError(f"No adapter bound for source '{source_id}'")
        return a

    def list_by_domain(self, domain: SourceDomain) -> list[ExternalSource]:
        return [s for s in self._sources.values() if s.domain == domain]

    def list_all(self) -> list[ExternalSource]:
        return list(self._sources.values())

    def log_sync(self, source_id: str, records_fetched: int,
                 status: str, errors: list[str] | None = None) -> None:
        self._sync_log.append({
            "source_id": source_id,
            "records_fetched": records_fetched,
            "status": status,
            "errors": errors or [],
            "timestamp": datetime.utcnow().isoformat(),
        })

    def get_sync_history(self, source_id: str) -> list[dict]:
        return [e for e in self._sync_log if e["source_id"] == source_id]


# ── Stub Adapter ──

class StubAdapter(SourceAdapter):
    """Stub adapter for testing — simulates external source responses."""

    def __init__(self, source_id: str, mock_records: list[dict] | None = None):
        self.source_id = source_id
        self._mock_records = mock_records or []
        self._healthy = True

    def fetch(self, query: dict | None = None) -> AdapterResult:
        return AdapterResult(
            source_id=self.source_id,
            records=self._mock_records,
            total_fetched=len(self._mock_records),
            adapter_version=self.adapter_version,
        )

    def health_check(self) -> SourceStatus:
        return SourceStatus.HEALTHY if self._healthy else SourceStatus.UNAVAILABLE

    def set_unhealthy(self) -> None:
        self._healthy = False

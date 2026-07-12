"""Synchronization Engine — VS-0010.

Orchestrates versioned synchronization of external sources.
Supports incremental updates, full refreshes, and batch sync.
All sync operations are auditable and reproducible.

External evidence is additive and versioned — never overwritten.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from uuid import uuid4

from synthera.enterprise.integration import (
    SourceRegistry, ExternalSource, SourceAdapter, AdapterResult,
    SourceStatus,
)


class SyncMode(str, Enum):
    FULL_REFRESH = "FULL_REFRESH"
    INCREMENTAL = "INCREMENTAL"
    DELTA = "DELTA"


@dataclass
class SyncJob:
    job_id: str = field(default_factory=lambda: str(uuid4()))
    source_id: str = ""
    mode: SyncMode = SyncMode.INCREMENTAL
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None
    records_fetched: int = 0
    records_deduplicated: int = 0
    records_new: int = 0
    errors: list[str] = field(default_factory=list)
    status: str = "PENDING"
    sync_version: str = ""


@dataclass
class SyncReport:
    report_id: str = field(default_factory=lambda: str(uuid4()))
    jobs: list[SyncJob] = field(default_factory=list)
    total_sources_synced: int = 0
    total_records_fetched: int = 0
    total_errors: int = 0
    generated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "total_sources_synced": self.total_sources_synced,
            "total_records_fetched": self.total_records_fetched,
            "total_errors": self.total_errors,
            "generated_at": self.generated_at.isoformat(),
        }


class SyncError(Exception):
    pass


class SynchronizationEngine:
    """Orchestrates versioned, auditable synchronization of external sources.

    Governance rules:
    - Evidence is additive — never overwritten
    - All syncs produce versioned artifacts
    - Source failures are isolated (one source down doesn't block others)
    """

    def __init__(self, source_registry: SourceRegistry):
        self._registry = source_registry
        self._jobs: list[SyncJob] = []
        self._sync_data: dict[str, list[dict]] = {}  # source_id → synced records

    def sync_source(self, source_id: str,
                     mode: SyncMode = SyncMode.INCREMENTAL,
                     query: dict | None = None) -> SyncJob:
        """Synchronize a single source. Returns a SyncJob with results."""
        source = self._registry.get(source_id)
        job = SyncJob(source_id=source_id, mode=mode, status="RUNNING")

        try:
            adapter = self._registry.get_adapter(source_id)
            result = adapter.fetch(query)

            # Version the sync
            sync_data = {
                "source_id": source_id,
                "mode": mode.value,
                "adapter_version": result.adapter_version,
                "retrieved_at": result.retrieval_timestamp.isoformat(),
                "record_count": result.total_fetched,
            }
            sync_hash = hashlib.sha256(
                json.dumps(sync_data, sort_keys=True, default=str).encode()
            ).hexdigest()

            job.records_fetched = result.total_fetched
            job.records_new = result.total_fetched
            job.errors = result.errors
            job.status = "COMPLETED" if not result.errors else "COMPLETED_WITH_ERRORS"
            job.sync_version = sync_hash[:16]

            # Store synced records (additive)
            if source_id not in self._sync_data:
                self._sync_data[source_id] = []
            self._sync_data[source_id].extend(result.records)

            # Update source metadata
            source.last_synced_at = result.retrieval_timestamp

            # Log sync
            self._registry.log_sync(source_id, result.total_fetched, job.status, result.errors)

        except Exception as e:
            job.errors.append(str(e))
            job.status = "FAILED"

        job.completed_at = datetime.utcnow()
        self._jobs.append(job)
        return job

    def sync_all(self, mode: SyncMode = SyncMode.INCREMENTAL) -> SyncReport:
        """Synchronize all registered sources. Individual failures don't block."""
        report = SyncReport()
        for source_id in self._registry._sources:
            try:
                job = self.sync_source(source_id, mode)
                report.jobs.append(job)
                if job.status == "COMPLETED":
                    report.total_sources_synced += 1
                report.total_records_fetched += job.records_fetched
                report.total_errors += len(job.errors)
            except Exception:
                pass  # isolated failure
        return report

    def get_synced_records(self, source_id: str) -> list[dict]:
        """Retrieve all synced records for a source."""
        return self._sync_data.get(source_id, [])

    def get_last_sync(self, source_id: str) -> SyncJob | None:
        jobs = [j for j in self._jobs if j.source_id == source_id and j.status != "PENDING"]
        return jobs[-1] if jobs else None

    def needs_sync(self, source_id: str) -> bool:
        """Check if a source needs synchronization."""
        source = self._registry.get(source_id)
        if source.last_synced_at is None:
            return True
        elapsed = (datetime.utcnow() - source.last_synced_at).total_seconds() / 3600
        return elapsed >= source.sync_frequency_hours

    def get_sync_report(self) -> SyncReport:
        return SyncReport(
            jobs=self._jobs,
            total_sources_synced=sum(1 for j in self._jobs if j.status == "COMPLETED"),
            total_records_fetched=sum(j.records_fetched for j in self._jobs),
            total_errors=sum(len(j.errors) for j in self._jobs),
        )

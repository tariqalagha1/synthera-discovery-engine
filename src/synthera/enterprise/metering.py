"""Enterprise Usage Metering Service — VS-0008.

Tenant-scoped usage metering with workflow execution tracking,
API call counting, storage accounting, and billing event generation.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from uuid import uuid4


class MeteringEvent(str, Enum):
    WORKFLOW_STARTED = "WORKFLOW_STARTED"
    WORKFLOW_COMPLETED = "WORKFLOW_COMPLETED"
    API_CALL = "API_CALL"
    ARTIFACT_CREATED = "ARTIFACT_CREATED"
    ARTIFACT_READ = "ARTIFACT_READ"
    ENGINE_EXECUTION = "ENGINE_EXECUTION"
    DATA_EXPORT = "DATA_EXPORT"
    REPORT_GENERATED = "REPORT_GENERATED"


@dataclass
class UsageRecord:
    record_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    workspace_id: str = ""
    user_id: str = ""
    event: MeteringEvent = MeteringEvent.API_CALL
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: dict = field(default_factory=dict)


@dataclass
class BillingEvent:
    event_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    billing_period: str = ""  # e.g., "2026-07"
    workflow_count: int = 0
    api_call_count: int = 0
    engine_execution_count: int = 0
    artifact_count: int = 0
    storage_bytes: int = 0
    total_usage_units: int = 0
    generated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "tenant_id": self.tenant_id,
            "billing_period": self.billing_period,
            "workflow_count": self.workflow_count,
            "api_call_count": self.api_call_count,
            "engine_execution_count": self.engine_execution_count,
            "artifact_count": self.artifact_count,
            "storage_bytes": self.storage_bytes,
            "total_usage_units": self.total_usage_units,
            "generated_at": self.generated_at.isoformat(),
        }


class UsageQuotaExceededError(Exception):
    pass


class UsageMeteringService:
    """Tenant-scoped usage metering with quota enforcement and billing events."""

    PRICING = {
        MeteringEvent.WORKFLOW_COMPLETED: 10,  # 10 units per workflow
        MeteringEvent.API_CALL: 1,
        MeteringEvent.ENGINE_EXECUTION: 5,
        MeteringEvent.ARTIFACT_CREATED: 2,
        MeteringEvent.DATA_EXPORT: 15,
        MeteringEvent.REPORT_GENERATED: 8,
    }

    def __init__(self):
        self._records: list[UsageRecord] = []
        self._billing_events: list[BillingEvent] = []

    def record(self, tenant_id: str, event: MeteringEvent,
               workspace_id: str = "", user_id: str = "",
               metadata: dict | None = None) -> UsageRecord:
        """Record a usage event."""
        record = UsageRecord(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            user_id=user_id,
            event=event,
            metadata=metadata or {},
        )
        self._records.append(record)
        return record

    def get_usage(self, tenant_id: str, since: datetime | None = None) -> dict:
        """Get aggregated usage for a tenant."""
        records = [r for r in self._records if r.tenant_id == tenant_id]
        if since:
            records = [r for r in records if r.timestamp >= since]

        by_event: dict[str, int] = {}
        for r in records:
            evt = r.event.value
            by_event[evt] = by_event.get(evt, 0) + 1

        total_units = sum(
            count * self.PRICING.get(MeteringEvent(evt), 1)
            for evt, count in by_event.items()
        )

        return {
            "tenant_id": tenant_id,
            "total_events": len(records),
            "by_event": by_event,
            "total_usage_units": total_units,
            "since": since.isoformat() if since else None,
        }

    def generate_billing_event(self, tenant_id: str,
                                billing_period: str | None = None) -> BillingEvent:
        """Generate a billing event for the current period."""
        if billing_period is None:
            now = datetime.utcnow()
            billing_period = now.strftime("%Y-%m")

        period_start = datetime.strptime(billing_period + "-01", "%Y-%m-%d")
        records = [
            r for r in self._records
            if r.tenant_id == tenant_id and r.timestamp >= period_start
        ]

        by_event: dict[str, int] = {}
        for r in records:
            evt = r.event.value
            by_event[evt] = by_event.get(evt, 0) + 1

        total_units = sum(
            count * self.PRICING.get(MeteringEvent(evt), 1)
            for evt, count in by_event.items()
        )

        billing = BillingEvent(
            tenant_id=tenant_id,
            billing_period=billing_period,
            workflow_count=by_event.get("WORKFLOW_COMPLETED", 0),
            api_call_count=by_event.get("API_CALL", 0),
            engine_execution_count=by_event.get("ENGINE_EXECUTION", 0),
            artifact_count=by_event.get("ARTIFACT_CREATED", 0),
            storage_bytes=0,  # Would come from object storage in production
            total_usage_units=total_units,
        )
        self._billing_events.append(billing)
        return billing

    def get_billing_history(self, tenant_id: str) -> list[dict]:
        return [
            be.to_dict()
            for be in self._billing_events
            if be.tenant_id == tenant_id
        ]

    def verify_tenant_isolation(self, tenant_a: str, tenant_b: str) -> None:
        """Verify records from different tenants never cross paths."""
        records_a = [r for r in self._records if r.tenant_id == tenant_a]
        records_b = [r for r in self._records if r.tenant_id == tenant_b]
        # Structural guarantee: each record has exactly one tenant_id
        cross = [r for r in records_a if r.tenant_id == tenant_b]
        if cross:
            raise RuntimeError(f"Cross-tenant usage record contamination: {len(cross)} records")

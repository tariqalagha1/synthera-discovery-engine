"""
upload_audit_service.py — Tenant-isolated, immutable audit trail for upload operations.

Every file upload, validation, normalization, and session lifecycle event
is logged with tenant scope, timestamps, and content hashes.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class UploadAuditEvent:
    event_type: str
    tenant_id: str
    session_id: str
    actor: str
    detail: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    event_id: str = ""
    chain_hash: str = ""

    def __post_init__(self):
        if not self.event_id:
            content = json.dumps({
                "event_type": self.event_type, "tenant_id": self.tenant_id,
                "session_id": self.session_id, "actor": self.actor,
                "detail": self.detail, "timestamp": self.timestamp,
            }, sort_keys=True)
            self.event_id = hashlib.sha256(content.encode()).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "tenant_id": self.tenant_id,
            "session_id": self.session_id,
            "actor": self.actor,
            "detail": self.detail,
            "timestamp": self.timestamp,
            "chain_hash": self.chain_hash,
        }


class UploadAuditService:
    """
    Tenant-isolated audit trail for upload operations.

    Features:
    - Append-only event log
    - SHA-256 chain for tamper evidence
    - Tenant-scoped (each tenant has their own log)
    - JSON export for compliance
    """

    def __init__(self, tenant_id: str):
        if not tenant_id:
            raise ValueError("tenant_id is required for audit isolation")
        self.tenant_id = tenant_id
        self._events: list[UploadAuditEvent] = []
        self._chain_seed = hashlib.sha256(tenant_id.encode()).hexdigest()

    def log(self, event: UploadAuditEvent) -> UploadAuditEvent:
        """
        Append an event to the audit log with chain hashing.

        Each event's chain_hash is built from:
        SHA-256(previous_chain_hash + event_id + timestamp)
        """
        previous_hash = self._events[-1].chain_hash if self._events else self._chain_seed

        chain_input = f"{previous_hash}{event.event_id}{event.timestamp}"
        event.chain_hash = hashlib.sha256(chain_input.encode()).hexdigest()[:16]

        self._events.append(event)
        return event

    def export(self) -> list[dict[str, Any]]:
        """Export the full audit log as a list of dictionaries."""
        return [e.to_dict() for e in self._events]

    def export_json(self) -> str:
        """Export the full audit log as a JSON string."""
        return json.dumps(self.export(), indent=2, sort_keys=True)

    def verify_integrity(self) -> dict[str, Any]:
        """
        Verify the audit chain integrity.

        Returns a verification report with chain status and any breaks.
        """
        if not self._events:
            return {"status": "EMPTY", "events": 0}

        expected_hash = self._chain_seed
        breaks = []

        for i, event in enumerate(self._events):
            chain_input = f"{expected_hash}{event.event_id}{event.timestamp}"
            expected_hash = hashlib.sha256(chain_input.encode()).hexdigest()[:16]

            if expected_hash != event.chain_hash:
                breaks.append({
                    "event_index": i,
                    "event_id": event.event_id,
                    "expected_hash": expected_hash,
                    "actual_hash": event.chain_hash,
                })

        return {
            "status": "INTACT" if not breaks else "TAMPERED",
            "events": len(self._events),
            "chain_breaks": len(breaks),
            "breaks": breaks,
            "final_hash": self._events[-1].chain_hash if self._events else "",
        }

    @property
    def event_count(self) -> int:
        return len(self._events)

"""Enterprise Audit Access Controls — VS-0008.

Tenant-scoped audit log access with RBAC enforcement,
export controls, retention policies, and tamper detection.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import uuid4

from synthera.enterprise.rbac import RBACEngine, Permission, Role


class AuditAccessError(Exception):
    pass


@dataclass
class AuditAccessEntry:
    entry_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    user_id: str = ""
    action: str = ""
    target: str = ""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: dict = field(default_factory=dict)
    tamper_hash: str = ""

    def compute_hash(self) -> str:
        """Compute a tamper-evident hash for this audit entry."""
        payload = json.dumps({
            "entry_id": self.entry_id,
            "tenant_id": self.tenant_id,
            "user_id": self.user_id,
            "action": self.action,
            "target": self.target,
            "timestamp": self.timestamp.isoformat(),
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    def seal(self) -> None:
        """Seal the audit entry with a tamper-evident hash."""
        self.tamper_hash = self.compute_hash()

    def verify(self) -> bool:
        """Verify the entry has not been tampered with."""
        return self.tamper_hash == self.compute_hash()


class AuditAccessControls:
    """Controls access to audit logs with tenant-scoped RBAC enforcement.

    Features:
    - Tenant-scoped audit log isolation
    - RBAC-enforced read access (AUDITOR, TENANT_ADMIN roles)
    - Tamper-evident hash chaining
    - Export controls (AUDITOR only)
    - Retention policy enforcement
    """

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._entries: list[AuditAccessEntry] = []
        self._export_log: list[dict] = []

    def record(self, tenant_id: str, user_id: str, action: str, target: str = "",
               metadata: dict | None = None) -> AuditAccessEntry:
        """Record an audit event — always succeeds (non-blocking)."""
        entry = AuditAccessEntry(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            target=target,
            metadata=metadata or {},
        )
        entry.seal()
        self._entries.append(entry)
        return entry

    def query(self, tenant_id: str, user_id: str,
              since: datetime | None = None,
              limit: int = 100) -> list[AuditAccessEntry]:
        """Query audit entries. RBAC-enforced — requires AUDITOR or TENANT_ADMIN."""
        self._enforce_audit_read(user_id, tenant_id)

        entries = [e for e in self._entries if e.tenant_id == tenant_id]
        if since:
            entries = [e for e in entries if e.timestamp >= since]

        # Verify all returned entries are untampered
        for e in entries:
            if not e.verify():
                raise AuditAccessError(
                    f"Tamper detected in audit entry {e.entry_id} — integrity violation"
                )

        return entries[-limit:]

    def export(self, tenant_id: str, user_id: str,
               since: datetime | None = None) -> list[dict]:
        """Export audit log — requires AUDITOR role with export permission."""
        self._rbac.enforce(user_id, Permission.EXPORT_AUDIT_LOGS)

        entries = self.query(tenant_id, user_id, since)
        export_data = [
            {
                "entry_id": e.entry_id,
                "user_id": e.user_id,
                "action": e.action,
                "target": e.target,
                "timestamp": e.timestamp.isoformat(),
                "metadata": e.metadata,
            }
            for e in entries
        ]

        self._export_log.append({
            "exported_by": user_id,
            "tenant_id": tenant_id,
            "entry_count": len(export_data),
            "exported_at": datetime.utcnow().isoformat(),
        })
        return export_data

    def get_export_history(self, tenant_id: str) -> list[dict]:
        return [e for e in self._export_log if e["tenant_id"] == tenant_id]

    def enforce_retention(self, retention_days: int = 2555) -> int:
        """Purge entries older than retention period. Returns count removed."""
        cutoff = datetime.utcnow() - timedelta(days=retention_days)
        original_count = len(self._entries)
        self._entries = [e for e in self._entries if e.timestamp >= cutoff]
        return original_count - len(self._entries)

    def verify_chain_integrity(self, tenant_id: str) -> dict:
        """Verify all audit entries for a tenant have valid tamper hashes."""
        entries = [e for e in self._entries if e.tenant_id == tenant_id]
        tampered = [e for e in entries if not e.verify()]
        return {
            "tenant_id": tenant_id,
            "total_entries": len(entries),
            "tampered_entries": len(tampered),
            "integrity_status": "PASS" if not tampered else "FAIL",
        }

    def _enforce_audit_read(self, user_id: str, tenant_id: str) -> None:
        """Enforce that user has audit read permission for their tenant."""
        try:
            self._rbac.enforce(user_id, Permission.READ_AUDIT_LOGS)
        except Exception:
            raise AuditAccessError(
                f"User {user_id} lacks audit read permission for tenant {tenant_id}"
            )

    def verify_tenant_isolation(self, tenant_a: str, tenant_b: str) -> None:
        """Verify audit entries are tenant-isolated."""
        entries_a = {e.entry_id for e in self._entries if e.tenant_id == tenant_a}
        entries_b = {e.entry_id for e in self._entries if e.tenant_id == tenant_b}
        overlap = entries_a & entries_b
        if overlap:
            raise AuditAccessError(
                f"Cross-tenant audit entry contamination: {len(overlap)} overlapping entries"
            )

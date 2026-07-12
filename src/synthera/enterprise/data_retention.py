"""Tenant-Specific Data Retention — per-tenant configurable retention policies.

Pattern I enterprise operational service. No control plane changes.
No schema modifications. No architecture redesign.

Enables per-tenant data retention configuration — different tenants
can have different retention periods for workflows, evidence, audit logs,
and artifacts. Large pharma compliance requirement (SR-11).
"""

from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from uuid import uuid4
from typing import Any


# ═══════════════════════════════════════════════════════════════
# Types
# ═══════════════════════════════════════════════════════════════

class RetentionPeriod(str, Enum):
    """Standard retention periods."""
    DAYS_30 = "30_DAYS"
    DAYS_90 = "90_DAYS"
    DAYS_180 = "180_DAYS"
    DAYS_365 = "365_DAYS"
    YEARS_3 = "3_YEARS"
    YEARS_7 = "7_YEARS"
    INDEFINITE = "INDEFINITE"
    CUSTOM = "CUSTOM"


class DataCategory(str, Enum):
    """Categories of data subject to retention policies."""
    WORKFLOW_RESULTS = "WORKFLOW_RESULTS"
    EVIDENCE_DATA = "EVIDENCE_DATA"
    AUDIT_LOGS = "AUDIT_LOGS"
    ARTIFACTS = "ARTIFACTS"
    USER_ACTIVITY = "USER_ACTIVITY"
    UPLOADED_DATA = "UPLOADED_DATA"
    REPORTS = "REPORTS"
    REGISTRY_ENTRIES = "REGISTRY_ENTRIES"
    API_LOGS = "API_LOGS"


RETENTION_DAYS: dict[RetentionPeriod, int | None] = {
    RetentionPeriod.DAYS_30: 30,
    RetentionPeriod.DAYS_90: 90,
    RetentionPeriod.DAYS_180: 180,
    RetentionPeriod.DAYS_365: 365,
    RetentionPeriod.YEARS_3: 1095,
    RetentionPeriod.YEARS_7: 2555,
    RetentionPeriod.INDEFINITE: None,
    RetentionPeriod.CUSTOM: -1,
}

# Default retention (platform-wide, applied when no tenant policy exists)
DEFAULT_RETENTION: dict[DataCategory, RetentionPeriod] = {
    DataCategory.WORKFLOW_RESULTS: RetentionPeriod.YEARS_7,
    DataCategory.EVIDENCE_DATA: RetentionPeriod.INDEFINITE,
    DataCategory.AUDIT_LOGS: RetentionPeriod.INDEFINITE,
    DataCategory.ARTIFACTS: RetentionPeriod.YEARS_7,
    DataCategory.USER_ACTIVITY: RetentionPeriod.YEARS_3,
    DataCategory.UPLOADED_DATA: RetentionPeriod.YEARS_7,
    DataCategory.REPORTS: RetentionPeriod.YEARS_7,
    DataCategory.REGISTRY_ENTRIES: RetentionPeriod.INDEFINITE,
    DataCategory.API_LOGS: RetentionPeriod.DAYS_365,
}

# Compliance templates for common regulatory frameworks
COMPLIANCE_TEMPLATES: dict[str, dict[DataCategory, RetentionPeriod]] = {
    "FDA_21_CFR_11": {
        DataCategory.WORKFLOW_RESULTS: RetentionPeriod.YEARS_7,
        DataCategory.EVIDENCE_DATA: RetentionPeriod.INDEFINITE,
        DataCategory.AUDIT_LOGS: RetentionPeriod.INDEFINITE,
        DataCategory.ARTIFACTS: RetentionPeriod.YEARS_7,
        DataCategory.USER_ACTIVITY: RetentionPeriod.YEARS_7,
        DataCategory.UPLOADED_DATA: RetentionPeriod.YEARS_7,
        DataCategory.REPORTS: RetentionPeriod.YEARS_7,
        DataCategory.REGISTRY_ENTRIES: RetentionPeriod.INDEFINITE,
        DataCategory.API_LOGS: RetentionPeriod.YEARS_3,
    },
    "EU_GDPR": {
        DataCategory.WORKFLOW_RESULTS: RetentionPeriod.YEARS_7,
        DataCategory.EVIDENCE_DATA: RetentionPeriod.YEARS_7,
        DataCategory.AUDIT_LOGS: RetentionPeriod.YEARS_7,
        DataCategory.ARTIFACTS: RetentionPeriod.YEARS_7,
        DataCategory.USER_ACTIVITY: RetentionPeriod.DAYS_365,
        DataCategory.UPLOADED_DATA: RetentionPeriod.YEARS_7,
        DataCategory.REPORTS: RetentionPeriod.YEARS_7,
        DataCategory.REGISTRY_ENTRIES: RetentionPeriod.YEARS_7,
        DataCategory.API_LOGS: RetentionPeriod.DAYS_365,
    },
    "HIPAA": {
        DataCategory.WORKFLOW_RESULTS: RetentionPeriod.YEARS_7,
        DataCategory.EVIDENCE_DATA: RetentionPeriod.INDEFINITE,
        DataCategory.AUDIT_LOGS: RetentionPeriod.INDEFINITE,
        DataCategory.ARTIFACTS: RetentionPeriod.YEARS_7,
        DataCategory.USER_ACTIVITY: RetentionPeriod.YEARS_7,
        DataCategory.UPLOADED_DATA: RetentionPeriod.YEARS_7,
        DataCategory.REPORTS: RetentionPeriod.YEARS_7,
        DataCategory.REGISTRY_ENTRIES: RetentionPeriod.INDEFINITE,
        DataCategory.API_LOGS: RetentionPeriod.YEARS_7,
    },
}


@dataclass
class RetentionPolicy:
    """Per-tenant data retention policy."""
    policy_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    name: str = ""                           # e.g., "FDA Compliance", "Minimal Retention"
    categories: dict[str, str] = field(default_factory=dict)  # DataCategory → RetentionPeriod
    custom_days: dict[str, int] = field(default_factory=dict)  # For CUSTOM periods
    applied_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = ""
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "policy_id": self.policy_id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "categories": self.categories,
            "custom_days": self.custom_days,
            "applied_at": self.applied_at,
            "updated_at": self.updated_at,
            "notes": self.notes,
        }

    def get_retention_days(self, category: DataCategory) -> int | None:
        """Get retention days for a category. None = indefinite."""
        period_str = self.categories.get(category.value)
        if period_str is None:
            # Fall back to default
            default_period = DEFAULT_RETENTION.get(category, RetentionPeriod.INDEFINITE)
            return RETENTION_DAYS.get(default_period)

        try:
            period = RetentionPeriod(period_str)
        except ValueError:
            period = RetentionPeriod.INDEFINITE

        if period == RetentionPeriod.CUSTOM:
            return self.custom_days.get(category.value)
        return RETENTION_DAYS.get(period)


@dataclass
class RetentionAuditEvent:
    """Audit event for retention operations."""
    event_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    event_type: str = ""
    detail: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    previous_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "tenant_id": self.tenant_id,
            "event_type": self.event_type,
            "detail": self.detail,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
        }

    def compute_hash(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, default=str)
        return hashlib.sha256(payload.encode()).hexdigest()


class RetentionError(Exception):
    """Base retention exception."""
    pass


# ═══════════════════════════════════════════════════════════════
# Service
# ═══════════════════════════════════════════════════════════════

class DataRetentionService:
    """Tenant-scoped data retention policy management.

    Enables per-tenant retention configuration with compliance templates
    for FDA 21 CFR 11, EU GDPR, and HIPAA. Default policies apply when
    no tenant-specific policy is configured.
    """

    def __init__(self):
        self._policies: dict[str, RetentionPolicy] = {}  # tenant_id → policy
        self._audit_events: list[RetentionAuditEvent] = []

    # ── Policy Management ──

    def get_policy(self, tenant_id: str) -> RetentionPolicy:
        """Get the retention policy for a tenant.

        If no tenant-specific policy exists, returns a default policy.
        """
        if tenant_id in self._policies:
            return self._policies[tenant_id]

        # Return default policy
        policy = RetentionPolicy(
            tenant_id=tenant_id,
            name="Default Platform Policy",
            categories={k.value: v.value for k, v in DEFAULT_RETENTION.items()},
            notes="Platform-wide default retention policy",
        )
        return policy

    def set_policy(
        self, tenant_id: str, name: str,
        categories: dict[str, str],
        custom_days: dict[str, int] | None = None,
        notes: str = "",
    ) -> RetentionPolicy:
        """Set or update a tenant's retention policy.

        Args:
            tenant_id: Tenant to configure.
            name: Policy name (e.g., "FDA Compliance").
            categories: Dict mapping DataCategory.value → RetentionPeriod.value.
            custom_days: Dict for CUSTOM periods: DataCategory.value → days.
            notes: Optional policy notes.
        """
        if not tenant_id:
            raise RetentionError("tenant_id is required")

        # Validate categories
        for cat, period in categories.items():
            try:
                DataCategory(cat)
            except ValueError:
                raise RetentionError(f"Unknown data category: {cat}")
            try:
                RetentionPeriod(period)
            except ValueError:
                raise RetentionError(f"Unknown retention period: {period}")

        policy = RetentionPolicy(
            tenant_id=tenant_id,
            name=name,
            categories=categories,
            custom_days=custom_days or {},
            notes=notes,
        )

        if tenant_id in self._policies:
            policy.policy_id = self._policies[tenant_id].policy_id
            policy.updated_at = datetime.now(timezone.utc).isoformat()

        self._policies[tenant_id] = policy
        self._audit("POLICY_SET", tenant_id, {
            "name": name,
            "categories_configured": len(categories),
        })
        return policy

    def apply_compliance_template(
        self, tenant_id: str, template_name: str,
    ) -> RetentionPolicy:
        """Apply a pre-built compliance template.

        Args:
            tenant_id: Tenant to configure.
            template_name: One of "FDA_21_CFR_11", "EU_GDPR", "HIPAA".
        """
        if template_name not in COMPLIANCE_TEMPLATES:
            raise RetentionError(
                f"Unknown compliance template: {template_name}. "
                f"Available: {list(COMPLIANCE_TEMPLATES.keys())}"
            )

        template = COMPLIANCE_TEMPLATES[template_name]
        return self.set_policy(
            tenant_id=tenant_id,
            name=f"{template_name} Compliance",
            categories={k.value: v.value for k, v in template.items()},
            notes=f"Auto-applied {template_name} compliance template",
        )

    def remove_policy(self, tenant_id: str) -> None:
        """Remove a tenant-specific policy — reverts to defaults."""
        if tenant_id in self._policies:
            del self._policies[tenant_id]
            self._audit("POLICY_REMOVED", tenant_id, {})

    # ── Compliance Checks ──

    def get_retention_days(
        self, tenant_id: str, category: DataCategory,
    ) -> int | None:
        """Get the retention period in days for a specific data category.

        Returns None for INDEFINITE retention.
        """
        policy = self.get_policy(tenant_id)
        return policy.get_retention_days(category)

    def will_expire(
        self, tenant_id: str, category: DataCategory, data_date: datetime,
    ) -> bool:
        """Check if data of a given age should be expired under the policy."""
        days = self.get_retention_days(tenant_id, category)
        if days is None:
            return False  # Indefinite retention

        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        if data_date.tzinfo is None:
            data_date = data_date.replace(tzinfo=timezone.utc)
        return data_date < cutoff

    def get_expiration_date(
        self, tenant_id: str, category: DataCategory,
    ) -> str | None:
        """Get the date after which data in this category will expire.

        Returns None for INDEFINITE (never expires).
        """
        days = self.get_retention_days(tenant_id, category)
        if days is None:
            return None
        expiry = datetime.now(timezone.utc) + timedelta(days=days)
        return expiry.isoformat()

    def get_compliance_report(self, tenant_id: str) -> dict[str, Any]:
        """Generate a compliance report showing retention status for all categories."""
        policy = self.get_policy(tenant_id)
        report = {
            "tenant_id": tenant_id,
            "policy_name": policy.name,
            "is_custom_policy": tenant_id in self._policies,
            "categories": {},
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

        for cat in DataCategory:
            days = policy.get_retention_days(cat)
            period = policy.categories.get(
                cat.value,
                DEFAULT_RETENTION.get(cat, RetentionPeriod.INDEFINITE).value,
            )
            report["categories"][cat.value] = {
                "retention_period": period,
                "retention_days": days,
                "indefinite": days is None,
                "expires": days is not None,
            }

        return report

    def list_compliance_templates(self) -> list[dict]:
        """List all available compliance templates with their retention periods."""
        return [
            {
                "name": name,
                "categories": {k.value: v.value for k, v in template.items()},
            }
            for name, template in COMPLIANCE_TEMPLATES.items()
        ]

    # ── Tenant Isolation ──

    def verify_tenant_isolation(self, tenant_a: str, tenant_b: str) -> None:
        """Verify no policy data crosses tenant boundaries."""
        for tid, policy in self._policies.items():
            assert tid in (tenant_a, tenant_b), \
                f"Cross-tenant policy: {tid}"

    # ── Audit ──

    def _audit(self, event_type: str, tenant_id: str,
               detail: dict) -> RetentionAuditEvent:
        previous_hash = ""
        if self._audit_events:
            previous_hash = self._audit_events[-1].compute_hash()

        event = RetentionAuditEvent(
            tenant_id=tenant_id, event_type=event_type,
            detail=detail, previous_hash=previous_hash,
        )
        self._audit_events.append(event)
        return event

    def get_audit_trail(self, tenant_id: str = "") -> list[dict]:
        events = self._audit_events
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        return [e.to_dict() for e in events]

    def verify_audit_chain(self, tenant_id: str = "") -> bool:
        events = self._audit_events
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        for i in range(1, len(events)):
            if events[i].previous_hash != events[i - 1].compute_hash():
                return False
        return True

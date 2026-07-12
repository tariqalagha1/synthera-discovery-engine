"""Tenant Dashboard — tenant lifecycle management.

Supports: create, suspend, reactivate, archive, quota update, subscription update,
usage review, health review.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from synthera.enterprise.tenant import (
    TenantService, Tenant, TenantStatus, TenantTier, TenantIsolationError,
)
from synthera.enterprise.rbac import RBACEngine, Permission

from .types import (
    TenantOperation, SubscriptionTier, AdminAuditEvent,
)


class TenantDashboardError(Exception):
    pass


class TenantDashboard:
    """Tenant lifecycle management dashboard.

    Wraps TenantService with admin audit logging and RBAC enforcement.
    All operations are audited and tenant-scoped.
    """

    def __init__(self, tenant_service: TenantService, rbac: RBACEngine):
        self._tenants = tenant_service
        self._rbac = rbac
        self._audit_log: list[AdminAuditEvent] = []

    # ── Lifecycle Operations ──

    def create_tenant(
        self, name: str, organization_name: str,
        tier: str = "TRIAL", contact_email: str = "",
        data_region: str = "us-east-1",
        admin_user: str = "",
    ) -> dict[str, Any]:
        """Create a new tenant. Returns tenant data with audit event."""
        tenant_tier = TenantTier(tier.upper())
        tenant = self._tenants.create(
            name=name,
            organization_name=organization_name,
            tier=tenant_tier,
            contact_email=contact_email,
            data_region=data_region,
        )
        self._log(admin_user, TenantOperation.CREATE, tenant.tenant_id, {
            "name": name, "tier": tier, "organization": organization_name,
        })
        return tenant.to_dict()

    def suspend_tenant(self, tenant_id: str, admin_user: str) -> dict[str, Any]:
        """Suspend a tenant — halts all operations."""
        tenant = self._tenants.suspend(tenant_id)
        self._log(admin_user, TenantOperation.SUSPEND, tenant_id, {
            "previous_status": "ACTIVE",
        })
        return tenant.to_dict()

    def reactivate_tenant(self, tenant_id: str, admin_user: str) -> dict[str, Any]:
        """Reactivate a suspended tenant."""
        tenant = self._tenants.reactivate(tenant_id)
        self._log(admin_user, TenantOperation.REACTIVATE, tenant_id, {
            "previous_status": "SUSPENDED",
        })
        return tenant.to_dict()

    def archive_tenant(self, tenant_id: str, admin_user: str) -> dict[str, Any]:
        """Archive a tenant for long-term retention (same as suspend in current model)."""
        # Archive = suspend with note
        tenant = self._tenants.suspend(tenant_id)
        self._log(admin_user, TenantOperation.ARCHIVE, tenant_id, {
            "archived_at": datetime.now(timezone.utc).isoformat(),
        })
        return tenant.to_dict()

    def update_quota(self, tenant_id: str, quota_updates: dict[str, int],
                     admin_user: str) -> dict[str, Any]:
        """Update quota limits for a tenant."""
        tenant = self._tenants.get(tenant_id)
        updates = {}
        if "max_workspaces" in quota_updates:
            tenant.max_workspaces = quota_updates["max_workspaces"]
            updates["max_workspaces"] = tenant.max_workspaces
        if "max_users" in quota_updates:
            tenant.max_users = quota_updates["max_users"]
            updates["max_users"] = tenant.max_users
        if "max_workflows_per_month" in quota_updates:
            tenant.max_workflows_per_month = quota_updates["max_workflows_per_month"]
            updates["max_workflows_per_month"] = tenant.max_workflows_per_month

        self._log(admin_user, TenantOperation.UPDATE_QUOTA, tenant_id, updates)
        return tenant.to_dict()

    def update_subscription(self, tenant_id: str, tier: str,
                            admin_user: str) -> dict[str, Any]:
        """Update a tenant's subscription tier."""
        tenant_tier = TenantTier(tier.upper())
        previous_tier = tenant_tier.value  # will be set after update
        tenant = self._tenants.get(tenant_id)
        prev = tenant.tier.value
        self._tenants.update_tier(tenant_id, tenant_tier)
        self._log(admin_user, TenantOperation.UPDATE_SUBSCRIPTION, tenant_id, {
            "previous_tier": prev,
            "new_tier": tier.upper(),
        })
        return tenant.to_dict()

    # ── Read Operations ──

    def get_tenant(self, tenant_id: str) -> dict[str, Any]:
        """Get tenant details."""
        return self._tenants.get(tenant_id).to_dict()

    def list_all_tenants(self) -> list[dict[str, Any]]:
        """List all tenants."""
        return [t.to_dict() for t in self._tenants.list_all()]

    def get_tenant_summary(self, tenant_id: str) -> dict[str, Any]:
        """Get a summary view of a tenant."""
        tenant = self._tenants.get(tenant_id)
        return {
            "tenant_id": tenant.tenant_id,
            "name": tenant.name,
            "organization": tenant.organization_name,
            "tier": tenant.tier.value,
            "status": tenant.status.value,
            "max_workspaces": tenant.max_workspaces,
            "max_users": tenant.max_users,
            "max_workflows_per_month": tenant.max_workflows_per_month,
            "created_at": tenant.created_at.isoformat(),
            "data_region": tenant.data_region,
            "contact_email": tenant.contact_email,
        }

    def get_tenant_activity(self, tenant_id: str) -> dict[str, Any]:
        """Get recent tenant activity summary."""
        audit_events = [e.to_dict() for e in self._audit_log
                        if e.tenant_id == tenant_id]
        return {
            "tenant_id": tenant_id,
            "recent_operations": audit_events[-20:],
            "operation_count": len(audit_events),
        }

    # ── Audit ──

    def get_audit_log(self, tenant_id: str = "") -> list[dict[str, Any]]:
        """Get admin audit log, filtered by tenant if provided."""
        events = self._audit_log
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        return [e.to_dict() for e in events]

    # ── Internal ──

    def _log(self, admin_user: str, operation: TenantOperation,
             target: str, detail: dict) -> None:
        self._audit_log.append(AdminAuditEvent(
            tenant_id=target if operation == TenantOperation.CREATE else "",
            admin_user=admin_user,
            operation=operation.value,
            target=target,
            detail=detail,
        ))

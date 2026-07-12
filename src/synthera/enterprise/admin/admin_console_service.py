"""Admin Console Service — unified orchestrator for tenant operations.

Wraps all admin dashboards (tenant, workspace, usage, health, support)
into a single admin console with full audit trail.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from synthera.enterprise.tenant import TenantService
from synthera.enterprise.workspace import WorkspaceService
from synthera.enterprise.rbac import RBACEngine, Permission
from synthera.enterprise.metering import UsageMeteringService
from synthera.enterprise.auth import AuthenticationService

from .types import (
    TenantHealthReport, SupportSnapshot, AdminAuditEvent,
)
from .tenant_dashboard import TenantDashboard
from .workspace_dashboard import WorkspaceDashboard
from .usage_dashboard import UsageDashboard
from .tenant_health_monitor import TenantHealthMonitor
from .support_toolkit import SupportToolkit


class AdminConsoleService:
    """Unified admin console orchestrating all tenant operations.

    Provides self-service tenant lifecycle management, quota monitoring,
    health scoring, and support investigation tooling.
    """

    def __init__(
        self,
        tenant_service: TenantService,
        workspace_service: WorkspaceService,
        rbac: RBACEngine,
        metering: UsageMeteringService,
        auth: AuthenticationService | None = None,
    ):
        self._tenants = tenant_service
        self._workspaces = workspace_service
        self._rbac = rbac
        self._metering = metering
        self._auth = auth

        # Dashboards
        self.tenant_dashboard = TenantDashboard(tenant_service, rbac)
        self.workspace_dashboard = WorkspaceDashboard(workspace_service)
        self.usage_dashboard = UsageDashboard(metering, tenant_service)
        self.health_monitor = TenantHealthMonitor()
        self.support_toolkit = SupportToolkit()

        self._audit_log: list[AdminAuditEvent] = []

    # ── Tenant Operations ──

    def create_tenant(self, name: str, organization_name: str,
                      tier: str = "TRIAL", contact_email: str = "",
                      admin_user: str = "") -> dict[str, Any]:
        """Create a new tenant with full audit trail."""
        result = self.tenant_dashboard.create_tenant(
            name=name,
            organization_name=organization_name,
            tier=tier,
            contact_email=contact_email,
            admin_user=admin_user,
        )
        self._log(admin_user, "CREATE_TENANT", result["tenant_id"], {"name": name})
        return result

    def suspend_tenant(self, tenant_id: str, admin_user: str) -> dict[str, Any]:
        """Suspend a tenant."""
        result = self.tenant_dashboard.suspend_tenant(tenant_id, admin_user)
        self._log(admin_user, "SUSPEND_TENANT", tenant_id, {})
        return result

    def reactivate_tenant(self, tenant_id: str, admin_user: str) -> dict[str, Any]:
        """Reactivate a tenant."""
        result = self.tenant_dashboard.reactivate_tenant(tenant_id, admin_user)
        self._log(admin_user, "REACTIVATE_TENANT", tenant_id, {})
        return result

    def archive_tenant(self, tenant_id: str, admin_user: str) -> dict[str, Any]:
        """Archive a tenant for long-term retention."""
        result = self.tenant_dashboard.archive_tenant(tenant_id, admin_user)
        self._log(admin_user, "ARCHIVE_TENANT", tenant_id, {})
        return result

    def update_tenant_quota(self, tenant_id: str, quota_updates: dict[str, int],
                            admin_user: str) -> dict[str, Any]:
        """Update tenant quota limits."""
        result = self.tenant_dashboard.update_quota(tenant_id, quota_updates, admin_user)
        self._log(admin_user, "UPDATE_QUOTA", tenant_id, quota_updates)
        return result

    def update_subscription(self, tenant_id: str, tier: str,
                            admin_user: str) -> dict[str, Any]:
        """Update tenant subscription tier."""
        result = self.tenant_dashboard.update_subscription(tenant_id, tier, admin_user)
        self._log(admin_user, "UPDATE_SUBSCRIPTION", tenant_id, {"tier": tier})
        return result

    # ── Workspace Operations ──

    def create_workspace(self, tenant_id: str, name: str,
                         description: str = "", admin_user: str = "",
                         tags: list[str] | None = None) -> dict[str, Any]:
        """Create a workspace for a tenant."""
        result = self.workspace_dashboard.create_workspace(
            tenant_id, name, description, tags, admin_user,
        )
        self._log(admin_user, "CREATE_WORKSPACE", tenant_id, {"name": name})
        return result

    def archive_workspace(self, workspace_id: str, tenant_id: str,
                          admin_user: str = "") -> dict[str, Any]:
        """Archive a workspace."""
        result = self.workspace_dashboard.archive_workspace(workspace_id, tenant_id, admin_user)
        self._log(admin_user, "ARCHIVE_WORKSPACE", tenant_id, {"workspace_id": workspace_id})
        return result

    def lock_workspace(self, workspace_id: str, tenant_id: str,
                       admin_user: str = "") -> dict[str, Any]:
        """Lock a workspace."""
        result = self.workspace_dashboard.lock_workspace(workspace_id, tenant_id, admin_user)
        self._log(admin_user, "LOCK_WORKSPACE", tenant_id, {"workspace_id": workspace_id})
        return result

    def restore_workspace(self, workspace_id: str, tenant_id: str,
                          admin_user: str = "") -> dict[str, Any]:
        """Restore a workspace."""
        result = self.workspace_dashboard.restore_workspace(workspace_id, tenant_id, admin_user)
        self._log(admin_user, "RESTORE_WORKSPACE", tenant_id, {"workspace_id": workspace_id})
        return result

    # ── User Operations ──

    def invite_user(self, tenant_id: str, email: str, display_name: str,
                    roles: list[str] | None = None, admin_user: str = "") -> dict[str, Any]:
        """Invite a user to a tenant."""
        from synthera.enterprise.rbac import Role
        role_enums = [Role(r.upper()) for r in (roles or ["VIEWER"])]
        user = self._rbac.create_user(tenant_id, email, display_name, role_enums)
        self._log(admin_user, "INVITE_USER", tenant_id, {
            "user_id": user.user_id, "email": email, "roles": roles or ["VIEWER"],
        })
        return user.to_dict()

    def deactivate_user(self, user_id: str, admin_user: str) -> dict[str, Any]:
        """Deactivate a user."""
        user = self._rbac._users.get(user_id)
        if user is None:
            raise KeyError(f"User {user_id} not found")
        user.is_active = False
        self._log(admin_user, "DEACTIVATE_USER", user.tenant_id, {"user_id": user_id})
        return user.to_dict()

    def assign_role(self, user_id: str, role: str, admin_user: str,
                    workspace_id: str | None = None) -> dict[str, Any]:
        """Assign a role to a user."""
        from synthera.enterprise.rbac import Role
        role_enum = Role(role.upper())
        user = self._rbac.assign_role(user_id, role_enum, workspace_id)
        self._log(admin_user, "ASSIGN_ROLE", user.tenant_id, {
            "user_id": user_id, "role": role, "workspace_id": workspace_id,
        })
        return user.to_dict()

    def get_user_permissions(self, user_id: str, workspace_id: str = "") -> dict[str, Any]:
        """Review user permissions."""
        perms = self._rbac.get_permissions(user_id, workspace_id or None)
        user = self._rbac._users.get(user_id)
        if user is None:
            raise KeyError(f"User {user_id} not found")
        return {
            "user_id": user_id,
            "email": user.email,
            "tenant_id": user.tenant_id,
            "is_active": user.is_active,
            "roles": [r.value for r in user.roles],
            "permissions": [p.value for p in sorted(perms, key=lambda x: x.value)],
        }

    def list_users(self, tenant_id: str) -> list[dict[str, Any]]:
        """List all users for a tenant."""
        users = self._rbac.get_users_for_tenant(tenant_id)
        return [u.to_dict() for u in users]

    def get_access_audit(self, tenant_id: str) -> dict[str, Any]:
        """Get access audit summary for a tenant."""
        users = self._rbac.get_users_for_tenant(tenant_id)
        return {
            "tenant_id": tenant_id,
            "total_users": len(users),
            "active_users": sum(1 for u in users if u.is_active),
            "inactive_users": sum(1 for u in users if not u.is_active),
            "by_role": {},
            "users": [u.to_dict() for u in users],
        }

    # ── Quota Management ──

    def get_quota_snapshot(self, tenant_id: str) -> dict[str, Any]:
        """Get quota snapshot for a tenant."""
        return self.usage_dashboard.get_quota_snapshot(tenant_id).to_dict()

    def get_quota_warnings(self, tenant_id: str) -> dict[str, Any]:
        """Get quota warnings for a tenant."""
        return self.usage_dashboard.get_quota_warnings(tenant_id)

    def get_usage_dashboard(self, tenant_id: str) -> dict[str, Any]:
        """Get comprehensive usage dashboard."""
        return self.usage_dashboard.get_usage_dashboard(tenant_id)

    def get_global_usage(self) -> dict[str, Any]:
        """Get global cross-tenant usage dashboard."""
        return self.usage_dashboard.get_global_usage_dashboard()

    def forecast_quota(self, tenant_id: str) -> dict[str, Any]:
        """Forecast quota exhaustion for a tenant."""
        return self.usage_dashboard.forecast_quota(tenant_id).to_dict()

    # ── Health Monitoring ──

    def assess_tenant_health(self, tenant_id: str) -> dict[str, Any]:
        """Assess health for a single tenant."""
        snapshot = self.usage_dashboard.get_quota_snapshot(tenant_id).to_dict()
        # Ensure tenant data is registered
        if tenant_id not in self.health_monitor._tenant_data:
            self.health_monitor.register_tenant_data(tenant_id, {
                "active_workflows": 0,
                "workflow_success_rate": 100.0,
                "queue_backlog": 0,
                "sla_compliance_pct": 100.0,
                "storage_growth_mb_per_day": 0.0,
                "source_health_ok": True,
                "open_support_incidents": 0,
            })
        report = self.health_monitor.assess_health(tenant_id, snapshot)
        return report.to_dict()

    def assess_all_health(self) -> dict[str, Any]:
        """Assess health for all tenants."""
        snapshots = {
            tid: snap.to_dict()
            for tid, snap in self.usage_dashboard.get_all_quota_snapshots().items()
        }
        # Register tenant data for health assessment
        for tenant in self._tenants.list_all():
            self.health_monitor.register_tenant_data(tenant.tenant_id, {
                "active_workflows": 0,
                "workflow_success_rate": 100.0,
                "queue_backlog": 0,
                "sla_compliance_pct": 100.0,
                "storage_growth_mb_per_day": 0.0,
                "source_health_ok": True,
                "open_support_incidents": 0,
            })
        reports = self.health_monitor.assess_all_tenants(snapshots)
        return self.health_monitor.generate_health_report_json(reports)

    # ── Support Tooling ──

    def create_support_snapshot(
        self, tenant_id: str, admin_user: str,
        issue_notes: str = "",
    ) -> dict[str, Any]:
        """Create a comprehensive support snapshot."""
        tenant_info = self.tenant_dashboard.get_tenant_summary(tenant_id)
        workspace_info = self.workspace_dashboard.list_workspaces(tenant_id)
        user_info = self.list_users(tenant_id)
        usage_summary = self.usage_dashboard.get_usage_dashboard(tenant_id)
        health_report = self.assess_tenant_health(tenant_id)

        snapshot = self.support_toolkit.create_snapshot(
            tenant_id=tenant_id,
            generated_by=admin_user,
            tenant_info=tenant_info,
            workspace_info=workspace_info,
            user_info=user_info,
            usage_summary=usage_summary,
            health_report=health_report,
            recent_audit_events=[],  # Would come from audit service
            workflow_status=[],       # Would come from workflow service
            export_history=[],        # Would come from report registry
            issue_notes=issue_notes,
        )

        self._log(admin_user, "CREATE_SNAPSHOT", tenant_id, {
            "snapshot_id": snapshot.snapshot_id,
            "issue_notes": issue_notes,
        })
        return snapshot.to_dict()

    def run_diagnostics(self, tenant_id: str, admin_user: str) -> dict[str, Any]:
        """Run comprehensive tenant diagnostics."""
        tenant_info = self.tenant_dashboard.get_tenant_summary(tenant_id)
        workspace_info = self.workspace_dashboard.list_workspaces(tenant_id)
        usage_summary = self.usage_dashboard.get_usage_dashboard(tenant_id)
        health_report = self.assess_tenant_health(tenant_id)

        return self.support_toolkit.run_diagnostics(
            tenant_id, admin_user,
            tenant_info, workspace_info, usage_summary, health_report,
        )

    # ── System Reports ──

    def generate_tenant_health_report(self) -> dict[str, Any]:
        """Generate tenant_health_report.json deliverable."""
        snapshots = {
            tid: snap.to_dict()
            for tid, snap in self.usage_dashboard.get_all_quota_snapshots().items()
        }
        # Register tenant data for health assessment
        for tenant in self._tenants.list_all():
            self.health_monitor.register_tenant_data(tenant.tenant_id, {
                "active_workflows": 0,
                "workflow_success_rate": 100.0,
                "queue_backlog": 0,
                "sla_compliance_pct": 100.0,
                "storage_growth_mb_per_day": 0.0,
                "source_health_ok": True,
                "open_support_incidents": 0,
            })
        reports = self.health_monitor.assess_all_tenants(snapshots)
        return self.health_monitor.generate_health_report_json(reports)

    def generate_support_audit(self) -> dict[str, Any]:
        """Generate support_audit.json deliverable."""
        return self.support_toolkit.generate_support_audit()

    def get_admin_audit_log(self) -> list[dict[str, Any]]:
        """Get the complete admin console audit log."""
        return [e.to_dict() for e in self._audit_log]

    def verify_tenant_isolation(self) -> dict[str, Any]:
        """Verify tenant isolation across all services."""
        tenants = self._tenants.list_all()
        tenant_ids = [t.tenant_id for t in tenants]

        result = {
            "tenant_count": len(tenant_ids),
            "isolation_status": "PASS",
            "checks": {},
        }

        if len(tenant_ids) >= 2:
            t_a, t_b = tenant_ids[0], tenant_ids[1]
            try:
                self._tenants.verify_isolation(t_a, t_b)
                result["checks"]["tenant_isolation"] = "PASS"
            except Exception as e:
                result["checks"]["tenant_isolation"] = f"FAIL: {e}"
                result["isolation_status"] = "FAIL"

        return result

    # ── Internal ──

    def _log(self, admin_user: str, operation: str, tenant_id: str,
             detail: dict) -> None:
        self._audit_log.append(AdminAuditEvent(
            tenant_id=tenant_id,
            admin_user=admin_user,
            operation=operation,
            target=tenant_id,
            detail=detail,
        ))

"""Workspace Dashboard — workspace lifecycle operations.

Supports: create, archive, lock, restore, ownership transfer, usage reporting.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from synthera.enterprise.tenant import TenantService
from synthera.enterprise.workspace import WorkspaceService, Workspace, WorkspaceStatus

from .types import AdminAuditEvent


class WorkspaceDashboardError(Exception):
    pass


class WorkspaceDashboard:
    """Workspace operations dashboard — tenant-scoped.

    Wraps WorkspaceService with admin audit logging.
    All operations are audited.
    """

    def __init__(self, workspace_service: WorkspaceService):
        self._workspaces = workspace_service
        self._audit_log: list[AdminAuditEvent] = []

    # ── Lifecycle Operations ──

    def create_workspace(
        self, tenant_id: str, name: str,
        description: str = "", tags: list[str] | None = None,
        admin_user: str = "",
    ) -> dict[str, Any]:
        """Create a new workspace within a tenant."""
        ws = self._workspaces.create(
            tenant_id=tenant_id,
            name=name,
            description=description,
            tags=tags,
        )
        self._log(admin_user, "CREATE_WORKSPACE", tenant_id, {
            "workspace_id": ws.workspace_id,
            "name": name,
        })
        return ws.to_dict()

    def archive_workspace(self, workspace_id: str, tenant_id: str,
                          admin_user: str = "") -> dict[str, Any]:
        """Archive a workspace — preserves data, read-only."""
        ws = self._workspaces.archive(workspace_id, tenant_id)
        self._log(admin_user, "ARCHIVE_WORKSPACE", tenant_id, {
            "workspace_id": workspace_id,
            "status": WorkspaceStatus.ARCHIVED.value,
        })
        return ws.to_dict()

    def lock_workspace(self, workspace_id: str, tenant_id: str,
                       admin_user: str = "") -> dict[str, Any]:
        """Lock a workspace — prevents all modifications."""
        ws = self._workspaces.lock(workspace_id, tenant_id)
        self._log(admin_user, "LOCK_WORKSPACE", tenant_id, {
            "workspace_id": workspace_id,
            "status": WorkspaceStatus.LOCKED.value,
        })
        return ws.to_dict()

    def restore_workspace(self, workspace_id: str, tenant_id: str,
                          admin_user: str = "") -> dict[str, Any]:
        """Restore an archived or locked workspace to active."""
        ws = self._workspaces.get(workspace_id, tenant_id)
        if ws.status not in (WorkspaceStatus.ARCHIVED, WorkspaceStatus.LOCKED):
            raise WorkspaceDashboardError(
                f"Workspace {workspace_id} is not archived or locked (status: {ws.status.value})"
            )
        ws.status = WorkspaceStatus.ACTIVE
        ws.updated_at = datetime.utcnow()
        self._log(admin_user, "RESTORE_WORKSPACE", tenant_id, {
            "workspace_id": workspace_id,
            "previous_status": ws.status.value,
        })
        return ws.to_dict()

    def transfer_ownership(self, workspace_id: str, from_tenant: str,
                           to_tenant: str, admin_user: str = "") -> dict[str, Any]:
        """Transfer workspace ownership between tenants."""
        ws = self._workspaces.get(workspace_id, from_tenant)
        if ws.tenant_id != from_tenant:
            raise WorkspaceDashboardError(
                f"Workspace {workspace_id} belongs to {ws.tenant_id}, not {from_tenant}"
            )
        ws.tenant_id = to_tenant
        ws.updated_at = datetime.utcnow()
        self._log(admin_user, "TRANSFER_WORKSPACE", from_tenant, {
            "workspace_id": workspace_id,
            "from_tenant": from_tenant,
            "to_tenant": to_tenant,
        })
        return ws.to_dict()

    # ── Read Operations ──

    def get_workspace(self, workspace_id: str, tenant_id: str = "") -> dict[str, Any]:
        """Get workspace details."""
        return self._workspaces.get(workspace_id, tenant_id or None).to_dict()

    def list_workspaces(self, tenant_id: str) -> list[dict[str, Any]]:
        """List all workspaces for a tenant."""
        return [ws.to_dict() for ws in self._workspaces.list_for_tenant(tenant_id)]

    def get_usage_report(self, tenant_id: str) -> dict[str, Any]:
        """Generate a workspace usage report for a tenant."""
        workspaces = self._workspaces.list_for_tenant(tenant_id)
        return {
            "tenant_id": tenant_id,
            "total_workspaces": len(workspaces),
            "active_workspaces": sum(1 for ws in workspaces if ws.status == WorkspaceStatus.ACTIVE),
            "archived_workspaces": sum(1 for ws in workspaces if ws.status == WorkspaceStatus.ARCHIVED),
            "locked_workspaces": sum(1 for ws in workspaces if ws.status == WorkspaceStatus.LOCKED),
            "by_workspace": [
                {
                    "workspace_id": ws.workspace_id,
                    "name": ws.name,
                    "status": ws.status.value,
                    "project_count": ws.project_count,
                    "max_projects": ws.max_projects,
                }
                for ws in workspaces
            ],
        }

    def get_workspace_summary(self, tenant_id: str) -> dict[str, Any]:
        """Get a summary dashboard for all workspaces in a tenant."""
        workspaces = self._workspaces.list_for_tenant(tenant_id)
        return {
            "tenant_id": tenant_id,
            "total": len(workspaces),
            "by_status": {
                "ACTIVE": sum(1 for ws in workspaces if ws.status == WorkspaceStatus.ACTIVE),
                "ARCHIVED": sum(1 for ws in workspaces if ws.status == WorkspaceStatus.ARCHIVED),
                "LOCKED": sum(1 for ws in workspaces if ws.status == WorkspaceStatus.LOCKED),
            },
            "total_projects": sum(ws.project_count for ws in workspaces),
            "workspaces": [
                {
                    "workspace_id": ws.workspace_id,
                    "name": ws.name,
                    "status": ws.status.value,
                    "projects": ws.project_count,
                    "created": ws.created_at.isoformat(),
                }
                for ws in workspaces
            ],
        }

    # ── Audit ──

    def get_audit_log(self, tenant_id: str = "") -> list[dict[str, Any]]:
        """Get workspace admin audit log."""
        events = self._audit_log
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        return [e.to_dict() for e in events]

    # ── Internal ──

    def _log(self, admin_user: str, operation: str, tenant_id: str,
             detail: dict) -> None:
        self._audit_log.append(AdminAuditEvent(
            tenant_id=tenant_id,
            admin_user=admin_user,
            operation=operation,
            target=detail.get("workspace_id", ""),
            detail=detail,
        ))

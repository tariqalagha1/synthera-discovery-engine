"""Enterprise Workspace Service — VS-0008.

Workspaces are tenant-scoped organizational units that contain projects.
Each workspace has its own RBAC assignments, quota limits, and audit scope.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import uuid4

from synthera.enterprise.tenant import TenantService, TenantIsolationError, TenantQuotaExceededError


class WorkspaceStatus(str, Enum):
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"
    LOCKED = "LOCKED"


@dataclass
class Workspace:
    workspace_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    name: str = ""
    description: str = ""
    status: WorkspaceStatus = WorkspaceStatus.ACTIVE
    max_projects: int = 10
    project_count: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "workspace_id": self.workspace_id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "description": self.description,
            "status": self.status.value,
            "max_projects": self.max_projects,
            "project_count": self.project_count,
            "created_at": self.created_at.isoformat(),
            "tags": self.tags,
        }


class WorkspaceIsolationError(Exception):
    pass


class WorkspaceService:
    """Manages workspace lifecycle scoped to tenants.

    Workspaces are strictly scoped to one tenant. No cross-workspace
    access is permitted without explicit authorization.
    """

    def __init__(self, tenant_service: TenantService):
        self._tenant_service = tenant_service
        self._workspaces: dict[str, Workspace] = {}
        # tenant_id → [workspace_ids]
        self._tenant_workspaces: dict[str, list[str]] = {}

    def create(self, tenant_id: str, name: str, description: str = "",
               tags: list[str] | None = None) -> Workspace:
        """Create a new workspace within a tenant."""
        tenant = self._tenant_service.get(tenant_id)

        # Quota check
        existing = self._tenant_workspaces.get(tenant_id, [])
        if len(existing) >= tenant.max_workspaces:
            raise TenantQuotaExceededError(
                f"Tenant {tenant_id} has reached workspace limit ({tenant.max_workspaces})"
            )

        ws = Workspace(
            tenant_id=tenant_id,
            name=name,
            description=description,
            tags=tags or [],
        )
        self._workspaces[ws.workspace_id] = ws
        if tenant_id not in self._tenant_workspaces:
            self._tenant_workspaces[tenant_id] = []
        self._tenant_workspaces[tenant_id].append(ws.workspace_id)
        return ws

    def get(self, workspace_id: str, tenant_id: str | None = None) -> Workspace:
        ws = self._workspaces.get(workspace_id)
        if ws is None:
            raise WorkspaceIsolationError(f"Workspace {workspace_id} not found")
        if tenant_id and ws.tenant_id != tenant_id:
            raise WorkspaceIsolationError(
                f"Workspace {workspace_id} does not belong to tenant {tenant_id}"
            )
        return ws

    def list_for_tenant(self, tenant_id: str) -> list[Workspace]:
        ws_ids = self._tenant_workspaces.get(tenant_id, [])
        return [self._workspaces[wid] for wid in ws_ids if wid in self._workspaces]

    def archive(self, workspace_id: str, tenant_id: str) -> Workspace:
        ws = self.get(workspace_id, tenant_id)
        ws.status = WorkspaceStatus.ARCHIVED
        ws.updated_at = datetime.utcnow()
        return ws

    def lock(self, workspace_id: str, tenant_id: str) -> Workspace:
        ws = self.get(workspace_id, tenant_id)
        ws.status = WorkspaceStatus.LOCKED
        ws.updated_at = datetime.utcnow()
        return ws

    def verify_isolation(self, tenant_a_id: str, tenant_b_id: str) -> None:
        """Verify workspaces from different tenants are isolated."""
        ws_a = self._tenant_workspaces.get(tenant_a_id, [])
        ws_b = self._tenant_workspaces.get(tenant_b_id, [])
        overlap = set(ws_a) & set(ws_b)
        if overlap:
            raise WorkspaceIsolationError(
                f"Cross-tenant workspace contamination detected: {overlap}"
            )

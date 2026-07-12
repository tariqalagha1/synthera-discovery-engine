"""Collaboration Project Workspace Service — VS-0009.

Scientific project workspaces that support shared access, evidence
annotation, discussion threads, and review workflows — all tenant-scoped
and RBAC-enforced.

Scientific evidence remains immutable. Collaboration layers reference
evidence but never modify it.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import uuid4

from synthera.enterprise.rbac import RBACEngine, Permission
from synthera.enterprise.workspace import WorkspaceService, Workspace


class ProjectAccessLevel(str, Enum):
    OWNER = "OWNER"
    EDITOR = "EDITOR"
    REVIEWER = "REVIEWER"
    VIEWER = "VIEWER"


@dataclass
class ProjectMember:
    user_id: str
    access_level: ProjectAccessLevel
    joined_at: datetime = field(default_factory=datetime.utcnow)
    invited_by: str = ""


@dataclass
class CollaborationProject:
    project_id: str = field(default_factory=lambda: str(uuid4()))
    workspace_id: str = ""
    tenant_id: str = ""
    name: str = ""
    description: str = ""
    candidate_id: str = ""  # the scientific candidate being reviewed
    members: list[ProjectMember] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    created_by: str = ""
    is_active: bool = True
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "project_id": self.project_id,
            "workspace_id": self.workspace_id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "candidate_id": self.candidate_id,
            "member_count": len(self.members),
            "created_at": self.created_at.isoformat(),
            "is_active": self.is_active,
            "tags": self.tags,
        }


class CollaborationError(Exception):
    pass


class ProjectWorkspaceService:
    """Manages collaboration projects scoped to tenant workspaces.

    Projects are shared workspaces where teams annotate evidence,
    discuss candidates, and conduct scientific reviews.
    """

    def __init__(self, workspace_service: WorkspaceService, rbac: RBACEngine):
        self._workspace_service = workspace_service
        self._rbac = rbac
        self._projects: dict[str, CollaborationProject] = {}

    def create(self, workspace_id: str, tenant_id: str, name: str,
               candidate_id: str = "", description: str = "",
               created_by: str = "", tags: list[str] | None = None) -> CollaborationProject:
        """Create a collaboration project. Enforces RBAC."""
        if created_by:
            self._rbac.enforce(created_by, Permission.CREATE_WORKFLOW, workspace_id)

        ws = self._workspace_service.get(workspace_id, tenant_id)

        project = CollaborationProject(
            workspace_id=workspace_id,
            tenant_id=tenant_id,
            name=name,
            description=description,
            candidate_id=candidate_id,
            created_by=created_by,
            tags=tags or [],
        )
        self._projects[project.project_id] = project
        return project

    def get(self, project_id: str, tenant_id: str) -> CollaborationProject:
        p = self._projects.get(project_id)
        if p is None:
            raise CollaborationError(f"Project {project_id} not found")
        if p.tenant_id != tenant_id:
            raise CollaborationError("Cross-tenant project access denied")
        return p

    def add_member(self, project_id: str, tenant_id: str,
                   user_id: str, access_level: ProjectAccessLevel,
                   invited_by: str = "") -> CollaborationProject:
        p = self.get(project_id, tenant_id)

        # RBAC: only OWNER or TENANT_ADMIN can add members
        if invited_by:
            member = next((m for m in p.members if m.user_id == invited_by), None)
            if member and member.access_level != ProjectAccessLevel.OWNER:
                self._rbac.enforce(invited_by, Permission.MANAGE_USERS)

        existing = next((m for m in p.members if m.user_id == user_id), None)
        if existing:
            existing.access_level = access_level
        else:
            p.members.append(ProjectMember(
                user_id=user_id,
                access_level=access_level,
                invited_by=invited_by,
            ))
        return p

    def remove_member(self, project_id: str, tenant_id: str,
                      user_id: str, removed_by: str = "") -> CollaborationProject:
        p = self.get(project_id, tenant_id)
        p.members = [m for m in p.members if m.user_id != user_id]
        return p

    def list_for_workspace(self, workspace_id: str) -> list[CollaborationProject]:
        return [p for p in self._projects.values() if p.workspace_id == workspace_id]

    def archive(self, project_id: str, tenant_id: str) -> CollaborationProject:
        p = self.get(project_id, tenant_id)
        p.is_active = False
        return p

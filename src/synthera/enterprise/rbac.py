"""Enterprise RBAC Engine — VS-0008.

Role-Based Access Control with 8 standard roles, permission hierarchies,
and strict tenant-scoped enforcement at API, artifact, workflow, and registry layers.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from uuid import uuid4


class Role(str, Enum):
    TENANT_ADMIN = "TENANT_ADMIN"
    SCIENTIFIC_DIRECTOR = "SCIENTIFIC_DIRECTOR"
    RESEARCH_LEAD = "RESEARCH_LEAD"
    SCIENTIST = "SCIENTIST"
    REVIEWER = "REVIEWER"
    AUDITOR = "AUDITOR"
    VIEWER = "VIEWER"
    BILLING_ADMIN = "BILLING_ADMIN"


class Permission(str, Enum):
    # Workspace management
    CREATE_WORKSPACE = "CREATE_WORKSPACE"
    DELETE_WORKSPACE = "DELETE_WORKSPACE"
    MANAGE_WORKSPACE = "MANAGE_WORKSPACE"

    # Workflow (project) management
    CREATE_WORKFLOW = "CREATE_WORKFLOW"
    EXECUTE_WORKFLOW = "EXECUTE_WORKFLOW"
    CANCEL_WORKFLOW = "CANCEL_WORKFLOW"
    READ_WORKFLOW = "READ_WORKFLOW"

    # Scientific data access
    READ_ARTIFACTS = "READ_ARTIFACTS"
    WRITE_ARTIFACTS = "WRITE_ARTIFACTS"
    DELETE_ARTIFACTS = "DELETE_ARTIFACTS"

    # Review and governance
    REVIEW_HYPOTHESIS = "REVIEW_HYPOTHESIS"
    APPROVE_PUBLICATION = "APPROVE_PUBLICATION"
    ESCALATE = "ESCALATE"

    # Audit
    READ_AUDIT_LOGS = "READ_AUDIT_LOGS"
    EXPORT_AUDIT_LOGS = "EXPORT_AUDIT_LOGS"

    # User management
    MANAGE_USERS = "MANAGE_USERS"
    ASSIGN_ROLES = "ASSIGN_ROLES"

    # Billing
    VIEW_BILLING = "VIEW_BILLING"
    MANAGE_BILLING = "MANAGE_BILLING"

    # System
    VIEW_USAGE = "VIEW_USAGE"
    VIEW_REGISTRY = "VIEW_REGISTRY"


# Permission assignments per role
ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.TENANT_ADMIN: {
        Permission.CREATE_WORKSPACE, Permission.DELETE_WORKSPACE,
        Permission.MANAGE_WORKSPACE, Permission.MANAGE_USERS,
        Permission.ASSIGN_ROLES, Permission.READ_AUDIT_LOGS,
        Permission.EXPORT_AUDIT_LOGS, Permission.VIEW_BILLING,
        Permission.MANAGE_BILLING, Permission.VIEW_USAGE,
        Permission.VIEW_REGISTRY, Permission.READ_WORKFLOW,
        Permission.READ_ARTIFACTS,
        Permission.CREATE_WORKFLOW, Permission.EXECUTE_WORKFLOW,
        Permission.REVIEW_HYPOTHESIS, Permission.APPROVE_PUBLICATION,
    },
    Role.SCIENTIFIC_DIRECTOR: {
        Permission.CREATE_WORKSPACE, Permission.CREATE_WORKFLOW,
        Permission.EXECUTE_WORKFLOW, Permission.CANCEL_WORKFLOW,
        Permission.READ_WORKFLOW, Permission.READ_ARTIFACTS,
        Permission.WRITE_ARTIFACTS, Permission.REVIEW_HYPOTHESIS,
        Permission.APPROVE_PUBLICATION, Permission.ESCALATE,
        Permission.READ_AUDIT_LOGS, Permission.VIEW_USAGE,
        Permission.VIEW_REGISTRY, Permission.MANAGE_WORKSPACE,
    },
    Role.RESEARCH_LEAD: {
        Permission.CREATE_WORKFLOW, Permission.EXECUTE_WORKFLOW,
        Permission.CANCEL_WORKFLOW, Permission.READ_WORKFLOW,
        Permission.READ_ARTIFACTS, Permission.WRITE_ARTIFACTS,
        Permission.REVIEW_HYPOTHESIS, Permission.ESCALATE,
        Permission.VIEW_USAGE, Permission.VIEW_REGISTRY,
        Permission.MANAGE_WORKSPACE,
    },
    Role.SCIENTIST: {
        Permission.CREATE_WORKFLOW, Permission.EXECUTE_WORKFLOW,
        Permission.READ_WORKFLOW, Permission.READ_ARTIFACTS,
        Permission.WRITE_ARTIFACTS, Permission.VIEW_REGISTRY,
    },
    Role.REVIEWER: {
        Permission.READ_WORKFLOW, Permission.READ_ARTIFACTS,
        Permission.REVIEW_HYPOTHESIS, Permission.ESCALATE,
        Permission.VIEW_REGISTRY,
    },
    Role.AUDITOR: {
        Permission.READ_AUDIT_LOGS, Permission.EXPORT_AUDIT_LOGS,
        Permission.READ_WORKFLOW, Permission.READ_ARTIFACTS,
        Permission.VIEW_USAGE, Permission.VIEW_REGISTRY,
    },
    Role.VIEWER: {
        Permission.READ_WORKFLOW, Permission.READ_ARTIFACTS,
        Permission.VIEW_REGISTRY,
    },
    Role.BILLING_ADMIN: {
        Permission.VIEW_BILLING, Permission.MANAGE_BILLING,
        Permission.VIEW_USAGE, Permission.READ_AUDIT_LOGS,
    },
}


@dataclass
class User:
    user_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    email: str = ""
    display_name: str = ""
    roles: list[Role] = field(default_factory=list)
    is_active: bool = True

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "tenant_id": self.tenant_id,
            "email": self.email,
            "display_name": self.display_name,
            "roles": [r.value for r in self.roles],
            "is_active": self.is_active,
        }


class RBACError(Exception):
    pass


class RBACEngine:
    """Tenant-scoped RBAC engine with role-based permission enforcement.

    Enforcement layers:
    1. API layer — check permission before executing endpoint
    2. Artifact layer — check permission before read/write
    3. Workflow layer — check permission before workflow operations
    4. Registry layer — check permission before registry access
    """

    def __init__(self):
        self._users: dict[str, User] = {}
        # tenant_id → workspace_id → user_id → roles
        self._workspace_assignments: dict[str, dict[str, dict[str, list[Role]]]] = {}

    def create_user(self, tenant_id: str, email: str, display_name: str,
                    roles: list[Role] | None = None) -> User:
        user = User(
            tenant_id=tenant_id,
            email=email,
            display_name=display_name,
            roles=roles or [],
        )
        self._users[user.user_id] = user
        return user

    def assign_role(self, user_id: str, role: Role, workspace_id: str | None = None,
                    caller_tenant_id: str | None = None) -> User:
        """Assign a role to a user, optionally scoped to a workspace."""
        user = self._users.get(user_id)
        if user is None:
            raise RBACError(f"User {user_id} not found")

        if caller_tenant_id and user.tenant_id != caller_tenant_id:
            raise RBACError("Cannot assign roles across tenant boundaries")

        if workspace_id:
            # Workspace-scoped role
            tenant = user.tenant_id
            if tenant not in self._workspace_assignments:
                self._workspace_assignments[tenant] = {}
            if workspace_id not in self._workspace_assignments[tenant]:
                self._workspace_assignments[tenant][workspace_id] = {}
            if user_id not in self._workspace_assignments[tenant][workspace_id]:
                self._workspace_assignments[tenant][workspace_id][user_id] = []
            if role not in self._workspace_assignments[tenant][workspace_id][user_id]:
                self._workspace_assignments[tenant][workspace_id][user_id].append(role)
        else:
            # Tenant-level role
            if role not in user.roles:
                user.roles.append(role)

        return user

    def revoke_role(self, user_id: str, role: Role, workspace_id: str | None = None) -> User:
        user = self._users.get(user_id)
        if user is None:
            raise RBACError(f"User {user_id} not found")

        if workspace_id:
            ws_roles = (self._workspace_assignments
                        .get(user.tenant_id, {})
                        .get(workspace_id, {})
                        .get(user_id, []))
            if role in ws_roles:
                ws_roles.remove(role)
        else:
            if role in user.roles:
                user.roles.remove(role)
        return user

    def get_permissions(self, user_id: str, workspace_id: str | None = None) -> set[Permission]:
        """Compute effective permissions for a user in a context."""
        user = self._users.get(user_id)
        if user is None:
            return set()

        permissions: set[Permission] = set()

        # Tenant-level role permissions
        for role in user.roles:
            permissions.update(ROLE_PERMISSIONS.get(role, set()))

        # Workspace-scoped role permissions
        if workspace_id:
            ws_roles = (self._workspace_assignments
                        .get(user.tenant_id, {})
                        .get(workspace_id, {})
                        .get(user_id, []))
            for role in ws_roles:
                permissions.update(ROLE_PERMISSIONS.get(role, set()))

        return permissions

    def check_permission(self, user_id: str, permission: Permission,
                         workspace_id: str | None = None) -> bool:
        """Check if a user has a specific permission."""
        if not self._users.get(user_id):
            return False
        permissions = self.get_permissions(user_id, workspace_id)
        return permission in permissions

    def enforce(self, user_id: str, permission: Permission,
                workspace_id: str | None = None) -> None:
        """Enforce a permission — raises RBACError if not granted."""
        if not self.check_permission(user_id, permission, workspace_id):
            user_email = self._users.get(user_id, User()).email
            raise RBACError(
                f"User {user_email} ({user_id}) lacks permission {permission.value}"
            )

    def get_users_for_tenant(self, tenant_id: str) -> list[User]:
        return [u for u in self._users.values() if u.tenant_id == tenant_id]

    def verify_tenant_isolation(self, tenant_a_id: str, tenant_b_id: str) -> None:
        """Verify no RBAC cross-tenant leakage."""
        users_a = {u.user_id for u in self._users.values() if u.tenant_id == tenant_a_id}
        # Verify user B cannot access tenant A's workspace assignments
        if tenant_a_id in self._workspace_assignments:
            for ws_id, ws_users in self._workspace_assignments[tenant_a_id].items():
                tenant_b_users = {uid for uid in ws_users
                                  if self._users.get(uid, User()).tenant_id == tenant_b_id}
                if tenant_b_users:
                    raise RBACError(
                        f"Cross-tenant RBAC contamination: tenant {tenant_b_id} users "
                        f"assigned to tenant {tenant_a_id} workspace {ws_id}"
                    )

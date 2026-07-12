"""Role Mapper — external group/role → Synthera RBAC role mapping engine.

Maps external identity provider groups and roles to Synthera
RBAC roles using configurable priority-ordered rules.
Default mappings provide sensible fallbacks.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from typing import Any

from synthera.enterprise.rbac import Role, RBACEngine

from .identity_types import (
    FederatedIdentity, RoleMappingRule,
)


class RoleMapper:
    """Maps external IdP groups/roles to Synthera RBAC roles.

    Rules are priority-ordered. First matching rule wins.
    Default fallback mappings handle common enterprise patterns.
    """

    # Default mapping: common enterprise group patterns → Synthera roles
    DEFAULT_MAPPINGS: dict[str, Role] = {
        "admin": Role.TENANT_ADMIN,
        "administrator": Role.TENANT_ADMIN,
        "scientific_director": Role.SCIENTIFIC_DIRECTOR,
        "director": Role.SCIENTIFIC_DIRECTOR,
        "research_lead": Role.RESEARCH_LEAD,
        "lead": Role.RESEARCH_LEAD,
        "scientist": Role.SCIENTIST,
        "researcher": Role.SCIENTIST,
        "reviewer": Role.REVIEWER,
        "auditor": Role.AUDITOR,
        "billing_admin": Role.BILLING_ADMIN,
        "viewer": Role.VIEWER,
    }

    # Groups that should NEVER get elevated roles
    RESTRICTED_GROUPS: set[str] = {"intern", "contractor", "guest", "external"}

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._rules: dict[str, list[RoleMappingRule]] = {}  # tenant_id → [rules]

    # ── Rule Management ──

    def add_rule(self, tenant_id: str, external_group: str,
                 synthera_role: str, priority: int = 0,
                 provider_id: str = "") -> RoleMappingRule:
        """Add a custom role mapping rule."""
        # Validate the role
        Role(synthera_role.upper())

        rule = RoleMappingRule(
            tenant_id=tenant_id,
            provider_id=provider_id,
            external_group=external_group.lower(),
            synthera_role=synthera_role.upper(),
            priority=priority,
        )
        if tenant_id not in self._rules:
            self._rules[tenant_id] = []
        self._rules[tenant_id].append(rule)
        # Sort by priority (highest first), then by when created
        self._rules[tenant_id].sort(key=lambda r: (-r.priority, r.created_at))
        return rule

    def remove_rule(self, rule_id: str) -> bool:
        """Remove a custom mapping rule."""
        for tid, rules in self._rules.items():
            for r in rules:
                if r.rule_id == rule_id:
                    rules.remove(r)
                    return True
        return False

    def get_rules(self, tenant_id: str) -> list[dict]:
        """Get all mapping rules for a tenant."""
        return [r.to_dict() for r in self._rules.get(tenant_id, [])]

    # ── Role Resolution ──

    def map_roles(self, identity: FederatedIdentity) -> list[Role]:
        """Map an external identity to Synthera roles.

        Resolution order:
        1. Custom tenant rules (highest priority first)
        2. Direct external role matching
        3. Default group pattern matching
        4. Fallback: VIEWER
        """
        resolved: set[Role] = set()

        # 1. Custom rules
        custom_rules = self._rules.get(identity.tenant_id, [])
        for rule in custom_rules:
            if rule.external_group.lower() in [g.lower() for g in identity.external_groups]:
                try:
                    resolved.add(Role(rule.synthera_role))
                except ValueError:
                    pass  # Skip invalid role

        # 2. Direct external role matching
        for ext_role in identity.external_roles:
            role_name = ext_role.upper()
            try:
                resolved.add(Role(role_name))
            except ValueError:
                pass  # Not a Synthera role, try mapping

        # 3. Default group pattern matching
        for group in identity.external_groups:
            group_lower = group.lower()
            # Skip restricted groups — never get elevated access
            if any(restricted in group_lower for restricted in self.RESTRICTED_GROUPS):
                resolved.add(Role.VIEWER)
                continue

            # Try exact match
            if group_lower in self.DEFAULT_MAPPINGS:
                resolved.add(self.DEFAULT_MAPPINGS[group_lower])
                continue

            # Try partial match (e.g., "pharma_admin" matches "admin")
            for pattern, role in self.DEFAULT_MAPPINGS.items():
                if pattern in group_lower:
                    resolved.add(role)
                    break

        # 4. Fallback
        if not resolved:
            resolved.add(Role.VIEWER)

        return list(resolved)

    def map_and_assign(self, identity: FederatedIdentity,
                       user_id: str) -> list[Role]:
        """Map external roles to Synthera roles AND assign them to the user.

        Returns the list of assigned roles.
        """
        roles = self.map_roles(identity)

        # Clear existing roles, assign new ones
        user = self._rbac._users.get(user_id)
        if user:
            user.roles = []
            for role in roles:
                if role not in user.roles:
                    user.roles.append(role)

        return roles

    # ── Access Analysis ──

    def get_effective_permissions(self, identity: FederatedIdentity,
                                   user_id: str) -> dict[str, Any]:
        """Get effective permissions for a federated identity."""
        roles = self.map_roles(identity)
        # Simulate what the user would get
        from synthera.enterprise.rbac import ROLE_PERMISSIONS

        permissions: set[str] = set()
        for role in roles:
            for perm in ROLE_PERMISSIONS.get(role, set()):
                permissions.add(perm.value)

        return {
            "user_id": user_id,
            "external_id": identity.external_id,
            "email": identity.email,
            "mapped_roles": [r.value for r in roles],
            "permissions": sorted(permissions),
            "permission_count": len(permissions),
        }

    def detect_overprivileged(self, identity: FederatedIdentity) -> list[str]:
        """Detect potentially overprivileged role assignments."""
        warnings: list[str] = []
        roles = self.map_roles(identity)

        # ADMIN + any other role is usually overprivileged
        has_admin = Role.TENANT_ADMIN in roles
        if has_admin and len(roles) > 1:
            warnings.append(
                f"User has TENANT_ADMIN plus {len(roles) - 1} additional roles — "
                "consider consolidating to TENANT_ADMIN only"
            )

        return warnings

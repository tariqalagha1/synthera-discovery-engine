"""Identity Service — unified enterprise identity orchestrator.

Provides: enterprise SSO/federation, identity lifecycle management,
role synchronization, access governance, and audit.

No architecture redesign. No schema modifications. No control plane changes.
Preserves tenant isolation, auditability, and RBAC guarantees.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from synthera.enterprise.rbac import RBACEngine, Role
from synthera.enterprise.tenant import TenantService

from .identity_types import (
    IdentityProviderConfig, FederatedIdentity, FederationProtocol,
    IdentityProviderStatus, RoleMappingRule,
)
from .identity_provider import IdentityProviderRegistry
from .role_mapper import RoleMapper
from .provisioning_engine import ProvisioningEngine
from .access_governance import AccessGovernance


class IdentityService:
    """Enterprise identity and access management orchestrator.

    Eliminates identity friction. Customers integrate their existing
    IdP (Okta, Azure AD, Ping, etc.) and Synthera handles the rest.
    """

    def __init__(self, rbac: RBACEngine, tenant_service: TenantService):
        self._rbac = rbac
        self._tenants = tenant_service

        self.providers = IdentityProviderRegistry()
        self.mapper = RoleMapper(rbac)
        self.provisioning = ProvisioningEngine(rbac, self.mapper)
        self.governance = AccessGovernance(rbac)

        self._audit_log: list[dict] = []

    # ── Identity Provider Management ──

    def register_provider(
        self, tenant_id: str, name: str, protocol: str,
        issuer_url: str = "", client_id: str = "",
        **kwargs,
    ) -> dict[str, Any]:
        """Register an external identity provider for a tenant.

        Supports OIDC, SAML, LDAP, and custom protocols.
        """
        self._tenants.get(tenant_id)  # Validate tenant exists

        config = IdentityProviderConfig(
            tenant_id=tenant_id,
            name=name,
            protocol=FederationProtocol(protocol.upper()),
            issuer_url=issuer_url,
            client_id=client_id,
            **{k: v for k, v in kwargs.items()
               if k in IdentityProviderConfig.__dataclass_fields__},
        )

        self.providers.register(config)
        self._audit("PROVIDER_REGISTERED", tenant_id, {
            "provider_id": config.provider_id,
            "name": name,
            "protocol": protocol,
        })
        return config.to_dict()

    def activate_provider(self, provider_id: str) -> dict[str, Any]:
        """Activate an identity provider."""
        provider = self.providers.activate(provider_id)
        self._audit("PROVIDER_ACTIVATED", provider.config.tenant_id, {
            "provider_id": provider_id,
        })
        return provider.config.to_dict()

    def deactivate_provider(self, provider_id: str) -> dict[str, Any]:
        """Deactivate an identity provider."""
        provider = self.providers.deactivate(provider_id)
        self._audit("PROVIDER_DEACTIVATED", provider.config.tenant_id, {
            "provider_id": provider_id,
        })
        return provider.config.to_dict()

    def get_providers(self, tenant_id: str) -> list[dict]:
        """Get all identity providers for a tenant."""
        return [p.config.to_dict() for p in self.providers.get_for_tenant(tenant_id)]

    # ── Federation ──

    def authenticate_federated_user(
        self, provider_id: str, claims: dict[str, Any],
    ) -> dict[str, Any]:
        """Authenticate a user via federated identity provider.

        Resolves the external identity, provisions or syncs the local user,
        and returns the authenticated user with effective permissions.
        """
        provider = self.providers.get(provider_id)
        identity = provider.resolve_user(claims)

        # Provision or sync
        result = self.provisioning.provision(identity)

        # Get effective permissions
        permissions = self.mapper.get_effective_permissions(
            identity, identity.mapped_user_id,
        )

        self._audit("FEDERATED_AUTH", identity.tenant_id, {
            "provider_id": provider_id,
            "external_id": identity.external_id,
            "user_id": identity.mapped_user_id,
            "email": identity.email,
        })

        return {
            "authenticated": True,
            "user": result.get("user", {}),
            "identity": identity.to_dict(),
            "permissions": permissions,
            "roles": [r.value for r in self.mapper.map_roles(identity)],
        }

    # ── Role Mapping ──

    def add_role_mapping(self, tenant_id: str, external_group: str,
                         synthera_role: str, priority: int = 0) -> dict[str, Any]:
        """Add a custom role mapping rule."""
        rule = self.mapper.add_rule(tenant_id, external_group, synthera_role, priority)
        self._audit("ROLE_MAPPING_ADDED", tenant_id, {
            "external_group": external_group,
            "synthera_role": synthera_role,
        })
        return rule.to_dict()

    def get_role_mappings(self, tenant_id: str) -> list[dict]:
        return self.mapper.get_rules(tenant_id)

    def get_effective_permissions(self, external_id: str) -> dict[str, Any]:
        """Get effective permissions for a federated user."""
        identity = self.provisioning.get_federated_user(external_id)
        if identity is None:
            return {"error": f"Federated user {external_id} not found"}
        return self.mapper.get_effective_permissions(
            identity, identity.mapped_user_id,
        )

    # ── User Lifecycle ──

    def deactivate_user(self, external_id: str) -> dict[str, Any]:
        """Deactivate a federated user."""
        result = self.provisioning.deactivate(external_id)
        identity = self.provisioning.get_federated_user(external_id)
        if identity:
            self._audit("USER_DEACTIVATED", identity.tenant_id, {
                "external_id": external_id,
                "user_id": identity.mapped_user_id,
            })
        return result

    def reactivate_user(self, external_id: str) -> dict[str, Any]:
        """Reactivate a federated user."""
        result = self.provisioning.reactivate(external_id)
        identity = self.provisioning.get_federated_user(external_id)
        if identity:
            self._audit("USER_REACTIVATED", identity.tenant_id, {
                "external_id": external_id,
            })
        return result

    def revoke_user_access(self, external_id: str) -> dict[str, Any]:
        """Full access revocation — deactivate + clear roles."""
        result = self.provisioning.revoke_access(external_id)
        identity = self.provisioning.get_federated_user(external_id)
        if identity:
            self._audit("ACCESS_REVOKED", identity.tenant_id, {
                "external_id": external_id,
                "user_id": identity.mapped_user_id,
            })
        return result

    def sync_user(self, external_id: str,
                  updated_claims: dict[str, Any] | None = None) -> dict[str, Any]:
        """Synchronize a user's roles and attributes from IdP."""
        return self.provisioning.sync(external_id, updated_claims)

    def sync_all_users(self, tenant_id: str) -> dict[str, Any]:
        """Synchronize all federated users for a tenant."""
        return self.provisioning.sync_all(tenant_id)

    # ── Access Governance ──

    def review_access(self, tenant_id: str, user_id: str,
                      reviewer: str) -> dict[str, Any]:
        """Perform an access review for a user."""
        review = self.governance.review_user_access(tenant_id, user_id, reviewer)
        self._audit("ACCESS_REVIEWED", tenant_id, {
            "user_id": user_id,
            "review_id": review.review_id,
            "status": review.status.value,
        })
        return review.to_dict()

    def review_all_access(self, tenant_id: str,
                          reviewer: str) -> list[dict]:
        """Review access for all users in a tenant."""
        reviews = self.governance.review_all_tenant_users(tenant_id, reviewer)
        self._audit("BATCH_ACCESS_REVIEW", tenant_id, {
            "users_reviewed": len(reviews),
        })
        return [r.to_dict() for r in reviews]

    def generate_certification_report(self, tenant_id: str) -> dict[str, Any]:
        """Generate an access certification report."""
        return self.governance.generate_certification_report(tenant_id).to_dict()

    def get_access_audit(self, tenant_id: str) -> dict[str, Any]:
        """Get a complete access audit for a tenant."""
        return self.governance.get_access_audit(tenant_id)

    # ── Deliverables ──

    def generate_identity_federation_report(self) -> dict[str, Any]:
        """Generate the identity_federation_report.json deliverable."""
        providers = self.providers.list_all()
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_providers": len(providers),
            "active_providers": sum(
                1 for p in providers
                if p["status"] == IdentityProviderStatus.ACTIVE.value
            ),
            "providers": providers,
            "by_protocol": {
                protocol.value: sum(
                    1 for p in providers if p["protocol"] == protocol.value
                )
                for protocol in FederationProtocol
            },
        }

    def generate_access_governance_report(self) -> dict[str, Any]:
        """Generate the access_governance_report.json deliverable."""
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_reviews": len(self.governance._reviews),
            "reviews": self.governance.get_reviews(),
            "sod_conflicts_checked": len(AccessGovernance.SOD_CONFLICTS),
            "elevated_roles_tracked": [r.value for r in AccessGovernance.ELEVATED_ROLES],
            "certification_period_days": AccessGovernance.CERTIFICATION_PERIOD_DAYS,
        }

    def get_audit_log(self) -> list[dict]:
        return self._audit_log

    # ── Internal ──

    def _audit(self, event: str, tenant_id: str, detail: dict) -> None:
        self._audit_log.append({
            "event": event,
            "tenant_id": tenant_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "detail": detail,
        })

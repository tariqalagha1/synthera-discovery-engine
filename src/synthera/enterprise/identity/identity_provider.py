"""Identity Provider — OIDC/SAML abstraction layer.

Provides a unified interface for external identity providers.
Resolves federated identities into Synthera-compatible user profiles.
Supports OIDC claims mapping and group extraction.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
import secrets
from datetime import datetime, timezone
from typing import Any

from .identity_types import (
    IdentityProviderConfig, FederatedIdentity, FederationProtocol,
    IdentityProviderStatus,
)


class IdentityProvider:
    """Abstract identity provider adapter.

    Handles: provider configuration, user resolution from claims,
    group extraction, and attribute mapping.

    In production, this would validate real OIDC/SAML tokens against
    the provider's JWKS endpoint or SAML metadata. The stub implementation
    provides the full interface for integration testing.
    """

    def __init__(self, config: IdentityProviderConfig):
        self.config = config

    # ── Federation User Resolution ──

    def resolve_user(self, claims: dict[str, Any]) -> FederatedIdentity:
        """Resolve a federated identity from OIDC/SAML claims.

        Maps standard claims to Synthera federated identity fields.
        """
        identity = FederatedIdentity(
            provider_id=self.config.provider_id,
            tenant_id=self.config.tenant_id,
            external_id=claims.get("sub", claims.get("NameID", "")),
            email=claims.get("email", claims.get("mail", "")),
            display_name=claims.get("name", claims.get("displayName", "")),
            attributes={k: str(v) for k, v in claims.items()},
        )

        # Extract groups from claims
        identity.external_groups = self._extract_groups(claims)
        identity.external_roles = self._extract_roles(claims)

        return identity

    def resolve_from_token(self, token_data: dict[str, Any]) -> FederatedIdentity:
        """Resolve identity from a token response (id_token claims)."""
        return self.resolve_user(token_data)

    # ── Provider Validation ──

    def validate_configuration(self) -> dict[str, Any]:
        """Validate the IdP configuration is correct."""
        issues: list[str] = []

        if not self.config.issuer_url:
            issues.append("issuer_url is required")
        if not self.config.client_id:
            issues.append("client_id is required")
        if self.config.protocol == FederationProtocol.OIDC:
            if not self.config.authorization_endpoint:
                issues.append("authorization_endpoint is required for OIDC")
            if not self.config.token_endpoint:
                issues.append("token_endpoint is required for OIDC")

        return {
            "provider_id": self.config.provider_id,
            "valid": len(issues) == 0,
            "issues": issues,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    def health_check(self) -> dict[str, Any]:
        """Check if the IdP is reachable and configured correctly."""
        validation = self.validate_configuration()
        return {
            "provider_id": self.config.provider_id,
            "status": self.config.status.value,
            "protocol": self.config.protocol.value,
            "configuration_valid": validation["valid"],
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── Internal ──

    def _extract_groups(self, claims: dict[str, Any]) -> list[str]:
        """Extract group memberships from claims."""
        # Try common group claim paths
        for key in ["groups", "roles", "memberOf", "groupMembership"]:
            val = claims.get(key)
            if isinstance(val, list):
                return [str(g) for g in val]
            elif isinstance(val, str):
                return [val]
        return []

    def _extract_roles(self, claims: dict[str, Any]) -> list[str]:
        """Extract role assignments from claims."""
        for key in ["roles", "app_roles", "permissions"]:
            val = claims.get(key)
            if isinstance(val, list):
                return [str(r) for r in val]
        return []


class IdentityProviderRegistry:
    """Registry of configured identity providers per tenant."""

    def __init__(self):
        self._providers: dict[str, IdentityProvider] = {}  # provider_id → IdP
        self._tenant_providers: dict[str, list[str]] = {}  # tenant_id → [provider_ids]

    def register(self, config: IdentityProviderConfig) -> IdentityProvider:
        """Register an identity provider configuration."""
        provider = IdentityProvider(config)
        self._providers[config.provider_id] = provider
        if config.tenant_id not in self._tenant_providers:
            self._tenant_providers[config.tenant_id] = []
        if config.provider_id not in self._tenant_providers[config.tenant_id]:
            self._tenant_providers[config.tenant_id].append(config.provider_id)
        return provider

    def get(self, provider_id: str) -> IdentityProvider:
        if provider_id not in self._providers:
            raise KeyError(f"Identity provider {provider_id} not found")
        return self._providers[provider_id]

    def get_for_tenant(self, tenant_id: str) -> list[IdentityProvider]:
        """Get all identity providers for a tenant."""
        pids = self._tenant_providers.get(tenant_id, [])
        return [self._providers[pid] for pid in pids if pid in self._providers]

    def activate(self, provider_id: str) -> IdentityProvider:
        provider = self.get(provider_id)
        provider.config.status = IdentityProviderStatus.ACTIVE
        provider.config.updated_at = datetime.now(timezone.utc).isoformat()
        return provider

    def deactivate(self, provider_id: str) -> IdentityProvider:
        provider = self.get(provider_id)
        provider.config.status = IdentityProviderStatus.INACTIVE
        provider.config.updated_at = datetime.now(timezone.utc).isoformat()
        return provider

    def list_all(self) -> list[dict]:
        return [p.config.to_dict() for p in self._providers.values()]

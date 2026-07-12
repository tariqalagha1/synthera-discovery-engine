"""Provisioning Engine — user lifecycle management for federated identities.

Handles: create, sync, deactivate, reactivate, deprovision, access revoke.
Integrates with RBACEngine and IdentityProvider for end-to-end lifecycle.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from synthera.enterprise.rbac import RBACEngine, Role, User

from .identity_types import (
    FederatedIdentity, SyncRecord, SyncStatus, UserLifecycleEvent,
)
from .role_mapper import RoleMapper


class ProvisioningEngine:
    """User lifecycle provisioning engine for federated identities.

    Manages the complete lifecycle: creation, synchronization,
    deactivation, reactivation, deprovisioning, and access revocation.
    """

    def __init__(self, rbac: RBACEngine, role_mapper: RoleMapper):
        self._rbac = rbac
        self._mapper = role_mapper
        self._sync_log: list[SyncRecord] = []
        self._federated_users: dict[str, FederatedIdentity] = {}  # external_id → identity

    # ── Provisioning ──

    def provision(self, identity: FederatedIdentity) -> dict[str, Any]:
        """Provision a new user from a federated identity.

        Creates the local user, maps roles, and records the sync event.
        Returns the user and sync details.
        """
        # Check if already provisioned
        if identity.external_id in self._federated_users:
            return self._sync_existing(identity)

        # Create local user
        roles = self._mapper.map_roles(identity)
        user = self._rbac.create_user(
            tenant_id=identity.tenant_id,
            email=identity.email,
            display_name=identity.display_name,
            roles=roles,
        )

        # Link federated identity
        identity.mapped_user_id = user.user_id
        identity.last_synced_at = datetime.now(timezone.utc).isoformat()
        self._federated_users[identity.external_id] = identity

        # Record sync
        self._sync_log.append(SyncRecord(
            tenant_id=identity.tenant_id,
            provider_id=identity.provider_id,
            external_id=identity.external_id,
            local_user_id=user.user_id,
            event=UserLifecycleEvent.CREATED,
            status=SyncStatus.SYNCED,
            detail={"roles": [r.value for r in roles]},
        ))

        return {
            "event": "CREATED",
            "user": user.to_dict(),
            "roles": [r.value for r in roles],
            "identity": identity.to_dict(),
        }

    def sync(self, external_id: str, updated_claims: dict[str, Any] | None = None) -> dict[str, Any]:
        """Synchronize an existing federated user with updated IdP data."""
        identity = self._federated_users.get(external_id)
        if identity is None:
            return {"error": f"No federated identity found for {external_id}"}

        user = self._rbac._users.get(identity.mapped_user_id)
        if user is None:
            return {"error": f"Local user {identity.mapped_user_id} not found"}

        # Update from claims if provided
        if updated_claims:
            identity.email = updated_claims.get("email", identity.email)
            identity.display_name = updated_claims.get("name", identity.display_name)
            identity.external_groups = updated_claims.get("groups", identity.external_groups)

        # Re-map roles
        new_roles = self._mapper.map_roles(identity)
        old_roles = [r.value for r in user.roles]

        user.roles = []
        for role in new_roles:
            if role not in user.roles:
                user.roles.append(role)

        identity.last_synced_at = datetime.now(timezone.utc).isoformat()

        # Detect role changes
        new_role_values = [r.value for r in new_roles]
        event = UserLifecycleEvent.UPDATED
        if set(old_roles) != set(new_role_values):
            event = UserLifecycleEvent.ROLE_CHANGED

        self._sync_log.append(SyncRecord(
            tenant_id=identity.tenant_id,
            provider_id=identity.provider_id,
            external_id=external_id,
            local_user_id=user.user_id,
            event=event,
            status=SyncStatus.SYNCED,
            detail={
                "old_roles": old_roles,
                "new_roles": new_role_values,
            },
        ))

        return {
            "event": event.value,
            "user": user.to_dict(),
            "roles_before": old_roles,
            "roles_after": new_role_values,
        }

    def deactivate(self, external_id: str) -> dict[str, Any]:
        """Deactivate a federated user — preserves data, revokes access."""
        identity = self._federated_users.get(external_id)
        if identity is None:
            return {"error": f"No federated identity found for {external_id}"}

        user = self._rbac._users.get(identity.mapped_user_id)
        if user:
            user.is_active = False

        self._sync_log.append(SyncRecord(
            tenant_id=identity.tenant_id,
            provider_id=identity.provider_id,
            external_id=external_id,
            local_user_id=identity.mapped_user_id,
            event=UserLifecycleEvent.DEACTIVATED,
            status=SyncStatus.SYNCED,
        ))

        return {
            "event": "DEACTIVATED",
            "external_id": external_id,
            "user_id": identity.mapped_user_id,
        }

    def reactivate(self, external_id: str) -> dict[str, Any]:
        """Reactivate a previously deactivated federated user."""
        identity = self._federated_users.get(external_id)
        if identity is None:
            return {"error": f"No federated identity found for {external_id}"}

        user = self._rbac._users.get(identity.mapped_user_id)
        if user:
            user.is_active = True

        self._sync_log.append(SyncRecord(
            tenant_id=identity.tenant_id,
            provider_id=identity.provider_id,
            external_id=external_id,
            local_user_id=identity.mapped_user_id,
            event=UserLifecycleEvent.REACTIVATED,
            status=SyncStatus.SYNCED,
        ))

        return {
            "event": "REACTIVATED",
            "external_id": external_id,
            "user_id": identity.mapped_user_id,
        }

    def revoke_access(self, external_id: str) -> dict[str, Any]:
        """Full access revocation — deactivate user, clear roles."""
        identity = self._federated_users.get(external_id)
        if identity is None:
            return {"error": f"No federated identity found for {external_id}"}

        user = self._rbac._users.get(identity.mapped_user_id)
        if user:
            user.is_active = False
            user.roles = []

        self._sync_log.append(SyncRecord(
            tenant_id=identity.tenant_id,
            provider_id=identity.provider_id,
            external_id=external_id,
            local_user_id=identity.mapped_user_id,
            event=UserLifecycleEvent.ACCESS_REVOKED,
            status=SyncStatus.SYNCED,
        ))

        return {
            "event": "ACCESS_REVOKED",
            "external_id": external_id,
            "user_id": identity.mapped_user_id,
        }

    # ── Bulk Operations ──

    def provision_batch(self, identities: list[FederatedIdentity]) -> list[dict]:
        """Provision multiple federated identities."""
        return [self.provision(id) for id in identities]

    def sync_all(self, tenant_id: str) -> dict[str, Any]:
        """Synchronize all federated users for a tenant."""
        results = []
        for identity in self._federated_users.values():
            if identity.tenant_id == tenant_id:
                results.append(self.sync(identity.external_id))

        succeeded = sum(1 for r in results if "error" not in r)
        return {
            "tenant_id": tenant_id,
            "total": len(results),
            "succeeded": succeeded,
            "failed": len(results) - succeeded,
            "results": results,
        }

    # ── Status ──

    def get_federated_user(self, external_id: str) -> FederatedIdentity | None:
        return self._federated_users.get(external_id)

    def get_user_by_local_id(self, user_id: str) -> FederatedIdentity | None:
        for identity in self._federated_users.values():
            if identity.mapped_user_id == user_id:
                return identity
        return None

    def get_sync_log(self, tenant_id: str = "") -> list[dict]:
        records = self._sync_log
        if tenant_id:
            records = [r for r in records if r.tenant_id == tenant_id]
        return [r.to_dict() for r in records]

    # ── Internal ──

    def _sync_existing(self, identity: FederatedIdentity) -> dict[str, Any]:
        """Handle sync for an already-provisioned identity."""
        return self.sync(identity.external_id)

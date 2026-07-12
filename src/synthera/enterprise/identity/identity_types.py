"""Identity Types — federation protocols, IdP models, sync states, access governance.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


# ── Federation ──

class FederationProtocol(str, Enum):
    OIDC = "OIDC"
    SAML = "SAML"
    LDAP = "LDAP"
    CUSTOM = "CUSTOM"


class IdentityProviderStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    CONFIGURING = "CONFIGURING"
    ERROR = "ERROR"


@dataclass
class IdentityProviderConfig:
    provider_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    name: str = ""
    protocol: FederationProtocol = FederationProtocol.OIDC
    issuer_url: str = ""
    client_id: str = ""
    client_secret_hash: str = ""
    authorization_endpoint: str = ""
    token_endpoint: str = ""
    userinfo_endpoint: str = ""
    jwks_uri: str = ""
    scopes: list[str] = field(default_factory=lambda: ["openid", "profile", "email"])
    attribute_mappings: dict[str, str] = field(default_factory=dict)
    status: IdentityProviderStatus = IdentityProviderStatus.CONFIGURING
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = ""

    def to_dict(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "protocol": self.protocol.value,
            "issuer_url": self.issuer_url,
            "status": self.status.value,
            "created_at": self.created_at,
        }


# ── Federation User ──

@dataclass
class FederatedIdentity:
    """A user identity resolved from an external IdP."""
    identity_id: str = field(default_factory=lambda: str(uuid4()))
    provider_id: str = ""
    tenant_id: str = ""
    external_id: str = ""       # sub claim / NameID
    email: str = ""
    display_name: str = ""
    external_groups: list[str] = field(default_factory=list)
    external_roles: list[str] = field(default_factory=list)
    attributes: dict[str, str] = field(default_factory=dict)
    mapped_user_id: str = ""    # Local Synthera user ID after mapping
    last_synced_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "identity_id": self.identity_id,
            "provider_id": self.provider_id,
            "tenant_id": self.tenant_id,
            "external_id": self.external_id,
            "email": self.email,
            "display_name": self.display_name,
            "external_groups": self.external_groups,
            "mapped_user_id": self.mapped_user_id,
            "last_synced_at": self.last_synced_at,
        }


# ── Role Mapping ──

@dataclass
class RoleMappingRule:
    rule_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    provider_id: str = ""
    external_group: str = ""
    synthera_role: str = ""
    priority: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "tenant_id": self.tenant_id,
            "provider_id": self.provider_id,
            "external_group": self.external_group,
            "synthera_role": self.synthera_role,
            "priority": self.priority,
        }


# ── User Sync ──

class SyncStatus(str, Enum):
    PENDING = "PENDING"
    SYNCED = "SYNCED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    STALE = "STALE"


class UserLifecycleEvent(str, Enum):
    CREATED = "CREATED"
    UPDATED = "UPDATED"
    DEACTIVATED = "DEACTIVATED"
    REACTIVATED = "REACTIVATED"
    DEPROVISIONED = "DEPROVISIONED"
    ACCESS_REVOKED = "ACCESS_REVOKED"
    ROLE_CHANGED = "ROLE_CHANGED"


@dataclass
class SyncRecord:
    sync_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    provider_id: str = ""
    external_id: str = ""
    local_user_id: str = ""
    event: UserLifecycleEvent = UserLifecycleEvent.CREATED
    status: SyncStatus = SyncStatus.PENDING
    detail: dict = field(default_factory=dict)
    synced_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "sync_id": self.sync_id,
            "tenant_id": self.tenant_id,
            "provider_id": self.provider_id,
            "external_id": self.external_id,
            "local_user_id": self.local_user_id,
            "event": self.event.value,
            "status": self.status.value,
            "detail": self.detail,
            "synced_at": self.synced_at,
        }


# ── Access Governance ──

class AccessReviewStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    APPROVED = "APPROVED"
    REVOKED = "REVOKED"
    FLAGGED = "FLAGGED"


@dataclass
class AccessReview:
    review_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    target_user_id: str = ""
    target_email: str = ""
    reviewer: str = ""
    roles_reviewed: list[str] = field(default_factory=list)
    status: AccessReviewStatus = AccessReviewStatus.PENDING
    findings: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    performed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str = ""

    def to_dict(self) -> dict:
        return {
            "review_id": self.review_id,
            "tenant_id": self.tenant_id,
            "target_user_id": self.target_user_id,
            "target_email": self.target_email,
            "reviewer": self.reviewer,
            "roles_reviewed": self.roles_reviewed,
            "status": self.status.value,
            "findings": self.findings,
            "recommendations": self.recommendations,
            "performed_at": self.performed_at,
            "expires_at": self.expires_at,
        }


# ── Access Certification Report ──

@dataclass
class CertificationReport:
    report_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    total_users: int = 0
    active_users: int = 0
    inactive_users: int = 0
    users_with_elevated_access: int = 0
    pending_reviews: int = 0
    access_violations: int = 0
    certifications_due: int = 0
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "tenant_id": self.tenant_id,
            "total_users": self.total_users,
            "active_users": self.active_users,
            "inactive_users": self.inactive_users,
            "users_with_elevated_access": self.users_with_elevated_access,
            "pending_reviews": self.pending_reviews,
            "access_violations": self.access_violations,
            "certifications_due": self.certifications_due,
            "generated_at": self.generated_at,
        }

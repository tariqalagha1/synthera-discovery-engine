"""Synthera Enterprise Layer — VS-0008.

Multi-tenant SaaS infrastructure for pharmaceutical, biotech,
and academic discovery programs.

Modules:
- tenant: Tenant lifecycle management with strict isolation
- workspace: Tenant-scoped organizational workspaces
- rbac: Role-Based Access Control (8 standard roles)
- auth: Authentication, authorization, sessions, API keys
- apikey: API key lifecycle management
- metering: Usage metering and billing events
- secrets: Encrypted secrets vault
- organization: Organization profiles and compliance
- audit_controls: RBAC-enforced audit log access
"""
from synthera.enterprise.tenant import (
    TenantService, Tenant, TenantStatus, TenantTier,
    TenantIsolationError, TenantQuotaExceededError,
)
from synthera.enterprise.workspace import WorkspaceService, Workspace, WorkspaceStatus
from synthera.enterprise.rbac import (
    RBACEngine, RBACError, User, Role, Permission, ROLE_PERMISSIONS,
)
from synthera.enterprise.auth import (
    AuthenticationService, AuthorizationMiddleware,
    AuthenticationError, AuthorizationError,
    AuthSession, AuthMethod,
)
from synthera.enterprise.apikey import APIKeyService, APIKey, APIKeyError
from synthera.enterprise.metering import (
    UsageMeteringService, UsageRecord, BillingEvent,
    MeteringEvent, UsageQuotaExceededError,
)
from synthera.enterprise.secrets import SecretsVaultAdapter, EncryptedSecret, SecretsVaultError
from synthera.enterprise.organization import OrganizationService, OrganizationProfile
from synthera.enterprise.audit_controls import AuditAccessControls, AuditAccessEntry, AuditAccessError

__all__ = [
    "TenantService", "Tenant", "TenantStatus", "TenantTier",
    "TenantIsolationError", "TenantQuotaExceededError",
    "WorkspaceService", "Workspace", "WorkspaceStatus",
    "RBACEngine", "RBACError", "User", "Role", "Permission", "ROLE_PERMISSIONS",
    "AuthenticationService", "AuthorizationMiddleware",
    "AuthenticationError", "AuthorizationError",
    "AuthSession", "AuthMethod",
    "APIKeyService", "APIKey", "APIKeyError",
    "UsageMeteringService", "UsageRecord", "BillingEvent",
    "MeteringEvent", "UsageQuotaExceededError",
    "SecretsVaultAdapter", "EncryptedSecret", "SecretsVaultError",
    "OrganizationService", "OrganizationProfile",
    "AuditAccessControls", "AuditAccessEntry", "AuditAccessError",
]

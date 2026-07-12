"""Enterprise Identity — federation, SSO, role mapping, access governance.

Eliminates enterprise identity friction. Customers integrate their existing
IdP (Okta, Azure AD, Ping) and Synthera handles the rest.

Modules:
- identity_types: Federation protocols, IdP models, sync states
- identity_provider: OIDC/SAML abstraction, user resolution
- role_mapper: External group → Synthera role mapping
- provisioning_engine: User lifecycle provisioning/deprovisioning
- access_governance: Access reviews, certification, audit
- identity_service: Unified orchestrator
"""

from .identity_types import (
    FederationProtocol, IdentityProviderStatus, IdentityProviderConfig,
    FederatedIdentity, RoleMappingRule, SyncStatus, UserLifecycleEvent,
    SyncRecord, AccessReviewStatus, AccessReview, CertificationReport,
)
from .identity_provider import IdentityProvider, IdentityProviderRegistry
from .role_mapper import RoleMapper
from .provisioning_engine import ProvisioningEngine
from .access_governance import AccessGovernance
from .identity_service import IdentityService

__all__ = [
    "FederationProtocol", "IdentityProviderStatus", "IdentityProviderConfig",
    "FederatedIdentity", "RoleMappingRule", "SyncStatus", "UserLifecycleEvent",
    "SyncRecord", "AccessReviewStatus", "AccessReview", "CertificationReport",
    "IdentityProvider", "IdentityProviderRegistry",
    "RoleMapper", "ProvisioningEngine", "AccessGovernance",
    "IdentityService",
]

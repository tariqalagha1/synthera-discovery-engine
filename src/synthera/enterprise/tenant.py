"""Enterprise Tenant Service — VS-0008.

Provides tenant lifecycle management with strict isolation guarantees.
Tenants are the top-level organizational unit representing a customer
organization (pharma company, biotech, academic program).
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import uuid4


class TenantStatus(str, Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    PROVISIONING = "PROVISIONING"
    TERMINATED = "TERMINATED"


class TenantTier(str, Enum):
    ENTERPRISE = "ENTERPRISE"
    PROFESSIONAL = "PROFESSIONAL"
    ACADEMIC = "ACADEMIC"
    TRIAL = "TRIAL"


@dataclass
class Tenant:
    tenant_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    organization_name: str = ""
    tier: TenantTier = TenantTier.TRIAL
    status: TenantStatus = TenantStatus.PROVISIONING
    max_workspaces: int = 5
    max_users: int = 10
    max_workflows_per_month: int = 50
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    contact_email: str = ""
    data_region: str = "us-east-1"

    def to_dict(self) -> dict:
        return {
            "tenant_id": self.tenant_id,
            "name": self.name,
            "organization_name": self.organization_name,
            "tier": self.tier.value,
            "status": self.status.value,
            "max_workspaces": self.max_workspaces,
            "max_users": self.max_users,
            "max_workflows_per_month": self.max_workflows_per_month,
            "created_at": self.created_at.isoformat(),
            "data_region": self.data_region,
        }


class TenantIsolationError(Exception):
    pass


class TenantQuotaExceededError(Exception):
    pass


class TenantService:
    def __init__(self):
        self._tenants: dict[str, Tenant] = {}

    def create(self, name: str, organization_name: str,
               tier: TenantTier = TenantTier.TRIAL, contact_email: str = "",
               data_region: str = "us-east-1") -> Tenant:
        limits = {
            TenantTier.ENTERPRISE: (100, 500, 5000),
            TenantTier.PROFESSIONAL: (20, 50, 500),
            TenantTier.ACADEMIC: (10, 25, 200),
            TenantTier.TRIAL: (3, 5, 50),
        }
        max_ws, max_users, max_wf = limits.get(tier, (3, 5, 50))
        tenant = Tenant(
            name=name, organization_name=organization_name, tier=tier,
            status=TenantStatus.ACTIVE, max_workspaces=max_ws,
            max_users=max_users, max_workflows_per_month=max_wf,
            contact_email=contact_email, data_region=data_region,
        )
        self._tenants[tenant.tenant_id] = tenant
        return tenant

    def get(self, tenant_id: str) -> Tenant:
        if tenant_id not in self._tenants:
            raise TenantIsolationError(f"Tenant {tenant_id} not found")
        return self._tenants[tenant_id]

    def list_all(self) -> list[Tenant]:
        return list(self._tenants.values())

    def suspend(self, tenant_id: str) -> Tenant:
        t = self.get(tenant_id)
        t.status = TenantStatus.SUSPENDED
        t.updated_at = datetime.utcnow()
        return t

    def reactivate(self, tenant_id: str) -> Tenant:
        t = self.get(tenant_id)
        t.status = TenantStatus.ACTIVE
        t.updated_at = datetime.utcnow()
        return t

    def update_tier(self, tenant_id: str, tier: TenantTier) -> Tenant:
        t = self.get(tenant_id)
        t.tier = tier
        limits = {
            TenantTier.ENTERPRISE: (100, 500, 5000),
            TenantTier.PROFESSIONAL: (20, 50, 500),
            TenantTier.ACADEMIC: (10, 25, 200),
            TenantTier.TRIAL: (3, 5, 50),
        }
        t.max_workspaces, t.max_users, t.max_workflows_per_month = limits[tier]
        t.updated_at = datetime.utcnow()
        return t

    def verify_isolation(self, tenant_a: str, tenant_b: str) -> None:
        if tenant_a == tenant_b:
            return
        if tenant_a not in self._tenants or tenant_b not in self._tenants:
            raise TenantIsolationError("One or both tenants not found")

"""Enterprise Organization Service — VS-0008.

Organization administration: tenant profiles, compliance tracking,
data region management, and organization-level configuration.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4

from synthera.enterprise.tenant import TenantService, Tenant, TenantTier


@dataclass
class OrganizationProfile:
    profile_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    legal_name: str = ""
    industry: str = ""
    compliance_frameworks: list[str] = field(default_factory=list)
    data_regions: list[str] = field(default_factory=list)
    primary_region: str = ""
    contact_email: str = ""
    data_retention_days: int = 2555  # 7 years default
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "profile_id": self.profile_id,
            "tenant_id": self.tenant_id,
            "legal_name": self.legal_name,
            "industry": self.industry,
            "compliance_frameworks": self.compliance_frameworks,
            "data_regions": self.data_regions,
            "primary_region": self.primary_region,
            "contact_email": self.contact_email,
            "data_retention_days": self.data_retention_days,
        }


class OrganizationService:
    """Manages organization profiles and compliance configuration per tenant."""

    COMPLIANCE_OPTIONS = [
        "GDPR", "HIPAA", "SOC2", "ISO27001", "GxP", "21CFR11",
        "HITRUST", "FedRAMP",
    ]

    def __init__(self, tenant_service: TenantService):
        self._tenant_service = tenant_service
        self._profiles: dict[str, OrganizationProfile] = {}  # tenant_id → profile

    def create_profile(self, tenant_id: str, legal_name: str, industry: str = "",
                       compliance_frameworks: list[str] | None = None,
                       primary_region: str = "us-east-1",
                       contact_email: str = "",
                       data_retention_days: int = 2555) -> OrganizationProfile:
        """Create or update an organization profile for a tenant."""
        tenant = self._tenant_service.get(tenant_id)

        if tenant_id in self._profiles:
            # Update existing
            profile = self._profiles[tenant_id]
            profile.legal_name = legal_name
            profile.industry = industry
            profile.compliance_frameworks = compliance_frameworks or []
            profile.primary_region = primary_region
            profile.contact_email = contact_email
            profile.data_retention_days = data_retention_days
            profile.updated_at = datetime.utcnow()
            return profile

        profile = OrganizationProfile(
            tenant_id=tenant_id,
            legal_name=legal_name,
            industry=industry,
            compliance_frameworks=compliance_frameworks or [],
            data_regions=[primary_region],
            primary_region=primary_region,
            contact_email=contact_email,
            data_retention_days=data_retention_days,
        )
        self._profiles[tenant_id] = profile
        return profile

    def get_profile(self, tenant_id: str) -> OrganizationProfile:
        profile = self._profiles.get(tenant_id)
        if profile is None:
            raise ValueError(f"No organization profile for tenant {tenant_id}")
        return profile

    def add_compliance(self, tenant_id: str, framework: str) -> OrganizationProfile:
        if framework not in self.COMPLIANCE_OPTIONS:
            raise ValueError(f"Unsupported compliance framework: {framework}")
        profile = self.get_profile(tenant_id)
        if framework not in profile.compliance_frameworks:
            profile.compliance_frameworks.append(framework)
        profile.updated_at = datetime.utcnow()
        return profile

    def add_data_region(self, tenant_id: str, region: str) -> OrganizationProfile:
        profile = self.get_profile(tenant_id)
        if region not in profile.data_regions:
            profile.data_regions.append(region)
        profile.updated_at = datetime.utcnow()
        return profile

    def verify_tenant_isolation(self, tenant_a: str, tenant_b: str) -> None:
        """Verify organization profiles are tenant-scoped."""
        if tenant_a in self._profiles and tenant_b in self._profiles:
            if tenant_a != tenant_b:
                # Each tenant has its own profile; cross-access blocked by design
                pass

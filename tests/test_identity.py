"""Tests for Enterprise Identity and Access Management."""

import json
import pytest
from datetime import datetime, timezone

from src.synthera.enterprise.tenant import TenantService, TenantTier
from src.synthera.enterprise.rbac import RBACEngine, Role, User

from src.synthera.enterprise.identity.identity_types import (
    FederationProtocol, IdentityProviderStatus, IdentityProviderConfig,
    FederatedIdentity, RoleMappingRule, SyncStatus, UserLifecycleEvent,
    SyncRecord, AccessReviewStatus, AccessReview, CertificationReport,
)
from src.synthera.enterprise.identity.identity_provider import (
    IdentityProvider, IdentityProviderRegistry,
)
from src.synthera.enterprise.identity.role_mapper import RoleMapper
from src.synthera.enterprise.identity.provisioning_engine import ProvisioningEngine
from src.synthera.enterprise.identity.access_governance import AccessGovernance
from src.synthera.enterprise.identity.identity_service import IdentityService


# ── Fixtures ───────────────────────────────────────────────────

@pytest.fixture
def rbac():
    return RBACEngine()

@pytest.fixture
def tenant_svc():
    ts = TenantService()
    ts.create("PharmaCorp", "PharmaCorp Inc", tier=TenantTier.ENTERPRISE)
    return ts

@pytest.fixture
def tenant_id(tenant_svc):
    return tenant_svc.list_all()[0].tenant_id

@pytest.fixture
def mapper(rbac):
    return RoleMapper(rbac)

@pytest.fixture
def provisioning(rbac, mapper):
    return ProvisioningEngine(rbac, mapper)

@pytest.fixture
def governance(rbac):
    return AccessGovernance(rbac)

@pytest.fixture
def identity_svc(rbac, tenant_svc):
    return IdentityService(rbac, tenant_svc)

@pytest.fixture
def oidc_claims():
    return {
        "sub": "user-abc-123",
        "email": "dr.smith@pharmacorp.com",
        "name": "Dr. Alice Smith",
        "groups": ["scientist", "oncology_team"],
        "roles": [],
    }

@pytest.fixture
def admin_claims():
    return {
        "sub": "admin-xyz-456",
        "email": "admin@pharmacorp.com",
        "name": "Admin User",
        "groups": ["admin", "it_team"],
    }


# ── Types Tests ─────────────────────────────────────────────────

class TestIdentityTypes:

    def test_federation_protocols(self):
        assert FederationProtocol.OIDC.value == "OIDC"
        assert FederationProtocol.SAML.value == "SAML"

    def test_provider_config(self, tenant_id):
        config = IdentityProviderConfig(
            tenant_id=tenant_id, name="Okta",
            protocol=FederationProtocol.OIDC,
            issuer_url="https://okta.example.com",
            client_id="client-123",
        )
        d = config.to_dict()
        assert d["tenant_id"] == tenant_id
        assert d["protocol"] == "OIDC"

    def test_federated_identity(self):
        fi = FederatedIdentity(
            provider_id="p1", tenant_id="t1",
            external_id="sub-123", email="a@b.com",
            display_name="Alice",
        )
        d = fi.to_dict()
        assert d["email"] == "a@b.com"

    def test_role_mapping_rule(self):
        rule = RoleMappingRule(
            tenant_id="t1", external_group="scientists",
            synthera_role="SCIENTIST", priority=5,
        )
        d = rule.to_dict()
        assert d["synthera_role"] == "SCIENTIST"
        assert d["priority"] == 5

    def test_sync_record(self):
        sr = SyncRecord(
            tenant_id="t1", provider_id="p1",
            external_id="e1", local_user_id="u1",
            event=UserLifecycleEvent.CREATED,
            status=SyncStatus.SYNCED,
        )
        d = sr.to_dict()
        assert d["event"] == "CREATED"
        assert d["status"] == "SYNCED"

    def test_access_review(self):
        review = AccessReview(
            tenant_id="t1", target_user_id="u1",
            target_email="a@b.com", reviewer="admin",
            status=AccessReviewStatus.FLAGGED,
        )
        d = review.to_dict()
        assert d["status"] == "FLAGGED"

    def test_certification_report(self):
        report = CertificationReport(
            tenant_id="t1", total_users=50,
            active_users=45, access_violations=3,
        )
        d = report.to_dict()
        assert d["total_users"] == 50
        assert d["access_violations"] == 3


# ── Identity Provider Tests ────────────────────────────────────

class TestIdentityProvider:

    def test_resolve_user_from_claims(self, tenant_id):
        config = IdentityProviderConfig(
            tenant_id=tenant_id, name="AzureAD",
            protocol=FederationProtocol.OIDC,
        )
        provider = IdentityProvider(config)

        claims = {
            "sub": "user-123",
            "email": "dr.jones@pharma.com",
            "name": "Dr. Jones",
            "groups": ["scientists", "reviewers"],
        }
        identity = provider.resolve_user(claims)

        assert identity.external_id == "user-123"
        assert identity.email == "dr.jones@pharma.com"
        assert "scientists" in identity.external_groups

    def test_extract_groups_from_roles_claim(self, tenant_id):
        config = IdentityProviderConfig(tenant_id=tenant_id, name="Okta")
        provider = IdentityProvider(config)

        claims = {
            "sub": "user-456",
            "email": "a@b.com",
            "roles": ["admin", "viewer"],
        }
        identity = provider.resolve_user(claims)
        assert "admin" in identity.external_groups

    def test_validate_configuration(self, tenant_id):
        config = IdentityProviderConfig(
            tenant_id=tenant_id, name="BadConfig",
            protocol=FederationProtocol.OIDC,
        )
        provider = IdentityProvider(config)
        validation = provider.validate_configuration()
        assert not validation["valid"]  # Missing issuer, client_id, endpoints

    def test_health_check(self, tenant_id):
        config = IdentityProviderConfig(
            tenant_id=tenant_id, name="Okta",
            issuer_url="https://okta.com",
            client_id="c123",
            authorization_endpoint="https://okta.com/auth",
            token_endpoint="https://okta.com/token",
        )
        provider = IdentityProvider(config)
        health = provider.health_check()
        assert health["status"] == "CONFIGURING"

    def test_registry(self, tenant_id):
        reg = IdentityProviderRegistry()
        config = IdentityProviderConfig(
            tenant_id=tenant_id, name="Okta",
        )
        reg.register(config)
        reg.activate(config.provider_id)

        providers = reg.get_for_tenant(tenant_id)
        assert len(providers) == 1
        assert providers[0].config.status == IdentityProviderStatus.ACTIVE


# ── Role Mapper Tests ──────────────────────────────────────────

class TestRoleMapper:

    def test_default_mapping_scientist(self, mapper, tenant_id):
        identity = FederatedIdentity(
            tenant_id=tenant_id,
            external_id="e1", email="a@b.com",
            external_groups=["scientist"],
        )
        roles = mapper.map_roles(identity)
        assert Role.SCIENTIST in roles

    def test_default_mapping_admin(self, mapper, tenant_id):
        identity = FederatedIdentity(
            tenant_id=tenant_id,
            external_id="e1", email="admin@b.com",
            external_groups=["admin", "it_team"],
        )
        roles = mapper.map_roles(identity)
        assert Role.TENANT_ADMIN in roles

    def test_restricted_groups_get_viewer(self, mapper, tenant_id):
        identity = FederatedIdentity(
            tenant_id=tenant_id,
            external_id="e1", email="intern@b.com",
            external_groups=["intern"],
        )
        roles = mapper.map_roles(identity)
        assert Role.VIEWER in roles
        assert Role.TENANT_ADMIN not in roles

    def test_custom_rule_overrides_default(self, mapper, tenant_id):
        # Custom rule: "scientist" → REVIEWER
        mapper.add_rule(tenant_id, "scientist", "REVIEWER", priority=10)

        identity = FederatedIdentity(
            tenant_id=tenant_id,
            external_id="e1", email="a@b.com",
            external_groups=["scientist"],
        )
        roles = mapper.map_roles(identity)
        assert Role.REVIEWER in roles

    def test_fallback_to_viewer(self, mapper, tenant_id):
        identity = FederatedIdentity(
            tenant_id=tenant_id,
            external_id="e1", email="unknown@b.com",
            external_groups=["nonexistent_group"],
        )
        roles = mapper.map_roles(identity)
        assert Role.VIEWER in roles

    def test_multiple_roles_from_groups(self, mapper, tenant_id):
        identity = FederatedIdentity(
            tenant_id=tenant_id,
            external_id="e1", email="multi@b.com",
            external_groups=["admin", "scientist", "reviewer"],
        )
        roles = mapper.map_roles(identity)
        # Should get at least ADMIN since it's present
        assert Role.TENANT_ADMIN in roles

    def test_map_and_assign(self, mapper, rbac, tenant_id):
        user = rbac.create_user(tenant_id, "test@b.com", "Test", [])
        identity = FederatedIdentity(
            tenant_id=tenant_id,
            external_id="e1", email="test@b.com",
            external_groups=["scientist"],
        )
        roles = mapper.map_and_assign(identity, user.user_id)
        assert Role.SCIENTIST in roles
        assert Role.SCIENTIST in rbac._users[user.user_id].roles

    def test_effective_permissions(self, mapper, rbac, tenant_id):
        user = rbac.create_user(tenant_id, "admin@b.com", "Admin", [])
        identity = FederatedIdentity(
            tenant_id=tenant_id,
            external_id="e1", email="admin@b.com",
            external_groups=["admin"],
        )
        perms = mapper.get_effective_permissions(identity, user.user_id)
        assert len(perms["permissions"]) >= 10  # ADMIN has many permissions
        assert "TENANT_ADMIN" in perms["mapped_roles"]

    def test_detect_overprivileged(self, mapper, tenant_id):
        identity = FederatedIdentity(
            tenant_id=tenant_id,
            external_id="e1", email="admin@b.com",
            external_groups=["admin", "scientist"],
        )
        warnings = mapper.detect_overprivileged(identity)
        assert len(warnings) >= 1


# ── Provisioning Engine Tests ──────────────────────────────────

class TestProvisioningEngine:

    def test_provision_new_user(self, provisioning, rbac, tenant_id):
        identity = FederatedIdentity(
            provider_id="p1", tenant_id=tenant_id,
            external_id="ext-001", email="new@pharma.com",
            display_name="New User",
            external_groups=["scientist"],
        )
        result = provisioning.provision(identity)

        assert result["event"] == "CREATED"
        assert result["user"]["email"] == "new@pharma.com"
        assert "SCIENTIST" in result["roles"]

    def test_sync_updates_roles(self, provisioning, rbac, tenant_id):
        # Provision
        identity = FederatedIdentity(
            provider_id="p1", tenant_id=tenant_id,
            external_id="ext-002", email="sync@pharma.com",
            display_name="Sync User",
            external_groups=["scientist"],
        )
        provisioning.provision(identity)

        # Sync with updated groups
        result = provisioning.sync("ext-002", {
            "groups": ["admin", "reviewer"],
        })

        assert result["event"] == "ROLE_CHANGED"
        assert "TENANT_ADMIN" in result["roles_after"]

    def test_deactivate(self, provisioning, rbac, tenant_id):
        identity = FederatedIdentity(
            provider_id="p1", tenant_id=tenant_id,
            external_id="ext-003", email="deact@pharma.com",
            display_name="Deact User",
            external_groups=["scientist"],
        )
        provisioning.provision(identity)

        result = provisioning.deactivate("ext-003")
        assert result["event"] == "DEACTIVATED"

        user = rbac._users[identity.mapped_user_id]
        assert not user.is_active

    def test_reactivate(self, provisioning, rbac, tenant_id):
        identity = FederatedIdentity(
            provider_id="p1", tenant_id=tenant_id,
            external_id="ext-004", email="react@pharma.com",
            display_name="React User",
            external_groups=["scientist"],
        )
        provisioning.provision(identity)
        provisioning.deactivate("ext-004")

        result = provisioning.reactivate("ext-004")
        assert result["event"] == "REACTIVATED"

        user = rbac._users[identity.mapped_user_id]
        assert user.is_active

    def test_revoke_access(self, provisioning, rbac, tenant_id):
        identity = FederatedIdentity(
            provider_id="p1", tenant_id=tenant_id,
            external_id="ext-005", email="revoke@pharma.com",
            display_name="Revoke User",
            external_groups=["scientist"],
        )
        provisioning.provision(identity)

        result = provisioning.revoke_access("ext-005")
        assert result["event"] == "ACCESS_REVOKED"

        user = rbac._users[identity.mapped_user_id]
        assert not user.is_active
        assert len(user.roles) == 0

    def test_sync_log(self, provisioning, rbac, tenant_id):
        identity = FederatedIdentity(
            provider_id="p1", tenant_id=tenant_id,
            external_id="ext-006", email="log@pharma.com",
            display_name="Log User",
            external_groups=["scientist"],
        )
        provisioning.provision(identity)
        provisioning.deactivate("ext-006")

        log = provisioning.get_sync_log(tenant_id)
        assert len(log) >= 2

    def test_batch_provision(self, provisioning, tenant_id):
        identities = [
            FederatedIdentity(
                provider_id="p1", tenant_id=tenant_id,
                external_id=f"ext-batch-{i}", email=f"user{i}@pharma.com",
                display_name=f"User {i}",
                external_groups=["scientist"],
            )
            for i in range(3)
        ]
        results = provisioning.provision_batch(identities)
        assert len(results) == 3
        assert all(r["event"] == "CREATED" for r in results)

    def test_get_federated_user(self, provisioning, tenant_id):
        identity = FederatedIdentity(
            provider_id="p1", tenant_id=tenant_id,
            external_id="ext-007", email="lookup@pharma.com",
            display_name="Lookup",
            external_groups=["scientist"],
        )
        provisioning.provision(identity)

        found = provisioning.get_federated_user("ext-007")
        assert found is not None
        assert found.email == "lookup@pharma.com"


# ── Access Governance Tests ────────────────────────────────────

class TestAccessGovernance:

    def test_review_clean_user(self, governance, rbac, tenant_id):
        user = rbac.create_user(tenant_id, "clean@test.com", "Clean", [Role.SCIENTIST])
        review = governance.review_user_access(tenant_id, user.user_id, "admin")
        assert review.status == AccessReviewStatus.APPROVED

    def test_review_flags_sod_conflict(self, governance, rbac, tenant_id):
        user = rbac.create_user(tenant_id, "conflict@test.com", "Conflict",
                                [Role.TENANT_ADMIN, Role.AUDITOR])
        review = governance.review_user_access(tenant_id, user.user_id, "admin")
        assert review.status == AccessReviewStatus.FLAGGED
        assert any("Segregation" in f for f in review.findings)

    def test_review_flags_inactive_admin(self, governance, rbac, tenant_id):
        user = rbac.create_user(tenant_id, "inactive@test.com", "Inactive",
                                [Role.TENANT_ADMIN])
        user.is_active = False
        review = governance.review_user_access(tenant_id, user.user_id, "admin")
        assert review.status == AccessReviewStatus.FLAGGED
        assert any("Inactive" in f for f in review.findings)

    def test_certification_report(self, governance, rbac, tenant_id):
        rbac.create_user(tenant_id, "a@t.com", "A", [Role.TENANT_ADMIN])
        rbac.create_user(tenant_id, "b@t.com", "B", [Role.SCIENTIST])
        rbac.create_user(tenant_id, "c@t.com", "C", [Role.VIEWER])

        report = governance.generate_certification_report(tenant_id)
        assert report.total_users == 3
        assert report.users_with_elevated_access >= 1

    def test_access_audit(self, governance, rbac, tenant_id):
        rbac.create_user(tenant_id, "admin@t.com", "Admin",
                        [Role.TENANT_ADMIN, Role.AUDITOR])
        rbac.create_user(tenant_id, "sci@t.com", "Sci", [Role.SCIENTIST])

        audit = governance.get_access_audit(tenant_id)
        assert audit["tenant_id"] == tenant_id
        assert len(audit["user_access"]) == 2

    def test_review_all_tenant_users(self, governance, rbac, tenant_id):
        rbac.create_user(tenant_id, "u1@t.com", "U1", [Role.SCIENTIST])
        rbac.create_user(tenant_id, "u2@t.com", "U2", [Role.REVIEWER])

        reviews = governance.review_all_tenant_users(tenant_id, "admin")
        assert len(reviews) == 2

    def test_approve_review(self, governance, rbac, tenant_id):
        user = rbac.create_user(tenant_id, "approve@t.com", "Approve",
                                [Role.TENANT_ADMIN, Role.AUDITOR])
        review = governance.review_user_access(tenant_id, user.user_id, "admin")

        result = governance.approve_review(review.review_id, "admin")
        assert result["status"] == "APPROVED"

    def test_revoke_from_review(self, governance, rbac, tenant_id):
        user = rbac.create_user(tenant_id, "revoke@t.com", "Revoke",
                                [Role.TENANT_ADMIN, Role.AUDITOR])
        review = governance.review_user_access(tenant_id, user.user_id, "admin")

        result = governance.revoke_access_from_review(review.review_id)
        assert result["status"] == "REVOKED"
        assert result["user_deactivated"]


# ── Identity Service Integration Tests ─────────────────────────

class TestIdentityService:

    def test_full_federation_flow(self, identity_svc, tenant_id, oidc_claims):
        """End-to-end: register IdP → federated auth → user provisioned."""
        # Register IdP
        provider = identity_svc.register_provider(
            tenant_id, "AzureAD", "OIDC",
            issuer_url="https://login.microsoftonline.com/tenant",
            client_id="app-123",
            authorization_endpoint="https://login.microsoftonline.com/auth",
            token_endpoint="https://login.microsoftonline.com/token",
        )
        pid = provider["provider_id"]
        identity_svc.activate_provider(pid)

        # Federated authentication
        result = identity_svc.authenticate_federated_user(pid, oidc_claims)

        assert result["authenticated"]
        assert result["user"]["email"] == "dr.smith@pharmacorp.com"
        assert "SCIENTIST" in [r for r in result["roles"]]

    def test_admin_federation(self, identity_svc, tenant_id, admin_claims):
        """Federated admin user gets TENANT_ADMIN."""
        provider = identity_svc.register_provider(
            tenant_id, "Okta", "OIDC",
            issuer_url="https://okta.com",
            client_id="c1",
            authorization_endpoint="https://okta.com/auth",
            token_endpoint="https://okta.com/token",
        )
        pid = provider["provider_id"]
        identity_svc.activate_provider(pid)

        result = identity_svc.authenticate_federated_user(pid, admin_claims)
        assert "TENANT_ADMIN" in result["roles"]

    def test_custom_role_mapping(self, identity_svc, tenant_id):
        """Custom mapping: intern group → VIEWER."""
        identity_svc.add_role_mapping(tenant_id, "interns", "VIEWER")

        provider = identity_svc.register_provider(
            tenant_id, "PingID", "SAML",
            issuer_url="https://ping.com",
            client_id="p1",
        )
        pid = provider["provider_id"]
        identity_svc.activate_provider(pid)

        claims = {
            "sub": "intern-001", "email": "intern@pharma.com",
            "name": "Intern", "groups": ["interns"],
        }
        result = identity_svc.authenticate_federated_user(pid, claims)
        assert "VIEWER" in result["roles"]

    def test_user_lifecycle(self, identity_svc, tenant_id, oidc_claims):
        """Full lifecycle: provision → deactivate → reactivate → revoke."""
        provider = identity_svc.register_provider(
            tenant_id, "AzureAD", "OIDC",
            issuer_url="https://azure.com", client_id="c1",
            authorization_endpoint="https://azure.com/auth",
            token_endpoint="https://azure.com/token",
        )
        pid = provider["provider_id"]
        identity_svc.activate_provider(pid)

        result = identity_svc.authenticate_federated_user(pid, oidc_claims)
        external_id = result["identity"]["external_id"]

        # Deactivate
        identity_svc.deactivate_user(external_id)
        perms = identity_svc.get_effective_permissions(external_id)
        # User exists but inactive

        # Reactivate
        identity_svc.reactivate_user(external_id)

        # Revoke
        revoked = identity_svc.revoke_user_access(external_id)
        assert revoked["event"] == "ACCESS_REVOKED"

    def test_access_review_workflow(self, identity_svc, tenant_id, oidc_claims):
        """Access review identifies issues and can revoke."""
        provider = identity_svc.register_provider(
            tenant_id, "AzureAD", "OIDC",
            issuer_url="https://azure.com", client_id="c1",
            authorization_endpoint="https://azure.com/auth",
            token_endpoint="https://azure.com/token",
        )
        pid = provider["provider_id"]
        identity_svc.activate_provider(pid)

        result = identity_svc.authenticate_federated_user(pid, oidc_claims)
        user_id = result["user"]["user_id"]

        # Review access
        review = identity_svc.review_access(tenant_id, user_id, "compliance_officer")
        assert review["status"] in ("APPROVED", "FLAGGED")

    def test_certification_report(self, identity_svc, tenant_id, oidc_claims, admin_claims):
        """Generate certification report after provisioning users."""
        provider = identity_svc.register_provider(
            tenant_id, "AzureAD", "OIDC",
            issuer_url="https://azure.com", client_id="c1",
            authorization_endpoint="https://azure.com/auth",
            token_endpoint="https://azure.com/token",
        )
        pid = provider["provider_id"]
        identity_svc.activate_provider(pid)

        identity_svc.authenticate_federated_user(pid, oidc_claims)
        identity_svc.authenticate_federated_user(pid, admin_claims)

        report = identity_svc.generate_certification_report(tenant_id)
        assert report["total_users"] >= 2
        assert report["users_with_elevated_access"] >= 1

    def test_sync_user_roles(self, identity_svc, tenant_id, oidc_claims):
        """Role sync updates when external groups change."""
        provider = identity_svc.register_provider(
            tenant_id, "AzureAD", "OIDC",
            issuer_url="https://azure.com", client_id="c1",
            authorization_endpoint="https://azure.com/auth",
            token_endpoint="https://azure.com/token",
        )
        pid = provider["provider_id"]
        identity_svc.activate_provider(pid)

        result = identity_svc.authenticate_federated_user(pid, oidc_claims)
        external_id = result["identity"]["external_id"]

        # Sync with admin group
        synced = identity_svc.sync_user(external_id, {
            "groups": ["admin"],
            "email": "dr.smith@pharmacorp.com",
        })
        assert "TENANT_ADMIN" in synced["roles_after"]

    def test_provider_lifecycle(self, identity_svc, tenant_id):
        """Provider lifecycle: register → activate → deactivate."""
        p = identity_svc.register_provider(tenant_id, "Okta", "OIDC")
        pid = p["provider_id"]

        providers = identity_svc.get_providers(tenant_id)
        assert len(providers) == 1
        assert providers[0]["status"] == "CONFIGURING"

        identity_svc.activate_provider(pid)
        providers = identity_svc.get_providers(tenant_id)
        assert providers[0]["status"] == "ACTIVE"

        identity_svc.deactivate_provider(pid)
        providers = identity_svc.get_providers(tenant_id)
        assert providers[0]["status"] == "INACTIVE"

    def test_audit_trail(self, identity_svc, tenant_id, oidc_claims):
        """All operations produce audit events."""
        provider = identity_svc.register_provider(
            tenant_id, "AzureAD", "OIDC",
            issuer_url="https://azure.com", client_id="c1",
            authorization_endpoint="https://azure.com/auth",
            token_endpoint="https://azure.com/token",
        )
        pid = provider["provider_id"]
        identity_svc.activate_provider(pid)
        identity_svc.authenticate_federated_user(pid, oidc_claims)

        log = identity_svc.get_audit_log()
        assert len(log) >= 3  # register, activate, authenticate

    def test_deliverables(self, identity_svc, tenant_id):
        """Identity federation and access governance reports."""
        identity_svc.register_provider(
            tenant_id, "Okta", "OIDC",
            issuer_url="https://okta.com", client_id="c1",
        )

        fed_report = identity_svc.generate_identity_federation_report()
        assert fed_report["total_providers"] == 1
        assert "by_protocol" in fed_report

        gov_report = identity_svc.generate_access_governance_report()
        assert "total_reviews" in gov_report
        assert "sod_conflicts_checked" in gov_report

    # ── Governance Guarantees ──

    def test_tenant_isolation_preserved(self, identity_svc, tenant_svc, rbac):
        """Federation respects tenant boundaries."""
        t1 = tenant_svc.list_all()[0]
        t2 = tenant_svc.create("OtherCorp", "Other Inc", tier=TenantTier.TRIAL)

        # Register provider for t1
        identity_svc.register_provider(t1.tenant_id, "AzureAD", "OIDC",
                                       issuer_url="https://t1.com", client_id="c1")

        # t2 should NOT see t1's providers
        t1_providers = identity_svc.get_providers(t1.tenant_id)
        t2_providers = identity_svc.get_providers(t2.tenant_id)
        assert len(t1_providers) == 1
        assert len(t2_providers) == 0

    def test_rbac_guarantees_intact(self, identity_svc, rbac, tenant_id):
        """RBAC operations still work directly after federation setup."""
        # Direct RBAC still works
        user = rbac.create_user(tenant_id, "direct@test.com", "Direct",
                                [Role.SCIENTIST])
        assert rbac.check_permission(user.user_id, "CREATE_WORKFLOW")

        # Federated users also get proper RBAC
        provider = identity_svc.register_provider(
            tenant_id, "Okta", "OIDC",
            issuer_url="https://okta.com", client_id="c1",
            authorization_endpoint="https://okta.com/auth",
            token_endpoint="https://okta.com/token",
        )
        pid = provider["provider_id"]
        identity_svc.activate_provider(pid)

        result = identity_svc.authenticate_federated_user(pid, {
            "sub": "sci-001", "email": "sci@pharma.com",
            "name": "Scientist", "groups": ["scientist"],
        })
        uid = result["user"]["user_id"]
        assert rbac.check_permission(uid, "CREATE_WORKFLOW")

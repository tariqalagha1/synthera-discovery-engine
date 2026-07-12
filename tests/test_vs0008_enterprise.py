"""E2E test for VS-0008 — Enterprise SaaS Foundation.

Tests tenant isolation, workspace management, RBAC enforcement,
authentication, API key lifecycle, usage metering, secrets vault,
organization profiles, and audit access controls.
"""
import pytest
from datetime import datetime, timedelta

from synthera.enterprise import (
    TenantService, Tenant, TenantStatus, TenantTier,
    TenantIsolationError, TenantQuotaExceededError,
    WorkspaceService, Workspace, WorkspaceStatus,
    RBACEngine, RBACError, User, Role, Permission, ROLE_PERMISSIONS,
    AuthenticationService, AuthorizationMiddleware,
    AuthenticationError, AuthorizationError,
    APIKeyService, APIKeyError,
    UsageMeteringService, MeteringEvent, BillingEvent,
    SecretsVaultAdapter, SecretsVaultError,
    OrganizationService, OrganizationProfile,
    AuditAccessControls, AuditAccessError,
)


# ═══════════════════════════════════════════
# Tenant Service Tests
# ═══════════════════════════════════════════

class TestTenantService:
    def test_create_tenant(self):
        svc = TenantService()
        t = svc.create("PharmaCorp", "PharmaCorp Inc.", TenantTier.PROFESSIONAL,
                       contact_email="admin@pharmacorp.com")
        assert t.name == "PharmaCorp"
        assert t.tier == TenantTier.PROFESSIONAL
        assert t.status == TenantStatus.ACTIVE
        assert t.max_workspaces == 20
        assert t.max_users == 50

    def test_tenant_limits_by_tier(self):
        svc = TenantService()
        trial = svc.create("TrialOrg", "Trial", TenantTier.TRIAL)
        pro = svc.create("ProOrg", "Pro", TenantTier.PROFESSIONAL)
        ent = svc.create("EntOrg", "Enterprise", TenantTier.ENTERPRISE)
        assert trial.max_workflows_per_month == 50
        assert pro.max_workflows_per_month == 500
        assert ent.max_workflows_per_month == 5000

    def test_tenant_isolation(self):
        svc = TenantService()
        t1 = svc.create("A", "Org A")
        t2 = svc.create("B", "Org B")
        assert t1.tenant_id != t2.tenant_id
        svc.verify_isolation(t1.tenant_id, t2.tenant_id)  # should not raise

    def test_suspend_reactivate(self):
        svc = TenantService()
        t = svc.create("Test", "Test Org")
        svc.suspend(t.tenant_id)
        assert svc.get(t.tenant_id).status == TenantStatus.SUSPENDED
        svc.reactivate(t.tenant_id)
        assert svc.get(t.tenant_id).status == TenantStatus.ACTIVE

    def test_update_tier(self):
        svc = TenantService()
        t = svc.create("Test", "Test", TenantTier.TRIAL)
        svc.update_tier(t.tenant_id, TenantTier.ENTERPRISE)
        updated = svc.get(t.tenant_id)
        assert updated.tier == TenantTier.ENTERPRISE
        assert updated.max_workspaces == 100


# ═══════════════════════════════════════════
# Workspace Service Tests
# ═══════════════════════════════════════════

class TestWorkspaceService:
    @pytest.fixture
    def tenant_svc(self):
        return TenantService()

    @pytest.fixture
    def ws_svc(self, tenant_svc):
        return WorkspaceService(tenant_svc)

    def test_create_workspace(self, tenant_svc, ws_svc):
        t = tenant_svc.create("Pharma", "Pharma Inc.")
        ws = ws_svc.create(t.tenant_id, "Oncology Discovery", "Cancer repurposing")
        assert ws.name == "Oncology Discovery"
        assert ws.tenant_id == t.tenant_id
        assert ws.status == WorkspaceStatus.ACTIVE

    def test_workspace_quota(self, tenant_svc, ws_svc):
        t = tenant_svc.create("Trial", "Trial", TenantTier.TRIAL)  # max 3 workspaces
        for i in range(3):
            ws_svc.create(t.tenant_id, f"WS-{i}")
        with pytest.raises(TenantQuotaExceededError):
            ws_svc.create(t.tenant_id, "WS-OVERFLOW")

    def test_workspace_isolation(self, tenant_svc, ws_svc):
        t1 = tenant_svc.create("A", "Org A")
        t2 = tenant_svc.create("B", "Org B")
        ws = ws_svc.create(t1.tenant_id, "A-WS")
        # Cannot access workspace from wrong tenant
        with pytest.raises(Exception):
            ws_svc.get(ws.workspace_id, t2.tenant_id)

    def test_archive_lock_workspace(self, tenant_svc, ws_svc):
        t = tenant_svc.create("Test", "Test")
        ws = ws_svc.create(t.tenant_id, "WS")
        ws_svc.archive(ws.workspace_id, t.tenant_id)
        assert ws_svc.get(ws.workspace_id, t.tenant_id).status == WorkspaceStatus.ARCHIVED

    def test_tenant_isolation_verification(self, tenant_svc, ws_svc):
        t1 = tenant_svc.create("A", "Org A")
        t2 = tenant_svc.create("B", "Org B")
        ws_svc.create(t1.tenant_id, "A-WS")
        ws_svc.create(t2.tenant_id, "B-WS")
        ws_svc.verify_isolation(t1.tenant_id, t2.tenant_id)


# ═══════════════════════════════════════════
# RBAC Engine Tests
# ═══════════════════════════════════════════

class TestRBAC:
    @pytest.fixture
    def rbac(self):
        return RBACEngine()

    def test_create_user(self, rbac):
        user = rbac.create_user("t1", "scientist@org.com", "Dr. Smith")
        assert user.email == "scientist@org.com"
        assert user.tenant_id == "t1"

    def test_assign_tenant_role(self, rbac):
        user = rbac.create_user("t1", "admin@org.com", "Admin")
        rbac.assign_role(user.user_id, Role.TENANT_ADMIN)
        perms = rbac.get_permissions(user.user_id)
        assert Permission.CREATE_WORKSPACE in perms
        assert Permission.MANAGE_USERS in perms

    def test_assign_workspace_role(self, rbac):
        user = rbac.create_user("t1", "sci@org.com", "Scientist")
        rbac.assign_role(user.user_id, Role.SCIENTIST, workspace_id="ws-1")
        # Without workspace context, just tenant roles
        perms_no_ws = rbac.get_permissions(user.user_id)
        # With workspace context
        perms_ws = rbac.get_permissions(user.user_id, workspace_id="ws-1")
        assert Permission.CREATE_WORKFLOW in perms_ws

    def test_enforce_permission(self, rbac):
        user = rbac.create_user("t1", "viewer@org.com", "Viewer")
        rbac.assign_role(user.user_id, Role.VIEWER)
        assert rbac.check_permission(user.user_id, Permission.READ_ARTIFACTS)
        assert not rbac.check_permission(user.user_id, Permission.CREATE_WORKFLOW)

        with pytest.raises(RBACError):
            rbac.enforce(user.user_id, Permission.CREATE_WORKFLOW)

    def test_revoke_role(self, rbac):
        user = rbac.create_user("t1", "temp@org.com", "Temp")
        rbac.assign_role(user.user_id, Role.SCIENTIST)
        assert rbac.check_permission(user.user_id, Permission.CREATE_WORKFLOW)
        rbac.revoke_role(user.user_id, Role.SCIENTIST)
        # Now should not have SCIENTIST permissions
        perms = rbac.get_permissions(user.user_id)
        assert Permission.CREATE_WORKFLOW not in perms

    def test_role_permissions_completeness(self, rbac):
        """Verify all 8 roles have permissions defined."""
        for role in Role:
            assert role in ROLE_PERMISSIONS, f"Role {role} missing permissions"
            assert len(ROLE_PERMISSIONS[role]) > 0, f"Role {role} has no permissions"

    def test_cross_tenant_rbac_isolation(self, rbac):
        u1 = rbac.create_user("t1", "user1@a.com", "User1")
        u2 = rbac.create_user("t2", "user2@b.com", "User2")
        rbac.assign_role(u1.user_id, Role.TENANT_ADMIN)

        # Cross-tenant role assignment should fail
        with pytest.raises(RBACError):
            rbac.assign_role(u2.user_id, Role.SCIENTIST, caller_tenant_id="t1")

        rbac.verify_tenant_isolation("t1", "t2")


# ═══════════════════════════════════════════
# Authentication & Authorization Tests
# ═══════════════════════════════════════════

class TestAuth:
    @pytest.fixture
    def setup(self):
        rbac = RBACEngine()
        user = rbac.create_user("t1", "admin@pharma.com", "Admin")
        rbac.assign_role(user.user_id, Role.TENANT_ADMIN)
        auth = AuthenticationService(rbac)
        middleware = AuthorizationMiddleware(auth, rbac)
        return rbac, auth, middleware, user

    def test_create_api_key(self, setup):
        rbac, auth, middleware, user = setup
        result = auth.create_api_key(user.user_id, "t1", "dev-key")
        assert result["api_key"].startswith("synthera_")
        assert "key_hash" in result

    def test_authenticate_api_key(self, setup):
        rbac, auth, middleware, user = setup
        result = auth.create_api_key(user.user_id, "t1", "prod-key")
        session = auth.authenticate_api_key(result["api_key"])
        assert session.user_id == user.user_id
        assert session.tenant_id == "t1"
        assert session.is_active

    def test_revoke_api_key(self, setup):
        rbac, auth, middleware, user = setup
        result = auth.create_api_key(user.user_id, "t1", "temp-key")
        auth.revoke_api_key(result["api_key"])
        with pytest.raises(AuthenticationError):
            auth.authenticate_api_key(result["api_key"])

    def test_rotate_api_key(self, setup):
        rbac, auth, middleware, user = setup
        old = auth.create_api_key(user.user_id, "t1", "old-key")
        new = auth.rotate_api_key(old["api_key"], "new-key")
        assert new["api_key"] != old["api_key"]
        # Old key should be revoked
        with pytest.raises(AuthenticationError):
            auth.authenticate_api_key(old["api_key"])

    def test_session_expiry(self, setup):
        rbac, auth, middleware, user = setup
        result = auth.create_api_key(user.user_id, "t1")
        session = auth.authenticate_api_key(result["api_key"])
        # Force expiry
        session.expires_at = datetime.utcnow() - timedelta(hours=1)
        with pytest.raises(AuthenticationError):
            auth.get_session(session.session_id)

    def test_authorization_middleware(self, setup):
        rbac, auth, middleware, user = setup
        result = auth.create_api_key(user.user_id, "t1")
        session = auth.authenticate_api_key(result["api_key"])
        # Should succeed — TENANT_ADMIN has CREATE_WORKSPACE
        authed = middleware.authorize(session.session_id, Permission.CREATE_WORKSPACE)
        assert authed.user_id == user.user_id

    def test_unauthorized_action(self, setup):
        rbac, auth, middleware, user = setup
        viewer = rbac.create_user("t1", "viewer@pharma.com", "Viewer")
        rbac.assign_role(viewer.user_id, Role.VIEWER)
        result = auth.create_api_key(viewer.user_id, "t1")
        session = auth.authenticate_api_key(result["api_key"])
        with pytest.raises(RBACError):
            middleware.authorize(session.session_id, Permission.CREATE_WORKFLOW)

    def test_access_revocation(self, setup):
        rbac, auth, middleware, user = setup
        result = auth.create_api_key(user.user_id, "t1")
        session = auth.authenticate_api_key(result["api_key"])
        assert session.is_active
        auth.revoke_access(user.user_id)
        with pytest.raises(AuthenticationError):
            auth.authenticate_api_key(result["api_key"])


# ═══════════════════════════════════════════
# API Key Service Tests
# ═══════════════════════════════════════════

class TestAPIKeyService:
    @pytest.fixture
    def setup(self):
        rbac = RBACEngine()
        user = rbac.create_user("t1", "dev@org.com", "Dev")
        svc = APIKeyService(rbac)
        return rbac, svc, user

    def test_generate_and_validate(self, setup):
        rbac, svc, user = setup
        result = svc.generate(user.user_id, "t1", "my-key")
        api_key = svc.validate(result["api_key"])
        assert api_key.user_id == user.user_id
        assert api_key.request_count == 1

    def test_rotation(self, setup):
        rbac, svc, user = setup
        old = svc.generate(user.user_id, "t1", "v1")
        svc.validate(old["api_key"])  # use once
        new = svc.rotate(old["api_key"], "v2")
        # Old key invalid
        with pytest.raises(APIKeyError):
            svc.validate(old["api_key"])
        # New key valid
        api_key = svc.validate(new["api_key"])
        assert api_key.is_active

    def test_revoke_all_for_user(self, setup):
        rbac, svc, user = setup
        k1 = svc.generate(user.user_id, "t1", "k1")
        k2 = svc.generate(user.user_id, "t1", "k2")
        svc.revoke_all_for_user(user.user_id)
        with pytest.raises(APIKeyError):
            svc.validate(k1["api_key"])
        with pytest.raises(APIKeyError):
            svc.validate(k2["api_key"])

    def test_list_keys(self, setup):
        rbac, svc, user = setup
        svc.generate(user.user_id, "t1", "key-a")
        svc.generate(user.user_id, "t1", "key-b")
        keys = svc.list_for_tenant("t1")
        assert len(keys) == 2


# ═══════════════════════════════════════════
# Usage Metering Tests
# ═══════════════════════════════════════════

class TestUsageMetering:
    def test_record_and_get_usage(self):
        svc = UsageMeteringService()
        svc.record("t1", MeteringEvent.WORKFLOW_COMPLETED)
        svc.record("t1", MeteringEvent.WORKFLOW_COMPLETED)
        svc.record("t1", MeteringEvent.API_CALL)
        usage = svc.get_usage("t1")
        assert usage["total_events"] == 3
        assert usage["by_event"]["WORKFLOW_COMPLETED"] == 2

    def test_billing_event(self):
        svc = UsageMeteringService()
        svc.record("t1", MeteringEvent.WORKFLOW_COMPLETED)
        svc.record("t1", MeteringEvent.WORKFLOW_COMPLETED)
        svc.record("t1", MeteringEvent.ENGINE_EXECUTION)
        billing = svc.generate_billing_event("t1", "2026-07")
        assert billing.workflow_count == 2
        assert billing.engine_execution_count == 1
        assert billing.total_usage_units > 0

    def test_tenant_isolation(self):
        svc = UsageMeteringService()
        svc.record("t1", MeteringEvent.API_CALL)
        svc.record("t2", MeteringEvent.API_CALL)
        u1 = svc.get_usage("t1")
        u2 = svc.get_usage("t2")
        assert u1["total_events"] == 1
        assert u2["total_events"] == 1
        svc.verify_tenant_isolation("t1", "t2")


# ═══════════════════════════════════════════
# Secrets Vault Tests
# ═══════════════════════════════════════════

class TestSecretsVault:
    def test_store_and_retrieve(self):
        vault = SecretsVaultAdapter()
        secret = vault.store("t1", "DB_PASSWORD", "super-secret-123")
        value = vault.retrieve(secret.secret_id, "t1")
        assert value == "super-secret-123"

    def test_cross_tenant_isolation(self):
        vault = SecretsVaultAdapter()
        secret = vault.store("t1", "API_TOKEN", "t1-token")
        with pytest.raises(SecretsVaultError):
            vault.retrieve(secret.secret_id, "t2")

    def test_rotation(self):
        vault = SecretsVaultAdapter()
        secret = vault.store("t1", "ROTATING_KEY", "old-value")
        vault.rotate(secret.secret_id, "t1", "new-value")
        value = vault.retrieve(secret.secret_id, "t1")
        assert value == "new-value"

    def test_delete(self):
        vault = SecretsVaultAdapter()
        secret = vault.store("t1", "TEMP_KEY", "temp")
        vault.delete(secret.secret_id, "t1")
        with pytest.raises(SecretsVaultError):
            vault.retrieve(secret.secret_id, "t1")

    def test_access_log(self):
        vault = SecretsVaultAdapter()
        secret = vault.store("t1", "KEY", "value")
        vault.retrieve(secret.secret_id, "t1")
        log = vault.get_access_log("t1")
        assert len(log) == 2  # STORE + RETRIEVE


# ═══════════════════════════════════════════
# Organization Service Tests
# ═══════════════════════════════════════════

class TestOrganization:
    def test_create_profile(self):
        ts = TenantService()
        t = ts.create("Pharma", "Pharma Inc.")
        svc = OrganizationService(ts)
        profile = svc.create_profile(t.tenant_id, "Pharma Inc.", "Pharmaceuticals",
                                     compliance_frameworks=["HIPAA", "GxP"],
                                     primary_region="us-east-1")
        assert profile.legal_name == "Pharma Inc."
        assert "HIPAA" in profile.compliance_frameworks

    def test_add_compliance(self):
        ts = TenantService()
        t = ts.create("Test", "Test")
        svc = OrganizationService(ts)
        svc.create_profile(t.tenant_id, "Test Inc.")
        svc.add_compliance(t.tenant_id, "SOC2")
        assert "SOC2" in svc.get_profile(t.tenant_id).compliance_frameworks

    def test_add_data_region(self):
        ts = TenantService()
        t = ts.create("Test", "Test")
        svc = OrganizationService(ts)
        svc.create_profile(t.tenant_id, "Test", primary_region="us-east-1")
        svc.add_data_region(t.tenant_id, "eu-west-1")
        assert "eu-west-1" in svc.get_profile(t.tenant_id).data_regions


# ═══════════════════════════════════════════
# Audit Access Controls Tests
# ═══════════════════════════════════════════

class TestAuditControls:
    @pytest.fixture
    def setup(self):
        rbac = RBACEngine()
        admin = rbac.create_user("t1", "admin@org.com", "Admin")
        rbac.assign_role(admin.user_id, Role.TENANT_ADMIN)
        auditor = rbac.create_user("t1", "auditor@org.com", "Auditor")
        rbac.assign_role(auditor.user_id, Role.AUDITOR)
        viewer = rbac.create_user("t1", "viewer@org.com", "Viewer")
        rbac.assign_role(viewer.user_id, Role.VIEWER)

        controls = AuditAccessControls(rbac)
        return rbac, controls, admin, auditor, viewer

    def test_record_and_query_as_admin(self, setup):
        rbac, controls, admin, auditor, viewer = setup
        controls.record("t1", admin.user_id, "WORKFLOW_STARTED", "wf-001")
        controls.record("t1", admin.user_id, "WORKFLOW_COMPLETED", "wf-001")
        entries = controls.query("t1", admin.user_id)
        assert len(entries) == 2

    def test_query_as_auditor(self, setup):
        rbac, controls, admin, auditor, viewer = setup
        controls.record("t1", admin.user_id, "ARTIFACT_CREATED", "art-001")
        entries = controls.query("t1", auditor.user_id)
        assert len(entries) == 1

    def test_viewer_cannot_read_audit(self, setup):
        rbac, controls, admin, auditor, viewer = setup
        controls.record("t1", admin.user_id, "ACTION", "target")
        with pytest.raises(AuditAccessError):
            controls.query("t1", viewer.user_id)

    def test_tamper_detection(self, setup):
        rbac, controls, admin, auditor, viewer = setup
        entry = controls.record("t1", admin.user_id, "CRITICAL", "sensitive-data")
        assert entry.verify()
        # Tamper with the entry
        entry.action = "MODIFIED"
        assert not entry.verify()

    def test_export_as_auditor(self, setup):
        rbac, controls, admin, auditor, viewer = setup
        controls.record("t1", admin.user_id, "EXPORT_TEST", "data")
        export = controls.export("t1", auditor.user_id)
        assert len(export) == 1
        assert export[0]["action"] == "EXPORT_TEST"

    def test_viewer_cannot_export(self, setup):
        rbac, controls, admin, auditor, viewer = setup
        controls.record("t1", admin.user_id, "DATA", "x")
        with pytest.raises(RBACError):
            controls.export("t1", viewer.user_id)

    def test_tenant_isolation(self, setup):
        rbac, controls, admin, auditor, viewer = setup
        controls.record("t1", admin.user_id, "T1-DATA", "x")
        controls.record("t2", admin.user_id, "T2-DATA", "y")  # shouldn't happen but test isolation
        controls.verify_tenant_isolation("t1", "t2")

    def test_chain_integrity(self, setup):
        rbac, controls, admin, auditor, viewer = setup
        for i in range(5):
            controls.record("t1", admin.user_id, f"EVENT-{i}", f"target-{i}")
        result = controls.verify_chain_integrity("t1")
        assert result["integrity_status"] == "PASS"
        assert result["total_entries"] == 5


# ═══════════════════════════════════════════
# Multi-Tenant End-to-End Tests
# ═══════════════════════════════════════════

class TestMultiTenantE2E:
    def test_two_tenants_complete_isolation(self):
        """Full lifecycle: two tenants, no cross-contamination."""
        # Setup
        ts = TenantService()
        rbac = RBACEngine()

        # Tenant A — PharmaCorp (Enterprise)
        ta = ts.create("PharmaCorp", "PharmaCorp Inc.", TenantTier.ENTERPRISE)
        wsa = WorkspaceService(ts)
        ws_a = wsa.create(ta.tenant_id, "Oncology Division")

        admin_a = rbac.create_user(ta.tenant_id, "admin@pharmacorp.com", "Admin A")
        rbac.assign_role(admin_a.user_id, Role.TENANT_ADMIN)
        scientist_a = rbac.create_user(ta.tenant_id, "scientist@pharmacorp.com", "Dr. A")
        rbac.assign_role(scientist_a.user_id, Role.SCIENTIST, workspace_id=ws_a.workspace_id)

        # Tenant B — BioTech Labs (Professional)
        tb = ts.create("BioTech Labs", "BioTech Labs LLC", TenantTier.PROFESSIONAL)
        wsb = WorkspaceService(ts)
        ws_b = wsb.create(tb.tenant_id, "Immunology Lab")

        admin_b = rbac.create_user(tb.tenant_id, "admin@biotech.com", "Admin B")
        rbac.assign_role(admin_b.user_id, Role.TENANT_ADMIN)

        # Auth services
        auth_a = AuthenticationService(rbac)
        auth_b = AuthenticationService(rbac)

        # API keys
        key_a = auth_a.create_api_key(scientist_a.user_id, ta.tenant_id)
        key_b = auth_b.create_api_key(admin_b.user_id, tb.tenant_id)

        # Secrets
        vault = SecretsVaultAdapter()
        secret_a = vault.store(ta.tenant_id, "DB_A", "pharma-secret")
        secret_b = vault.store(tb.tenant_id, "DB_B", "biotech-secret")

        # Usage metering
        metering = UsageMeteringService()
        metering.record(ta.tenant_id, MeteringEvent.WORKFLOW_COMPLETED)
        metering.record(ta.tenant_id, MeteringEvent.API_CALL)
        metering.record(tb.tenant_id, MeteringEvent.WORKFLOW_COMPLETED)

        # Audit
        audit = AuditAccessControls(rbac)
        audit.record(ta.tenant_id, admin_a.user_id, "TENANT_A_ACTION", "resource-a")
        audit.record(tb.tenant_id, admin_b.user_id, "TENANT_B_ACTION", "resource-b")

        # ── Isolation Assertions ──

        # 1. Tenant data isolated
        assert ta.tenant_id != tb.tenant_id
        ts.verify_isolation(ta.tenant_id, tb.tenant_id)

        # 2. Workspace cross-tenant access blocked
        with pytest.raises(Exception):
            wsa.get(ws_a.workspace_id, tb.tenant_id)

        # 3. Secrets cross-tenant blocked
        with pytest.raises(SecretsVaultError):
            vault.retrieve(secret_a.secret_id, tb.tenant_id)

        # 4. RBAC cross-tenant blocked
        with pytest.raises(RBACError):
            rbac.assign_role(admin_b.user_id, Role.SCIENTIST, caller_tenant_id=ta.tenant_id)

        # 5. Usage isolated
        ua = metering.get_usage(ta.tenant_id)
        ub = metering.get_usage(tb.tenant_id)
        assert ua["total_events"] == 2
        assert ub["total_events"] == 1

        # 6. Audit isolated
        audit.verify_tenant_isolation(ta.tenant_id, tb.tenant_id)

        # 7. No workspace overlap
        wsa.verify_isolation(ta.tenant_id, tb.tenant_id)

        # 8. RBAC tenant isolation
        rbac.verify_tenant_isolation(ta.tenant_id, tb.tenant_id)


def test_regression_existing_scientific_workflow_unchanged():
    """Ensure VS-0001 workflow still runs with enterprise layer loaded."""
    from synthera.workflow import build_workflow, create_checkpointer
    from synthera.state.schema import WorkflowState, LifecycleStage

    graph = build_workflow().compile(checkpointer=create_checkpointer())
    initial = WorkflowState()
    initial.scientific_state.input_context = {
        "drug_name": "metformin", "disease_name": "type 2 diabetes",
        "rationale": "Enterprise regression test",
        "source": "VS-0008-regression", "owner": "researcher",
    }
    config = {"configurable": {"thread_id": "vs-0008-regression-001"}}
    result = graph.invoke(initial, config)
    fs = WorkflowState(**result) if isinstance(result, dict) else result

    assert fs.control_state.stage == LifecycleStage.COMPLETE
    # All scientific domains still produce output
    assert len(fs.scientific_state.literature_evidence) == 8
    assert len(fs.scientific_state.serendipity_signals) == 7
    assert fs.portfolio_state.priority != ""

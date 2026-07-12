"""Tests for Self-Service Customer Activation — Onboarding."""

import json
import pytest
from datetime import datetime, timezone

from src.synthera.enterprise.tenant import TenantService, TenantTier, TenantStatus
from src.synthera.enterprise.workspace import WorkspaceService, WorkspaceStatus
from src.synthera.enterprise.rbac import RBACEngine, Role, User

from src.synthera.enterprise.onboarding.onboarding_types import (
    OnboardingStage, OnboardingRequest, OnboardingResult,
    ProvisioningStep, ProvisioningStepResult, StepStatus,
    VerificationCheck, ActivationReport, EnvironmentConfig,
    VALID_ONBOARDING_TRANSITIONS,
)
from src.synthera.enterprise.onboarding.provisioning_engine import (
    ProvisioningEngine, ProvisioningError,
)
from src.synthera.enterprise.onboarding.activation_verifier import ActivationVerifier
from src.synthera.enterprise.onboarding.onboarding_service import OnboardingService


# ── Fixtures ───────────────────────────────────────────────────

@pytest.fixture
def tenant_svc():
    return TenantService()

@pytest.fixture
def workspace_svc(tenant_svc):
    return WorkspaceService(tenant_svc)

@pytest.fixture
def rbac():
    return RBACEngine()

@pytest.fixture
def engine(tenant_svc, workspace_svc, rbac):
    return ProvisioningEngine(tenant_svc, workspace_svc, rbac)

@pytest.fixture
def verifier(tenant_svc, workspace_svc, rbac):
    return ActivationVerifier(tenant_svc, workspace_svc, rbac)

@pytest.fixture
def svc(tenant_svc, workspace_svc, rbac):
    return OnboardingService(tenant_svc, workspace_svc, rbac)

@pytest.fixture
def valid_request():
    return OnboardingRequest(
        organization_name="PharmaCorp International",
        organization_email="ops@pharmacorp.com",
        admin_name="Dr. Alice Chen",
        admin_email="alice@pharmacorp.com",
        tier="PROFESSIONAL",
        workspace_name="Drug Discovery",
    )


# ── Types Tests ─────────────────────────────────────────────────

class TestOnboardingTypes:

    def test_state_machine_transitions(self):
        assert OnboardingStage.PROVISIONING in VALID_ONBOARDING_TRANSITIONS[OnboardingStage.REGISTERED]
        assert OnboardingStage.INITIALIZED in VALID_ONBOARDING_TRANSITIONS[OnboardingStage.PROVISIONING]
        assert OnboardingStage.VERIFIED in VALID_ONBOARDING_TRANSITIONS[OnboardingStage.INITIALIZED]
        assert OnboardingStage.ACTIVE in VALID_ONBOARDING_TRANSITIONS[OnboardingStage.VERIFIED]
        assert OnboardingStage.FAILED in VALID_ONBOARDING_TRANSITIONS[OnboardingStage.ACTIVE]

    def test_failed_is_terminal(self):
        assert VALID_ONBOARDING_TRANSITIONS[OnboardingStage.FAILED] == set()

    def test_request_validation_passes(self, valid_request):
        errors = valid_request.validate()
        assert len(errors) == 0

    def test_request_validation_missing_fields(self):
        req = OnboardingRequest()
        errors = req.validate()
        assert len(errors) >= 4  # org_name, org_email, admin_name, admin_email

    def test_request_validation_invalid_email(self):
        req = OnboardingRequest(
            organization_name="Test", organization_email="not-an-email",
            admin_name="Admin", admin_email="also-not-email",
        )
        errors = req.validate()
        assert any("email" in e.lower() for e in errors)

    def test_request_validation_invalid_tier(self):
        req = OnboardingRequest(
            organization_name="Test", organization_email="a@b.com",
            admin_name="Admin", admin_email="c@d.com",
            tier="PLATINUM",
        )
        errors = req.validate()
        assert any("tier" in e.lower() for e in errors)

    def test_result_seal_and_hash(self, valid_request):
        result = OnboardingResult(request_id=valid_request.request_id, tenant_id="t1")
        result.seal()
        assert result.result_hash
        assert len(result.result_hash) == 16

    def test_result_all_steps_completed(self):
        result = OnboardingResult(request_id="r1", tenant_id="t1")
        result.steps = [
            ProvisioningStepResult(step=ProvisioningStep.TENANT_CREATION, status=StepStatus.COMPLETED),
            ProvisioningStepResult(step=ProvisioningStep.ADMIN_USER_CREATION, status=StepStatus.COMPLETED),
        ]
        assert result.all_steps_completed()

    def test_result_has_failures(self):
        result = OnboardingResult(request_id="r1", tenant_id="t1")
        result.steps = [
            ProvisioningStepResult(step=ProvisioningStep.TENANT_CREATION, status=StepStatus.COMPLETED),
            ProvisioningStepResult(step=ProvisioningStep.ADMIN_USER_CREATION, status=StepStatus.FAILED),
        ]
        assert result.has_failures()

    def test_environment_config(self):
        config = EnvironmentConfig(tenant_id="t1", default_workspace_id="w1")
        d = config.to_dict()
        assert d["tenant_id"] == "t1"
        assert d["feature_flags"]["graph_discovery"] is True

    def test_verification_check_to_dict(self):
        check = VerificationCheck(
            check_name="TEST_CHECK",
            status="PASS",
            detail="All good",
            evidence={"key": "value"},
        )
        d = check.to_dict()
        assert d["check_name"] == "TEST_CHECK"
        assert d["status"] == "PASS"

    def test_activation_report_all_pass(self):
        report = ActivationReport(tenant_id="t1", onboarding_request_id="r1")
        report.checks = [
            VerificationCheck(check_name="A", status="PASS", detail="ok"),
            VerificationCheck(check_name="B", status="PASS", detail="ok"),
        ]
        assert report.all_checks_pass()
        assert report.critical_issues() == 0

    def test_activation_report_has_failures(self):
        report = ActivationReport(tenant_id="t1", onboarding_request_id="r1")
        report.checks = [
            VerificationCheck(check_name="A", status="PASS", detail="ok"),
            VerificationCheck(check_name="B", status="FAIL", detail="broken"),
        ]
        assert not report.all_checks_pass()
        assert report.critical_issues() == 1


# ── Provisioning Engine Tests ──────────────────────────────────

class TestProvisioningEngine:

    def test_provision_full_flow(self, engine, valid_request):
        result = engine.provision(valid_request)
        assert result.stage == OnboardingStage.ACTIVE
        assert result.tenant_id
        assert len(result.steps) == 6
        assert result.all_steps_completed()
        assert not result.has_failures()
        assert result.credentials.get("admin_user_id")
        assert result.credentials.get("default_workspace_id")

    def test_provision_creates_tenant(self, engine, valid_request, tenant_svc):
        result = engine.provision(valid_request)
        tenant = tenant_svc.get(result.tenant_id)
        assert tenant is not None
        assert tenant.name == valid_request.organization_name
        assert tenant.tier == TenantTier.PROFESSIONAL

    def test_provision_creates_admin_user(self, engine, valid_request, rbac):
        result = engine.provision(valid_request)
        admin_id = result.credentials["admin_user_id"]
        user = rbac._users.get(admin_id)
        assert user is not None
        assert Role.TENANT_ADMIN in user.roles
        assert user.email == valid_request.admin_email

    def test_provision_creates_workspace(self, engine, valid_request, workspace_svc):
        result = engine.provision(valid_request)
        workspaces = workspace_svc.list_for_tenant(result.tenant_id)
        assert len(workspaces) == 1
        assert workspaces[0].name == valid_request.workspace_name

    def test_provision_invalid_request(self, engine):
        req = OnboardingRequest()  # Empty — invalid
        result = engine.provision(req)
        assert result.stage == OnboardingStage.FAILED
        assert result.has_failures()

    def test_provision_trial_tier(self, engine):
        req = OnboardingRequest(
            organization_name="TrialCo", organization_email="a@trial.com",
            admin_name="Admin", admin_email="admin@trial.com",
            tier="TRIAL",
        )
        result = engine.provision(req)
        assert result.stage == OnboardingStage.ACTIVE

    def test_provision_enterprise_tier(self, engine):
        req = OnboardingRequest(
            organization_name="EnterpriseCo", organization_email="a@ent.com",
            admin_name="Admin", admin_email="admin@ent.com",
            tier="ENTERPRISE",
        )
        result = engine.provision(req)
        assert result.stage == OnboardingStage.ACTIVE

    def test_result_retrieval(self, engine, valid_request):
        result = engine.provision(valid_request)
        retrieved = engine.get_result(result.request_id)
        assert retrieved.tenant_id == result.tenant_id
        assert retrieved.stage == OnboardingStage.ACTIVE

    def test_result_not_found(self, engine):
        with pytest.raises(ProvisioningError, match="not found"):
            engine.get_result("nonexistent")


# ── Activation Verifier Tests ──────────────────────────────────

class TestActivationVerifier:

    def test_verify_active_onboarding(self, verifier, engine, valid_request):
        result = engine.provision(valid_request)
        report = verifier.verify(result)
        assert report.overall_status in ("PASS", "PASS_WITH_WARNINGS")
        assert report.all_checks_pass() or report.critical_issues() == 0
        assert len(report.checks) == 8

    def test_verify_all_checks_named(self, verifier, engine, valid_request):
        result = engine.provision(valid_request)
        report = verifier.verify(result)
        check_names = {c.check_name for c in report.checks}
        expected = {
            "TENANT_EXISTS", "TENANT_ACTIVE", "WORKSPACE_CREATED",
            "ADMIN_USER_EXISTS", "ADMIN_HAS_TENANT_ADMIN_ROLE",
            "TENANT_ISOLATION_VERIFIED", "ALL_PROVISIONING_STEPS_COMPLETE",
            "ONBOARDING_STAGE_ACTIVE",
        }
        assert check_names == expected

    def test_verify_failed_onboarding(self, verifier):
        # Create a result that failed
        result = OnboardingResult(request_id="r1", tenant_id="nonexistent")
        result.stage = OnboardingStage.FAILED
        result.steps = [
            ProvisioningStepResult(step=ProvisioningStep.TENANT_CREATION, status=StepStatus.FAILED, error="Failed"),
        ]
        report = verifier.verify(result)
        assert report.overall_status == "FAIL"
        assert report.critical_issues() > 0

    def test_verify_batch(self, verifier, engine):
        req1 = OnboardingRequest(
            organization_name="A Corp", organization_email="a@a.com",
            admin_name="Admin A", admin_email="admin@a.com", tier="TRIAL",
        )
        req2 = OnboardingRequest(
            organization_name="B Corp", organization_email="b@b.com",
            admin_name="Admin B", admin_email="admin@b.com", tier="TRIAL",
        )
        r1 = engine.provision(req1)
        r2 = engine.provision(req2)

        reports = verifier.verify_batch([r1, r2])
        assert len(reports) == 2
        for report in reports:
            assert report.overall_status in ("PASS", "PASS_WITH_WARNINGS")

    def test_verify_and_export(self, verifier, engine, valid_request):
        result = engine.provision(valid_request)
        exported = verifier.verify_and_export(result)
        assert exported["tenant_id"] == result.tenant_id
        assert "checks" in exported
        assert "overall_status" in exported


# ── Onboarding Service Integration Tests ───────────────────────

class TestOnboardingService:

    @pytest.fixture
    def tenant_svc(self):
        return TenantService()

    @pytest.fixture
    def workspace_svc(self, tenant_svc):
        return WorkspaceService(tenant_svc)

    @pytest.fixture
    def rbac(self):
        return RBACEngine()

    @pytest.fixture
    def svc(self, tenant_svc, workspace_svc, rbac):
        return OnboardingService(tenant_svc, workspace_svc, rbac)

    # ── Self-Service Onboarding ──

    def test_full_onboarding(self, svc):
        result = svc.onboard(
            organization_name="PharmaCorp International",
            organization_email="ops@pharmacorp.com",
            admin_name="Dr. Alice Chen",
            admin_email="alice@pharmacorp.com",
            tier="PROFESSIONAL",
            workspace_name="Drug Discovery",
        )
        assert result["success"] is True
        assert result["stage"] == "ACTIVE"
        assert result["tenant_id"]
        assert result["organization_name"] == "PharmaCorp International"
        assert result["tier"] == "PROFESSIONAL"
        assert len(result["provisioning_steps"]) == 6
        assert result["verification"]["overall_status"] == "PASS"

    def test_onboarding_includes_credentials(self, svc):
        result = svc.onboard(
            organization_name="CredCo", organization_email="a@cred.com",
            admin_name="Admin", admin_email="admin@cred.com",
        )
        assert result["credentials"]["tenant_id"]
        assert result["credentials"]["admin_user_id"]
        assert result["credentials"]["default_workspace_id"]

    def test_onboarding_verification_full(self, svc):
        result = svc.onboard(
            organization_name="VerifyCo", organization_email="a@v.com",
            admin_name="Admin", admin_email="admin@v.com",
        )
        v = result["verification"]
        assert v["overall_status"] == "PASS"
        assert v["checks_passed"] == 8
        assert v["checks_total"] == 8
        assert len(v["issues"]) == 0

    def test_quick_onboard(self, svc):
        result = svc.quick_onboard("Lightning Pharma", "admin@lightning.com")
        assert result["success"] is True
        assert result["stage"] == "ACTIVE"
        assert result["tier"] == "TRIAL"

    # ── Validation ──

    def test_validation_rejects_empty(self, svc):
        result = svc.onboard(
            organization_name="", organization_email="",
            admin_name="", admin_email="",
        )
        assert result["success"] is False
        assert result["stage"] == "VALIDATION_FAILED"
        assert len(result["errors"]) >= 4

    def test_validation_rejects_invalid_email(self, svc):
        result = svc.onboard(
            organization_name="Test", organization_email="bad",
            admin_name="Admin", admin_email="also-bad",
        )
        assert result["success"] is False
        assert result["stage"] == "VALIDATION_FAILED"

    def test_validation_rejects_invalid_tier(self, svc):
        result = svc.onboard(
            organization_name="Test", organization_email="a@b.com",
            admin_name="Admin", admin_email="c@d.com",
            tier="GOLD",
        )
        assert result["success"] is False
        assert result["stage"] == "VALIDATION_FAILED"

    # ── Multiple Onboardings ──

    def test_multiple_onboardings_independent(self, svc):
        r1 = svc.onboard("Alpha Corp", "a@alpha.com", "A", "aa@alpha.com")
        r2 = svc.onboard("Beta Corp", "b@beta.com", "B", "bb@beta.com")

        assert r1["success"] and r2["success"]
        assert r1["tenant_id"] != r2["tenant_id"]
        assert r1["credentials"]["admin_user_id"] != r2["credentials"]["admin_user_id"]

    def test_different_tiers(self, svc):
        trial = svc.onboard("TrialCo", "a@t.com", "A", "a@t.com", tier="TRIAL")
        ent = svc.onboard("EntCo", "b@e.com", "B", "b@e.com", tier="ENTERPRISE")
        acad = svc.onboard("AcadCo", "c@a.com", "C", "c@a.com", tier="ACADEMIC")

        assert trial["success"]
        assert ent["success"]
        assert acad["success"]

    # ── Status & Retrieval ──

    def test_onboarding_status(self, svc):
        result = svc.onboard("StatusCo", "a@s.com", "Admin", "admin@s.com")
        rid = result["request_id"]

        status = svc.get_onboarding_status(rid)
        assert status["request_id"] == rid
        assert status["stage"] == "ACTIVE"
        assert status["steps_completed"] >= 5  # API_KEY may be SKIPPED without auth

    def test_activation_report_retrieval(self, svc):
        result = svc.onboard("ReportCo", "a@r.com", "Admin", "admin@r.com")
        rid = result["request_id"]

        report = svc.get_activation_report(rid)
        assert report["overall_status"] == "PASS"
        assert len(report["checks"]) == 8

    # ── Re-verification ──

    def test_reverify_onboarding(self, svc):
        result = svc.onboard("ReVerifyCo", "a@rv.com", "Admin", "admin@rv.com")
        rid = result["request_id"]

        re_report = svc.verify_onboarding(rid)
        assert re_report["overall_status"] == "PASS"

    # ── Summary ──

    def test_summary_after_multiple(self, svc):
        svc.onboard("A Corp", "a@a.com", "A", "a@a.com")
        svc.onboard("B Corp", "b@b.com", "B", "b@b.com")

        summary = svc.get_summary()
        assert summary["total_onboardings"] == 2
        assert summary["active"] == 2
        assert summary["failed"] == 0
        assert summary["audit_events"] >= 2

    # ── Audit ──

    def test_audit_log(self, svc):
        svc.onboard("AuditCo", "a@audit.com", "Admin", "admin@audit.com")
        log = svc.get_audit_log()
        assert len(log) >= 1
        assert log[0]["event_type"] == "ONBOARDING_COMPLETE"

    def test_audit_log_includes_validation_failures(self, svc):
        svc.onboard("", "", "", "")
        log = svc.get_audit_log()
        assert any(e["event_type"] == "ONBOARDING_VALIDATION_FAILED" for e in log)

    # ── Tenant Isolation ──

    def test_tenant_isolation(self, svc):
        svc.onboard("IsoA", "a@iso.com", "A", "a@iso.com")
        svc.onboard("IsoB", "b@iso.com", "B", "b@iso.com")

        iso = svc.verify_tenant_isolation()
        assert iso["isolation_status"] == "PASS"

    # ── Deliverables ──

    def test_activation_verification_report(self, svc):
        svc.onboard("AVR Co", "a@avr.com", "Admin", "admin@avr.com")
        report = svc.generate_activation_verification_report()
        assert report["total_verifications"] == 1
        assert "reports" in report

    def test_onboarding_audit(self, svc):
        svc.onboard("AuditCo2", "a@ac2.com", "Admin", "admin@ac2.com")
        audit = svc.generate_onboarding_audit()
        assert audit["total_audit_events"] >= 1
        assert "events" in audit
        assert "summary" in audit

    # ── Governance Guarantees ──

    def test_tenant_isolation_preserved(self, svc):
        """After 3 onboardings, all tenants are properly isolated."""
        svc.onboard("TenantA", "a@ta.com", "A", "a@ta.com")
        svc.onboard("TenantB", "b@tb.com", "B", "b@tb.com")
        svc.onboard("TenantC", "c@tc.com", "C", "c@tc.com")

        iso = svc.verify_tenant_isolation()
        assert iso["isolation_status"] == "PASS"

    def test_rbac_enforcement(self, svc, rbac):
        """Admin user must have TENANT_ADMIN role with full permissions."""
        result = svc.onboard("RBAC Co", "a@rbac.com", "Admin", "admin@rbac.com")
        admin_id = result["credentials"]["admin_user_id"]

        user = rbac._users[admin_id]
        assert Role.TENANT_ADMIN in user.roles
        assert user.is_active
        assert user.tenant_id == result["tenant_id"]

    def test_auditability_complete(self, svc):
        """Every successful onboarding produces an audit event."""
        svc.onboard("AuditTrail", "a@at.com", "Admin", "at@at.com")
        log = svc.get_audit_log()
        assert len(log) > 0
        # Last event should be ONBOARDING_COMPLETE
        assert log[-1]["event_type"] == "ONBOARDING_COMPLETE"
        assert log[-1]["tenant_id"]

    def test_no_architecture_changes(self, svc, tenant_svc, workspace_svc, rbac):
        """Verify underlying services remain intact and operational."""
        # Tenant service still works directly
        t = tenant_svc.create("DirectTenant", "Direct Org")
        assert t.tenant_id
        assert tenant_svc.get(t.tenant_id)

        # Workspace service still works directly
        ws = workspace_svc.create(t.tenant_id, "DirectWS")
        assert workspace_svc.get(ws.workspace_id, t.tenant_id)

        # RBAC still works directly
        u = rbac.create_user(t.tenant_id, "direct@test.com", "Direct User", [Role.SCIENTIST])
        assert rbac.check_permission(u.user_id, "CREATE_WORKFLOW")

    def test_full_customer_lifecycle_self_service(self, svc):
        """End-to-end: a customer activates without human intervention."""
        # Customer fills out onboarding form
        result = svc.onboard(
            organization_name="Innovative Biotech GmbH",
            organization_email="contact@innovativebio.com",
            admin_name="Dr. Maria Schmidt",
            admin_email="maria@innovativebio.com",
            tier="PROFESSIONAL",
            workspace_name="Oncology Research",
            data_region="eu-west-1",
        )

        # 1. Organization activated
        assert result["success"]
        assert result["tenant_id"]
        assert result["organization_name"] == "Innovative Biotech GmbH"

        # 2. Workspace created
        assert result["workspace_name"] == "Oncology Research"

        # 3. Admin user onboarded
        assert result["admin_email"] == "maria@innovativebio.com"
        assert result["credentials"]["admin_user_id"]

        # 4. Access provisioned (API key issued if auth available)
        assert "tenant_id" in result["credentials"]

        # 5. Environment initialized (steps include INITIAL_CONFIG)
        config_steps = [s for s in result["provisioning_steps"]
                       if s["step"] == "INITIAL_CONFIG"]
        assert len(config_steps) == 1
        assert config_steps[0]["status"] == "COMPLETED"

        # 6. Activation verified
        assert result["verification"]["overall_status"] == "PASS"
        assert result["verification"]["checks_passed"] == 8

        # Customer is ACTIVE — zero human engineering involvement
        assert result["stage"] == "ACTIVE"

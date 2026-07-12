"""Tests for Administrative Console and Tenant Operations — MISSION-P1-001."""

import json
import pytest
from datetime import datetime, timezone

from src.synthera.enterprise.tenant import TenantService, TenantTier, TenantStatus
from src.synthera.enterprise.workspace import WorkspaceService, WorkspaceStatus
from src.synthera.enterprise.rbac import RBACEngine, Role, Permission, User
from src.synthera.enterprise.metering import UsageMeteringService, MeteringEvent
from src.synthera.enterprise.audit_controls import AuditAccessControls

from src.synthera.enterprise.admin.types import (
    HealthGrade, RiskFlag, TenantOperation, SubscriptionTier,
    QuotaSnapshot, QuotaForecast, TenantHealthReport,
    SupportSnapshot, AdminAuditEvent,
)
from src.synthera.enterprise.admin.tenant_health_monitor import TenantHealthMonitor
from src.synthera.enterprise.admin.tenant_dashboard import TenantDashboard
from src.synthera.enterprise.admin.workspace_dashboard import WorkspaceDashboard
from src.synthera.enterprise.admin.usage_dashboard import UsageDashboard
from src.synthera.enterprise.admin.support_toolkit import SupportToolkit
from src.synthera.enterprise.admin.admin_console_service import AdminConsoleService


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
def metering():
    return UsageMeteringService()

@pytest.fixture
def admin(tenant_svc, workspace_svc, rbac, metering):
    return AdminConsoleService(tenant_svc, workspace_svc, rbac, metering)

@pytest.fixture
def seeded_admin(admin):
    """Admin with a pre-created tenant, workspace, and users."""
    t = admin.create_tenant("TestPharma", "Test Pharmaceuticals Inc",
                            tier="PROFESSIONAL", admin_user="admin_1")
    tid = t["tenant_id"]
    admin.invite_user(tid, "scientist@test.com", "Dr. Smith",
                     ["SCIENTIST"], "admin_1")
    admin.invite_user(tid, "reviewer@test.com", "Dr. Jones",
                     ["REVIEWER"], "admin_1")
    admin.create_workspace(tid, "Discovery", "Main workspace", "admin_1")
    return admin, tid


# ── Types Tests ─────────────────────────────────────────────────

class TestAdminTypes:

    def test_health_grade_values(self):
        assert HealthGrade.HEALTHY.value == "HEALTHY"
        assert HealthGrade.CRITICAL.value == "CRITICAL"
        assert len(HealthGrade) == 4

    def test_risk_flag_values(self):
        assert RiskFlag.QUOTA_EXCEEDED.value == "QUOTA_EXCEEDED"
        assert RiskFlag.SLA_BREACH.value == "SLA_BREACH"
        assert len(RiskFlag) >= 10

    def test_quota_snapshot_to_dict(self):
        snap = QuotaSnapshot(tenant_id="t1", storage_used_mb=200, storage_limit_mb=500,
                            api_calls_used=5000, api_calls_limit=10000)
        d = snap.to_dict()
        assert d["storage"]["usage_pct"] == 40.0
        assert d["api_calls"]["usage_pct"] == 50.0
        assert d["tenant_id"] == "t1"

    def test_quota_forecast_to_dict(self):
        f = QuotaForecast(tenant_id="t1", days_until_workflow_limit=14,
                         recommended_action="Upgrade soon")
        d = f.to_dict()
        assert d["days_until_workflow_limit"] == 14
        assert d["recommended_action"] == "Upgrade soon"

    def test_health_report_to_dict(self):
        r = TenantHealthReport(tenant_id="t1", health_grade=HealthGrade.HEALTHY,
                               health_score=95.0, risk_flags=[RiskFlag.QUOTA_APPROACHING],
                               recommendations=["Increase quota"])
        d = r.to_dict()
        assert d["health_grade"] == "HEALTHY"
        assert "QUOTA_APPROACHING" in d["risk_flags"]

    def test_support_snapshot_seal(self):
        snap = SupportSnapshot(tenant_id="t1", generated_by="admin",
                               issue_notes="Test investigation")
        snap.seal()
        assert snap.snapshot_hash
        assert len(snap.snapshot_hash) == 16

    def test_admin_audit_event(self):
        evt = AdminAuditEvent(tenant_id="t1", admin_user="admin",
                              operation="CREATE_TENANT", target="t1")
        d = evt.to_dict()
        assert d["operation"] == "CREATE_TENANT"
        assert d["admin_user"] == "admin"


# ── Tenant Health Monitor Tests ────────────────────────────────

class TestTenantHealthMonitor:

    @pytest.fixture
    def monitor(self):
        return TenantHealthMonitor()

    def test_healthy_tenant(self, monitor):
        monitor.register_tenant_data("t1", {
            "active_workflows": 5,
            "workflow_success_rate": 98.0,
            "queue_backlog": 2,
            "sla_compliance_pct": 99.0,
            "storage_growth_mb_per_day": 10.0,
            "source_health_ok": True,
            "open_support_incidents": 0,
        })
        report = monitor.assess_health("t1")
        assert report.health_grade == HealthGrade.HEALTHY
        assert report.health_score >= 85.0
        assert len(report.risk_flags) == 0

    def test_degraded_tenant_workflow_failures(self, monitor):
        monitor.register_tenant_data("t2", {
            "active_workflows": 20,
            "workflow_success_rate": 70.0,  # Below 85% threshold
            "queue_backlog": 15,             # Above 10 threshold
            "sla_compliance_pct": 90.0,      # Below 95% threshold
            "storage_growth_mb_per_day": 60.0,  # Above 50 threshold
            "source_health_ok": False,
            "open_support_incidents": 3,
        })
        report = monitor.assess_health("t2")
        assert report.health_grade in (HealthGrade.DEGRADED, HealthGrade.CRITICAL, HealthGrade.AT_RISK)
        assert len(report.risk_flags) >= 4  # At least 4 risk flags
        assert RiskFlag.WORKFLOW_FAILURE_RATE_HIGH in report.risk_flags
        assert RiskFlag.QUEUE_BACKLOG in report.risk_flags
        assert RiskFlag.SLA_BREACH in report.risk_flags
        assert RiskFlag.SOURCE_HEALTH_DEGRADED in report.risk_flags

    def test_quota_exceeded_flag(self, monitor):
        monitor.register_tenant_data("t3", {
            "active_workflows": 1,
            "workflow_success_rate": 100.0,
            "queue_backlog": 0,
            "sla_compliance_pct": 100.0,
            "storage_growth_mb_per_day": 0.0,
            "source_health_ok": True,
            "open_support_incidents": 0,
        })
        snapshot = {
            "storage": {"usage_pct": 97.0},  # Above CRITICAL threshold
            "api_calls": {"usage_pct": 30.0},
            "workflows": {"usage_pct": 50.0},
            "reports": {"usage_pct": 10.0},
            "users": {"usage_pct": 40.0},
            "upload": {"usage_pct": 20.0},
        }
        report = monitor.assess_health("t3", snapshot)
        assert RiskFlag.QUOTA_EXCEEDED in report.risk_flags

    def test_quota_approaching_flag(self, monitor):
        monitor.register_tenant_data("t4", {
            "active_workflows": 1, "workflow_success_rate": 100.0,
            "queue_backlog": 0, "sla_compliance_pct": 100.0,
            "storage_growth_mb_per_day": 0.0, "source_health_ok": True,
            "open_support_incidents": 0,
        })
        snapshot = {
            "storage": {"usage_pct": 85.0},  # Above WARNING threshold
            "api_calls": {"usage_pct": 30.0},
            "workflows": {"usage_pct": 50.0},
            "reports": {"usage_pct": 10.0},
            "users": {"usage_pct": 40.0},
            "upload": {"usage_pct": 20.0},
        }
        report = monitor.assess_health("t4", snapshot)
        assert RiskFlag.QUOTA_APPROACHING in report.risk_flags
        assert RiskFlag.QUOTA_EXCEEDED not in report.risk_flags

    def test_recommendations_generated_for_degraded(self, monitor):
        monitor.register_tenant_data("t5", {
            "active_workflows": 20,
            "workflow_success_rate": 60.0,
            "queue_backlog": 20,
            "sla_compliance_pct": 80.0,
            "storage_growth_mb_per_day": 100.0,
            "source_health_ok": False,
            "open_support_incidents": 5,
        })
        report = monitor.assess_health("t5")
        assert len(report.recommendations) >= 3
        assert any("workflow" in r.lower() or "failure" in r.lower() for r in report.recommendations)

    def test_health_score_range(self, monitor):
        """Health score must be between 0 and 100."""
        for i in range(5):
            monitor.register_tenant_data(f"ts{i}", {
                "active_workflows": i * 10,
                "workflow_success_rate": 50.0 + i * 10,
                "queue_backlog": i * 5,
                "sla_compliance_pct": 60.0 + i * 8,
                "storage_growth_mb_per_day": i * 20,
                "source_health_ok": i % 2 == 0,
                "open_support_incidents": i,
            })
            report = monitor.assess_health(f"ts{i}")
            assert 0.0 <= report.health_score <= 100.0

    def test_health_report_json(self, monitor):
        monitor.register_tenant_data("t1", {
            "active_workflows": 2, "workflow_success_rate": 95.0,
            "queue_backlog": 3, "sla_compliance_pct": 98.0,
            "storage_growth_mb_per_day": 5.0, "source_health_ok": True,
            "open_support_incidents": 0,
        })
        reports = monitor.assess_all_tenants()
        report_json = monitor.generate_health_report_json(reports)
        assert report_json["total_tenants"] == 1
        assert "tenants" in report_json
        assert "by_grade" in report_json


# ── Tenant Dashboard Tests ─────────────────────────────────────

class TestTenantDashboard:

    @pytest.fixture
    def dashboard(self, tenant_svc, rbac):
        return TenantDashboard(tenant_svc, rbac)

    def test_create_tenant(self, dashboard):
        t = dashboard.create_tenant("TestPharma", "Test Org", tier="ENTERPRISE",
                                   admin_user="admin_1")
        assert t["name"] == "TestPharma"
        assert t["tier"] == "ENTERPRISE"
        assert t["status"] == "ACTIVE"
        assert t["tenant_id"]

    def test_suspend_and_reactivate(self, dashboard):
        t = dashboard.create_tenant("PharmaCo", "PharmaCo Inc", admin_user="admin")
        tid = t["tenant_id"]

        suspended = dashboard.suspend_tenant(tid, "admin")
        assert suspended["status"] == "SUSPENDED"

        reactivated = dashboard.reactivate_tenant(tid, "admin")
        assert reactivated["status"] == "ACTIVE"

    def test_archive_tenant(self, dashboard):
        t = dashboard.create_tenant("OldCo", "Old Corp", admin_user="admin")
        tid = t["tenant_id"]

        archived = dashboard.archive_tenant(tid, "admin")
        assert archived["status"] == "SUSPENDED"  # Archive = suspend

    def test_update_quota(self, dashboard):
        t = dashboard.create_tenant("QuotaCo", "QuotaCo Inc", admin_user="admin")
        tid = t["tenant_id"]

        updated = dashboard.update_quota(tid, {
            "max_workspaces": 50,
            "max_users": 200,
        }, "admin")
        assert updated["max_workspaces"] == 50
        assert updated["max_users"] == 200

    def test_update_subscription(self, dashboard):
        t = dashboard.create_tenant("SubCo", "SubCo Inc", tier="TRIAL", admin_user="admin")
        tid = t["tenant_id"]

        updated = dashboard.update_subscription(tid, "ENTERPRISE", "admin")
        assert updated["tier"] == "ENTERPRISE"

    def test_list_all_tenants(self, dashboard):
        dashboard.create_tenant("A", "A Org", admin_user="admin")
        dashboard.create_tenant("B", "B Org", admin_user="admin")
        tenants = dashboard.list_all_tenants()
        assert len(tenants) == 2

    def test_audit_log(self, dashboard):
        dashboard.create_tenant("AuditCo", "Audit Org", admin_user="admin")
        log = dashboard.get_audit_log()
        assert len(log) == 1
        assert log[0]["operation"] == "CREATE"


# ── Workspace Dashboard Tests ──────────────────────────────────

class TestWorkspaceDashboard:

    @pytest.fixture
    def tenant_svc(self):
        return TenantService()

    @pytest.fixture
    def wspace_svc(self, tenant_svc):
        return WorkspaceService(tenant_svc)

    @pytest.fixture
    def dashboard(self, wspace_svc):
        return WorkspaceDashboard(wspace_svc)

    @pytest.fixture
    def tenant_id(self, tenant_svc):
        t = tenant_svc.create("TestPharma", "Test Inc", tier=TenantTier.ENTERPRISE)
        return t.tenant_id

    def test_create_workspace(self, dashboard, tenant_id):
        ws = dashboard.create_workspace(tenant_id, "Discovery", "Main lab", admin_user="admin")
        assert ws["name"] == "Discovery"
        assert ws["tenant_id"] == tenant_id
        assert ws["status"] == "ACTIVE"

    def test_archive_workspace(self, dashboard, tenant_id):
        ws = dashboard.create_workspace(tenant_id, "ArchiveMe", admin_user="admin")
        wid = ws["workspace_id"]

        archived = dashboard.archive_workspace(wid, tenant_id, "admin")
        assert archived["status"] == "ARCHIVED"

    def test_lock_workspace(self, dashboard, tenant_id):
        ws = dashboard.create_workspace(tenant_id, "LockMe", admin_user="admin")
        wid = ws["workspace_id"]

        locked = dashboard.lock_workspace(wid, tenant_id, "admin")
        assert locked["status"] == "LOCKED"

    def test_restore_workspace(self, dashboard, tenant_id):
        ws = dashboard.create_workspace(tenant_id, "RestoreMe", admin_user="admin")
        wid = ws["workspace_id"]

        dashboard.archive_workspace(wid, tenant_id, "admin")
        restored = dashboard.restore_workspace(wid, tenant_id, "admin")
        assert restored["status"] == "ACTIVE"

    def test_restore_already_active_fails(self, dashboard, tenant_id):
        ws = dashboard.create_workspace(tenant_id, "ActiveWS", admin_user="admin")
        wid = ws["workspace_id"]

        from src.synthera.enterprise.admin.workspace_dashboard import WorkspaceDashboardError
        with pytest.raises(WorkspaceDashboardError, match="not archived or locked"):
            dashboard.restore_workspace(wid, tenant_id, "admin")

    def test_transfer_ownership(self, dashboard, tenant_svc):
        t1 = tenant_svc.create("TenantA", "A Inc", tier=TenantTier.ENTERPRISE)
        t2 = tenant_svc.create("TenantB", "B Inc", tier=TenantTier.ENTERPRISE)

        ws = dashboard.create_workspace(t1.tenant_id, "TransferMe", admin_user="admin")
        wid = ws["workspace_id"]

        transferred = dashboard.transfer_ownership(wid, t1.tenant_id, t2.tenant_id, "admin")
        assert transferred["tenant_id"] == t2.tenant_id

    def test_usage_report(self, dashboard, tenant_id):
        dashboard.create_workspace(tenant_id, "WS1", admin_user="admin")
        dashboard.create_workspace(tenant_id, "WS2", admin_user="admin")

        report = dashboard.get_usage_report(tenant_id)
        assert report["total_workspaces"] == 2
        assert report["active_workspaces"] == 2


# ── Usage Dashboard Tests ──────────────────────────────────────

class TestUsageDashboard:

    @pytest.fixture
    def tenant_svc(self):
        svc = TenantService()
        svc.create("TestPharma", "Test Inc", tier=TenantTier.PROFESSIONAL)
        return svc

    @pytest.fixture
    def metering_svc(self):
        return UsageMeteringService()

    @pytest.fixture
    def dashboard(self, metering_svc, tenant_svc):
        return UsageDashboard(metering_svc, tenant_svc)

    def test_quota_snapshot(self, dashboard, tenant_svc, metering_svc):
        tenant = tenant_svc.list_all()[0]
        # Record some usage
        for _ in range(5):
            metering_svc.record(tenant.tenant_id, MeteringEvent.WORKFLOW_COMPLETED)
        for _ in range(100):
            metering_svc.record(tenant.tenant_id, MeteringEvent.API_CALL)

        snap = dashboard.get_quota_snapshot(tenant.tenant_id)
        assert snap.tenant_id == tenant.tenant_id
        assert snap.workflows_used >= 5
        assert snap.api_calls_used >= 100

        d = snap.to_dict()
        assert "storage" in d
        assert "workflows" in d
        assert "api_calls" in d

    def test_quota_warnings(self, dashboard, tenant_svc, metering_svc):
        tenant = tenant_svc.list_all()[0]
        # Heavy API usage to trigger warning
        for _ in range(9000):
            metering_svc.record(tenant.tenant_id, MeteringEvent.API_CALL)

        warnings = dashboard.get_quota_warnings(tenant.tenant_id)
        assert "snapshot" in warnings
        assert "warnings" in warnings or "critical" in warnings

    def test_usage_dashboard(self, dashboard, tenant_svc):
        tenant = tenant_svc.list_all()[0]
        db = dashboard.get_usage_dashboard(tenant.tenant_id)
        assert db["tenant_id"] == tenant.tenant_id
        assert "snapshot" in db
        assert "forecast" in db
        assert "warnings" in db

    def test_global_usage_dashboard(self, dashboard, tenant_svc):
        db = dashboard.get_global_usage_dashboard()
        assert db["total_tenants"] == 1
        assert "by_tenant" in db
        assert "by_tier" in db

    def test_forecast_quota(self, dashboard, tenant_svc, metering_svc):
        tenant = tenant_svc.list_all()[0]
        forecast = dashboard.forecast_quota(tenant.tenant_id)
        f = forecast.to_dict()
        assert f["tenant_id"] == tenant.tenant_id
        assert "recommended_action" in f

    def test_all_quota_snapshots(self, dashboard, tenant_svc):
        snapshots = dashboard.get_all_quota_snapshots()
        assert len(snapshots) == 1

    def test_all_quota_warnings(self, dashboard, tenant_svc):
        warnings = dashboard.get_all_quota_warnings()
        assert "total_tenants" in warnings


# ── Support Toolkit Tests ──────────────────────────────────────

class TestSupportToolkit:

    @pytest.fixture
    def toolkit(self):
        return SupportToolkit()

    def test_create_snapshot(self, toolkit):
        snap = toolkit.create_snapshot(
            tenant_id="t1",
            generated_by="admin",
            tenant_info={"name": "TestCo", "status": "ACTIVE"},
            workspace_info=[{"name": "WS1", "status": "ACTIVE"}],
            issue_notes="Investigation #123",
        )
        assert snap.snapshot_id
        assert snap.snapshot_hash
        assert snap.tenant_id == "t1"
        assert snap.issue_notes == "Investigation #123"

    def test_get_snapshot(self, toolkit):
        snap = toolkit.create_snapshot("t1", "admin", issue_notes="Test")
        retrieved = toolkit.get_snapshot(snap.snapshot_id)
        assert retrieved["snapshot_id"] == snap.snapshot_id
        assert retrieved["issue_notes"] == "Test"

    def test_list_snapshots(self, toolkit):
        toolkit.create_snapshot("t1", "admin", issue_notes="First")
        toolkit.create_snapshot("t1", "admin", issue_notes="Second")
        toolkit.create_snapshot("t2", "admin", issue_notes="Third")

        all_snaps = toolkit.list_snapshots()
        assert len(all_snaps) == 3

        t1_snaps = toolkit.list_snapshots("t1")
        assert len(t1_snaps) == 2

    def test_run_diagnostics_healthy(self, toolkit):
        diag = toolkit.run_diagnostics(
            "t1", "admin",
            tenant_info={"status": "ACTIVE"},
            workspace_info=[],
            usage_summary={"snapshot": {}},
            health_report={"health_grade": "HEALTHY"},
        )
        assert diag["total_issues"] == 0
        assert not diag["needs_attention"]

    def test_run_diagnostics_suspended_tenant(self, toolkit):
        diag = toolkit.run_diagnostics(
            "t1", "admin",
            tenant_info={"status": "SUSPENDED"},
            workspace_info=[
                {"status": "LOCKED"},
                {"status": "LOCKED"},
            ],
            usage_summary={"snapshot": {"storage": {"usage_pct": 97}}},
            health_report={"health_grade": "CRITICAL"},
        )
        assert diag["total_issues"] >= 3
        assert diag["needs_attention"]

    def test_search_audit(self, toolkit):
        events = [
            {"event_id": "1", "event_type": "WORKFLOW_START", "detail": "metformin"},
            {"event_id": "2", "event_type": "GATE_EVALUATION", "result": "PASS"},
            {"event_id": "3", "event_type": "WORKFLOW_COMPLETE", "detail": "metformin"},
        ]
        results = toolkit.search_audit("t1", "metformin", events)
        assert len(results) == 2

    def test_trace_workflow(self, toolkit):
        events = [
            {"detail": "WF-001 started"},
            {"detail": "WF-001 gate PASS"},
            {"detail": "WF-001 complete"},
            {"detail": "WF-002 started"},
        ]
        result = toolkit.trace_workflow("WF-001", events)
        assert result["event_count"] == 3

    def test_support_audit_json(self, toolkit):
        toolkit.create_snapshot("t1", "admin", issue_notes="Issue 1")
        toolkit.create_snapshot("t2", "admin", issue_notes="Issue 2")

        audit = toolkit.generate_support_audit()
        assert audit["total_snapshots"] == 2
        assert "investigations" in audit
        assert "by_tenant" in audit


# ── Admin Console Integration Tests ────────────────────────────

class TestAdminConsoleService:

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
    def metering(self):
        return UsageMeteringService()

    @pytest.fixture
    def admin(self, tenant_svc, workspace_svc, rbac, metering):
        return AdminConsoleService(tenant_svc, workspace_svc, rbac, metering)

    # ── Tenant Lifecycle ──

    def test_create_tenant(self, admin):
        t = admin.create_tenant("PharmaCo", "Pharma Inc", tier="ENTERPRISE", admin_user="admin_1")
        assert t["tier"] == "ENTERPRISE"
        assert t["name"] == "PharmaCo"
        assert t["tenant_id"]

    def test_suspend_reactivate(self, admin):
        t = admin.create_tenant("ActiveCo", "Active Inc", admin_user="admin")
        tid = t["tenant_id"]

        admin.suspend_tenant(tid, "admin")
        tenant = admin.tenant_dashboard.get_tenant(tid)
        assert tenant["status"] == "SUSPENDED"

        admin.reactivate_tenant(tid, "admin")
        tenant = admin.tenant_dashboard.get_tenant(tid)
        assert tenant["status"] == "ACTIVE"

    def test_archive_tenant(self, admin):
        t = admin.create_tenant("ArchiveCo", "Archive Inc", admin_user="admin")
        tid = t["tenant_id"]

        archived = admin.archive_tenant(tid, "admin")
        assert archived["status"] == "SUSPENDED"

    def test_update_quota(self, admin):
        t = admin.create_tenant("QuotaCo", "Quota Inc", admin_user="admin")
        tid = t["tenant_id"]

        updated = admin.update_tenant_quota(tid, {"max_users": 500, "max_workflows_per_month": 1000}, "admin")
        assert updated["max_users"] == 500
        assert updated["max_workflows_per_month"] == 1000

    def test_update_subscription(self, admin):
        t = admin.create_tenant("SubCo", "Sub Inc", tier="TRIAL", admin_user="admin")
        tid = t["tenant_id"]

        updated = admin.update_subscription(tid, "PROFESSIONAL", "admin")
        assert updated["tier"] == "PROFESSIONAL"

    # ── Workspace Operations ──

    def test_create_workspace(self, admin):
        t = admin.create_tenant("WSCo", "WS Inc", admin_user="admin")
        tid = t["tenant_id"]

        ws = admin.create_workspace(tid, "Lab", "Main lab", "admin")
        assert ws["name"] == "Lab"
        assert ws["tenant_id"] == tid

    def test_archive_workspace(self, admin):
        t = admin.create_tenant("AWSCo", "AWS Inc", admin_user="admin")
        tid = t["tenant_id"]
        ws = admin.create_workspace(tid, "OldLab", "Old", "admin")
        wid = ws["workspace_id"]

        archived = admin.archive_workspace(wid, tid, "admin")
        assert archived["status"] == "ARCHIVED"

    def test_lock_workspace(self, admin):
        t = admin.create_tenant("LWSCo", "LWS Inc", admin_user="admin")
        tid = t["tenant_id"]
        ws = admin.create_workspace(tid, "SecureLab", "Secure", "admin")
        wid = ws["workspace_id"]

        locked = admin.lock_workspace(wid, tid, "admin")
        assert locked["status"] == "LOCKED"

    def test_restore_workspace(self, admin):
        t = admin.create_tenant("RWSCo", "RWS Inc", admin_user="admin")
        tid = t["tenant_id"]
        ws = admin.create_workspace(tid, "RestoreLab", "Restore", "admin")
        wid = ws["workspace_id"]

        admin.archive_workspace(wid, tid, "admin")
        restored = admin.restore_workspace(wid, tid, "admin")
        assert restored["status"] == "ACTIVE"

    # ── User Operations ──

    def test_invite_user(self, admin):
        t = admin.create_tenant("UserCo", "User Inc", admin_user="admin")
        tid = t["tenant_id"]

        u = admin.invite_user(tid, "dr@test.com", "Dr. Smith", ["SCIENTIST"], "admin")
        assert u["email"] == "dr@test.com"
        assert "SCIENTIST" in u["roles"]

    def test_deactivate_user(self, admin):
        t = admin.create_tenant("DeactCo", "Deact Inc", admin_user="admin")
        tid = t["tenant_id"]

        u = admin.invite_user(tid, "temp@test.com", "Temp User", ["VIEWER"], "admin")
        admin.deactivate_user(u["user_id"], "admin")

        deactivated = admin.list_users(tid)[0]
        assert deactivated["is_active"] is False

    def test_assign_role(self, admin):
        t = admin.create_tenant("RoleCo", "Role Inc", admin_user="admin")
        tid = t["tenant_id"]

        u = admin.invite_user(tid, "sci@test.com", "Scientist", ["VIEWER"], "admin")
        admin.assign_role(u["user_id"], "REVIEWER", "admin")

        perms = admin.get_user_permissions(u["user_id"])
        assert "REVIEWER" in perms["roles"] or "REVIEW_HYPOTHESIS" in perms["permissions"]

    def test_get_user_permissions(self, admin):
        t = admin.create_tenant("PermCo", "Perm Inc", admin_user="admin")
        tid = t["tenant_id"]

        u = admin.invite_user(tid, "admin_user@test.com", "Admin User",
                              ["TENANT_ADMIN"], "admin")
        perms = admin.get_user_permissions(u["user_id"])
        assert len(perms["permissions"]) >= 5  # TENANT_ADMIN has many permissions

    def test_list_users(self, admin):
        t = admin.create_tenant("ListCo", "List Inc", admin_user="admin")
        tid = t["tenant_id"]

        admin.invite_user(tid, "a@test.com", "A", ["SCIENTIST"], "admin")
        admin.invite_user(tid, "b@test.com", "B", ["REVIEWER"], "admin")

        users = admin.list_users(tid)
        assert len(users) == 2

    def test_access_audit(self, admin):
        t = admin.create_tenant("AuditCo", "Audit Inc", admin_user="admin")
        tid = t["tenant_id"]

        admin.invite_user(tid, "user@test.com", "User", ["SCIENTIST"], "admin")
        admin.invite_user(tid, "audit@test.com", "Auditor", ["AUDITOR"], "admin")

        audit = admin.get_access_audit(tid)
        assert audit["total_users"] == 2
        assert audit["active_users"] == 2

    # ── Quota & Usage ──

    def test_quota_snapshot(self, admin):
        t = admin.create_tenant("QSnapCo", "QSnap Inc", admin_user="admin")
        tid = t["tenant_id"]

        snap = admin.get_quota_snapshot(tid)
        assert snap["tenant_id"] == tid
        assert "storage" in snap

    def test_quota_warnings(self, admin):
        t = admin.create_tenant("QWarnCo", "QWarn Inc", admin_user="admin")
        tid = t["tenant_id"]

        warnings = admin.get_quota_warnings(tid)
        assert "any_critical" in warnings
        assert "any_warnings" in warnings

    def test_usage_dashboard(self, admin):
        t = admin.create_tenant("UDashCo", "UDash Inc", admin_user="admin")
        tid = t["tenant_id"]

        db = admin.get_usage_dashboard(tid)
        assert db["tenant_id"] == tid
        assert "snapshot" in db
        assert "forecast" in db

    def test_global_usage(self, admin):
        admin.create_tenant("Global1", "G1 Inc", tier="ENTERPRISE", admin_user="admin")
        admin.create_tenant("Global2", "G2 Inc", tier="TRIAL", admin_user="admin")

        db = admin.get_global_usage()
        assert db["total_tenants"] == 2

    def test_forecast_quota(self, admin):
        t = admin.create_tenant("ForecastCo", "Forecast Inc", admin_user="admin")
        tid = t["tenant_id"]

        forecast = admin.forecast_quota(tid)
        assert "recommended_action" in forecast

    # ── Health Monitoring ──

    def test_tenant_health(self, admin):
        t = admin.create_tenant("HealthCo", "Health Inc", admin_user="admin")
        tid = t["tenant_id"]

        health = admin.assess_tenant_health(tid)
        assert health["health_grade"] == "HEALTHY"
        assert health["health_score"] == 100.0

    def test_all_health_report(self, admin):
        admin.create_tenant("H1", "H1 Inc", admin_user="admin")
        admin.create_tenant("H2", "H2 Inc", admin_user="admin")

        report = admin.assess_all_health()
        assert report["total_tenants"] == 2

    # ── Support Tooling ──

    def test_support_snapshot(self, admin):
        t = admin.create_tenant("SnapCo", "Snap Inc", admin_user="admin")
        tid = t["tenant_id"]

        snap = admin.create_support_snapshot(tid, "admin_1", "Onboarding investigation")
        assert snap["tenant_id"] == tid
        assert snap["snapshot_hash"]
        assert snap["tenant_info"]
        assert snap["workspace_info"] is not None

    def test_diagnostics(self, admin):
        t = admin.create_tenant("DiagCo", "Diag Inc", admin_user="admin")
        tid = t["tenant_id"]

        diag = admin.run_diagnostics(tid, "admin_1")
        assert "total_issues" in diag
        assert "needs_attention" in diag

    def test_diagnostics_suspended_tenant(self, admin):
        t = admin.create_tenant("DiagSus", "DiagSus Inc", admin_user="admin")
        tid = t["tenant_id"]

        admin.suspend_tenant(tid, "admin")
        diag = admin.run_diagnostics(tid, "admin_1")
        assert diag["total_issues"] >= 1
        assert diag["needs_attention"]

    # ── Deliverables ──

    def test_tenant_health_report_deliverable(self, admin):
        admin.create_tenant("HR1", "HR1 Inc", admin_user="admin")
        report = admin.generate_tenant_health_report()
        assert report["total_tenants"] == 1
        assert "tenants" in report
        assert "by_grade" in report

    def test_support_audit_deliverable(self, admin):
        t = admin.create_tenant("SA1", "SA1 Inc", admin_user="admin")
        tid = t["tenant_id"]
        admin.create_support_snapshot(tid, "admin", "Test")

        audit = admin.generate_support_audit()
        assert audit["total_snapshots"] == 1

    def test_admin_audit_log(self, admin):
        admin.create_tenant("LogCo", "Log Inc", admin_user="admin")
        log = admin.get_admin_audit_log()
        assert len(log) >= 1
        assert log[0]["operation"] == "CREATE_TENANT"

    # ── Tenant Isolation ──

    def test_tenant_isolation(self, admin):
        admin.create_tenant("IsoA", "IsoA Inc", admin_user="admin")
        admin.create_tenant("IsoB", "IsoB Inc", admin_user="admin")

        result = admin.verify_tenant_isolation()
        assert result["isolation_status"] == "PASS"

    # ── Full Lifecycle ──

    def test_full_customer_lifecycle(self, admin):
        """Tenant lifecycle: create → invite → workspace → quota → health → snapshot."""
        # 1. Create tenant
        t = admin.create_tenant("FullCycle", "FullCycle Pharma",
                               tier="TRIAL", contact_email="ops@fullcycle.com",
                               admin_user="ops_admin")
        tid = t["tenant_id"]

        # 2. Invite users
        admin.invite_user(tid, "scientist@fc.com", "Dr. Alpha", ["SCIENTIST"], "ops_admin")
        admin.invite_user(tid, "lead@fc.com", "Dr. Beta", ["RESEARCH_LEAD"], "ops_admin")

        # 3. Create workspace
        ws = admin.create_workspace(tid, "Oncology Discovery",
                                   "Oncology drug repurposing", "ops_admin")

        # 4. Check quota
        snap = admin.get_quota_snapshot(tid)
        assert snap["tenant_id"] == tid

        # 5. Check health
        health = admin.assess_tenant_health(tid)
        assert health["health_grade"] == "HEALTHY"

        # 6. Create support snapshot
        snap = admin.create_support_snapshot(tid, "ops_admin",
                                            "Initial onboarding complete")
        assert snap["snapshot_hash"]

        # 7. Upgrade subscription
        upgraded = admin.update_subscription(tid, "PROFESSIONAL", "ops_admin")
        assert upgraded["tier"] == "PROFESSIONAL"

        # 8. Run diagnostics
        diag = admin.run_diagnostics(tid, "ops_admin")
        assert not diag["needs_attention"]

        # 9. Verify audit trail
        log = admin.get_admin_audit_log()
        # Operations: CREATE_TENANT, INVITE_USER(x2), CREATE_WORKSPACE,
        # CREATE_SNAPSHOT, UPDATE_SUBSCRIPTION = 6 events
        assert len(log) >= 6

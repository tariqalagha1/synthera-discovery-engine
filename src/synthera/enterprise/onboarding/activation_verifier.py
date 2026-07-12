"""Activation Verifier — verification checks and validation reports.

Runs a suite of verification checks against a provisioned tenant
to confirm activation is complete and all governance guarantees hold.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from synthera.enterprise.tenant import TenantService, TenantStatus
from synthera.enterprise.workspace import WorkspaceService
from synthera.enterprise.rbac import RBACEngine, Role

from .onboarding_types import (
    OnboardingResult, VerificationCheck, ActivationReport, OnboardingStage,
)


class ActivationVerifier:
    """Verifies that a newly provisioned tenant is properly activated.

    Checks: tenant existence, status, workspace creation, admin user,
    role assignment, tenant isolation, and audit readiness.
    """

    VERIFICATION_CHECKS = [
        "TENANT_EXISTS",
        "TENANT_ACTIVE",
        "WORKSPACE_CREATED",
        "ADMIN_USER_EXISTS",
        "ADMIN_HAS_TENANT_ADMIN_ROLE",
        "TENANT_ISOLATION_VERIFIED",
        "ALL_PROVISIONING_STEPS_COMPLETE",
        "ONBOARDING_STAGE_ACTIVE",
    ]

    def __init__(
        self,
        tenant_service: TenantService,
        workspace_service: WorkspaceService,
        rbac: RBACEngine,
    ):
        self._tenants = tenant_service
        self._workspaces = workspace_service
        self._rbac = rbac

    # ── Full Verification ──

    def verify(self, result: OnboardingResult) -> ActivationReport:
        """Run all verification checks against a completed onboarding result."""
        report = ActivationReport(
            tenant_id=result.tenant_id,
            onboarding_request_id=result.request_id,
        )

        now = datetime.now(timezone.utc).isoformat()

        # Check 1: Tenant exists
        report.checks.append(self._check_tenant_exists(result, now))

        # Check 2: Tenant active
        report.checks.append(self._check_tenant_active(result, now))

        # Check 3: Workspace created
        report.checks.append(self._check_workspace_created(result, now))

        # Check 4: Admin user exists
        report.checks.append(self._check_admin_user_exists(result, now))

        # Check 5: Admin has TENANT_ADMIN role
        report.checks.append(self._check_admin_role(result, now))

        # Check 6: Tenant isolation verified
        report.checks.append(self._check_tenant_isolation(result, now))

        # Check 7: All provisioning steps complete
        report.checks.append(self._check_all_steps_complete(result, now))

        # Check 8: Onboarding stage is ACTIVE
        report.checks.append(self._check_stage_active(result, now))

        # Assess overall status
        failures = [c for c in report.checks if c.status == "FAIL"]
        warnings = [c for c in report.checks if c.status == "WARN"]

        if not failures and not warnings:
            report.overall_status = "PASS"
        elif not failures and warnings:
            report.overall_status = "PASS_WITH_WARNINGS"
        else:
            report.overall_status = "FAIL"

        report.issues = [
            f"{c.check_name}: {c.detail}" for c in report.checks if c.status == "FAIL"
        ] + [
            f"{c.check_name}: {c.detail}" for c in report.checks if c.status == "WARN"
        ]

        return report

    # ── Individual Checks ──

    def _check_tenant_exists(self, result: OnboardingResult,
                              now: str) -> VerificationCheck:
        check = VerificationCheck(
            check_name="TENANT_EXISTS",
            checked_at=now,
        )
        try:
            tenant = self._tenants.get(result.tenant_id)
            check.status = "PASS"
            check.detail = f"Tenant {result.tenant_id[:8]}... exists"
            check.evidence = {
                "tenant_id": tenant.tenant_id,
                "tenant_name": tenant.name,
            }
        except Exception as e:
            check.status = "FAIL"
            check.detail = str(e)
        return check

    def _check_tenant_active(self, result: OnboardingResult,
                              now: str) -> VerificationCheck:
        check = VerificationCheck(
            check_name="TENANT_ACTIVE",
            checked_at=now,
        )
        try:
            tenant = self._tenants.get(result.tenant_id)
            if tenant.status == TenantStatus.ACTIVE:
                check.status = "PASS"
                check.detail = "Tenant status is ACTIVE"
            else:
                check.status = "FAIL"
                check.detail = f"Tenant status is {tenant.status.value}, expected ACTIVE"
            check.evidence = {"status": tenant.status.value}
        except Exception as e:
            check.status = "FAIL"
            check.detail = str(e)
        return check

    def _check_workspace_created(self, result: OnboardingResult,
                                  now: str) -> VerificationCheck:
        check = VerificationCheck(
            check_name="WORKSPACE_CREATED",
            checked_at=now,
        )
        try:
            workspaces = self._workspaces.list_for_tenant(result.tenant_id)
            if workspaces:
                check.status = "PASS"
                check.detail = f"{len(workspaces)} workspace(s) found"
                check.evidence = {
                    "workspace_count": len(workspaces),
                    "workspaces": [{"id": ws.workspace_id, "name": ws.name} for ws in workspaces],
                }
            else:
                check.status = "FAIL"
                check.detail = "No workspaces found for tenant"
        except Exception as e:
            check.status = "FAIL"
            check.detail = str(e)
        return check

    def _check_admin_user_exists(self, result: OnboardingResult,
                                  now: str) -> VerificationCheck:
        check = VerificationCheck(
            check_name="ADMIN_USER_EXISTS",
            checked_at=now,
        )
        try:
            admin_user_id = result.credentials.get("admin_user_id", "")
            if admin_user_id:
                user = self._rbac._users.get(admin_user_id)
                if user:
                    check.status = "PASS"
                    check.detail = f"Admin user {user.email} found"
                    check.evidence = {
                        "user_id": user.user_id,
                        "email": user.email,
                        "is_active": user.is_active,
                    }
                else:
                    check.status = "FAIL"
                    check.detail = f"Admin user {admin_user_id} not found in RBAC"
            else:
                check.status = "WARN"
                check.detail = "No admin_user_id in credentials — user may not have been provisioned"
        except Exception as e:
            check.status = "FAIL"
            check.detail = str(e)
        return check

    def _check_admin_role(self, result: OnboardingResult,
                           now: str) -> VerificationCheck:
        check = VerificationCheck(
            check_name="ADMIN_HAS_TENANT_ADMIN_ROLE",
            checked_at=now,
        )
        try:
            admin_user_id = result.credentials.get("admin_user_id", "")
            if admin_user_id:
                user = self._rbac._users.get(admin_user_id)
                if user and Role.TENANT_ADMIN in user.roles:
                    check.status = "PASS"
                    check.detail = "Admin user has TENANT_ADMIN role"
                    check.evidence = {"roles": [r.value for r in user.roles]}
                elif user:
                    check.status = "WARN"
                    check.detail = f"Admin user does not have TENANT_ADMIN role. Roles: {[r.value for r in user.roles]}"
                else:
                    check.status = "FAIL"
                    check.detail = "Admin user not found"
            else:
                check.status = "WARN"
                check.detail = "Cannot verify — no admin_user_id in credentials"
        except Exception as e:
            check.status = "FAIL"
            check.detail = str(e)
        return check

    def _check_tenant_isolation(self, result: OnboardingResult,
                                 now: str) -> VerificationCheck:
        check = VerificationCheck(
            check_name="TENANT_ISOLATION_VERIFIED",
            checked_at=now,
        )
        try:
            # Verify that tenant exists and is properly scoped
            tenant = self._tenants.get(result.tenant_id)
            workspaces = self._workspaces.list_for_tenant(result.tenant_id)
            # All workspaces should belong to this tenant
            cross_tenant = [ws for ws in workspaces if ws.tenant_id != result.tenant_id]
            if cross_tenant:
                check.status = "FAIL"
                check.detail = f"Cross-tenant workspace contamination: {len(cross_tenant)} workspaces"
            else:
                check.status = "PASS"
                check.detail = "All workspaces properly scoped to tenant"
                check.evidence = {
                    "workspace_count": len(workspaces),
                    "all_scoped_to_tenant": True,
                }
        except Exception as e:
            check.status = "FAIL"
            check.detail = str(e)
        return check

    def _check_all_steps_complete(self, result: OnboardingResult,
                                   now: str) -> VerificationCheck:
        check = VerificationCheck(
            check_name="ALL_PROVISIONING_STEPS_COMPLETE",
            checked_at=now,
        )
        completed = sum(1 for s in result.steps if s.status.value == "COMPLETED")
        skipped = sum(1 for s in result.steps if s.status.value == "SKIPPED")
        failed = sum(1 for s in result.steps if s.status.value == "FAILED")

        if failed == 0:
            check.status = "PASS"
            check.detail = f"{completed} completed, {skipped} skipped"
        else:
            check.status = "FAIL"
            check.detail = f"{completed} completed, {failed} failed, {skipped} skipped"

        check.evidence = {
            "total_steps": len(result.steps),
            "completed": completed,
            "skipped": skipped,
            "failed": failed,
        }
        return check

    def _check_stage_active(self, result: OnboardingResult,
                             now: str) -> VerificationCheck:
        check = VerificationCheck(
            check_name="ONBOARDING_STAGE_ACTIVE",
            checked_at=now,
        )
        if result.stage == OnboardingStage.ACTIVE:
            check.status = "PASS"
            check.detail = "Onboarding stage is ACTIVE"
        else:
            check.status = "FAIL"
            check.detail = f"Onboarding stage is {result.stage.value}, expected ACTIVE"
        check.evidence = {"stage": result.stage.value}
        return check

    # ── Bulk Operations ──

    def verify_batch(self, results: list[OnboardingResult]) -> list[ActivationReport]:
        """Verify multiple onboarding results."""
        return [self.verify(r) for r in results]

    def verify_and_export(self, result: OnboardingResult) -> dict[str, Any]:
        """Verify and return a JSON-exportable report."""
        report = self.verify(result)
        return report.to_dict()

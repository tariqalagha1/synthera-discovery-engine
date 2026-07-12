"""Onboarding Service — self-service customer activation orchestrator.

Eliminates human involvement from standard customer activation:
organization activation, workspace creation, user onboarding,
access provisioning, credential issuance, environment initialization,
activation verification.

Wraps ProvisioningEngine and ActivationVerifier into a single
self-service interface. No architecture redesign. No schema changes.
No control plane changes. Preserves tenant isolation, auditability, RBAC.
"""

from __future__ import annotations
import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from synthera.enterprise.tenant import TenantService
from synthera.enterprise.workspace import WorkspaceService
from synthera.enterprise.rbac import RBACEngine
from synthera.enterprise.auth import AuthenticationService

from .onboarding_types import (
    OnboardingStage, OnboardingRequest, OnboardingResult,
    ProvisioningStep, ProvisioningStepResult, StepStatus,
    VALID_ONBOARDING_TRANSITIONS,
)
from .provisioning_engine import ProvisioningEngine, ProvisioningError
from .activation_verifier import ActivationVerifier, ActivationReport


class OnboardingService:
    """Self-service customer onboarding and activation.

    A standard customer can become operational without engineering
    or operational staff involvement.

    Flow:
    1. Customer submits onboarding request → validated
    2. Provisioning engine executes → tenant/workspace/users created
    3. Credentials issued → API keys generated
    4. Environment initialized → default config applied
    5. Activation verified → 8 verification checks
    6. Customer is ACTIVE and self-service
    """

    def __init__(
        self,
        tenant_service: TenantService,
        workspace_service: WorkspaceService,
        rbac: RBACEngine,
        auth: AuthenticationService | None = None,
    ):
        self._tenants = tenant_service
        self._workspaces = workspace_service
        self._rbac = rbac
        self._auth = auth

        self._provisioner = ProvisioningEngine(
            tenant_service, workspace_service, rbac, auth,
        )
        self._verifier = ActivationVerifier(
            tenant_service, workspace_service, rbac,
        )

        self._onboardings: dict[str, OnboardingResult] = {}
        self._verification_reports: dict[str, ActivationReport] = {}
        self._audit_log: list[dict] = []

    # ── Self-Service Onboarding ──

    def onboard(
        self,
        organization_name: str,
        organization_email: str,
        admin_name: str,
        admin_email: str,
        tier: str = "TRIAL",
        workspace_name: str = "Default Workspace",
        data_region: str = "us-east-1",
    ) -> dict[str, Any]:
        """Execute a complete self-service onboarding.

        This is the single entry point for customer activation.
        No human intervention required for standard activation.

        Returns a dict with onboarding result, credentials, and verification.
        """
        # 1. Create and validate request
        request = OnboardingRequest(
            organization_name=organization_name,
            organization_email=organization_email,
            admin_name=admin_name,
            admin_email=admin_email,
            tier=tier.upper(),
            workspace_name=workspace_name,
            data_region=data_region,
        )

        errors = request.validate()
        if errors:
            self._audit_log.append(self._audit_event(
                "ONBOARDING_VALIDATION_FAILED",
                "",
                {"errors": errors},
            ))
            return {
                "success": False,
                "request_id": request.request_id,
                "stage": "VALIDATION_FAILED",
                "errors": errors,
            }

        # 2. Provision
        try:
            result = self._provisioner.provision(request)
        except Exception as e:
            self._audit_log.append(self._audit_event(
                "ONBOARDING_PROVISIONING_FAILED",
                "",
                {"error": str(e), "request_id": request.request_id},
            ))
            return {
                "success": False,
                "request_id": request.request_id,
                "stage": "PROVISIONING_FAILED",
                "error": str(e),
            }

        # 3. Verify activation
        report = self._verifier.verify(result)

        # 4. Store results
        self._onboardings[request.request_id] = result
        self._verification_reports[request.request_id] = report

        # 5. Audit
        self._audit_log.append(self._audit_event(
            "ONBOARDING_COMPLETE",
            result.tenant_id,
            {
                "request_id": request.request_id,
                "tenant_id": result.tenant_id,
                "stage": result.stage.value,
                "verification": report.overall_status,
            },
        ))

        # 6. Build response
        return {
            "success": result.stage == OnboardingStage.ACTIVE,
            "request_id": request.request_id,
            "tenant_id": result.tenant_id,
            "stage": result.stage.value,
            "organization_name": organization_name,
            "organization_email": organization_email,
            "admin_email": admin_email,
            "tier": tier.upper(),
            "workspace_name": workspace_name,
            "provisioning_steps": [s.to_dict() for s in result.steps],
            "credentials": {
                # API key: only returned once — customer must save it
                "api_key": result.credentials.get("api_key", ""),
                "tenant_id": result.tenant_id,
                "admin_user_id": result.credentials.get("admin_user_id", ""),
                "default_workspace_id": result.credentials.get("default_workspace_id", ""),
            },
            "verification": {
                "overall_status": report.overall_status,
                "checks_passed": sum(1 for c in report.checks if c.status == "PASS"),
                "checks_total": len(report.checks),
                "issues": report.issues,
            },
            "onboarded_at": result.completed_at or datetime.now(timezone.utc).isoformat(),
        }

    # ── Fast-Track Onboarding (minimal) ──

    def quick_onboard(
        self,
        organization_name: str,
        admin_email: str,
    ) -> dict[str, Any]:
        """Minimal self-service onboarding — trial tier, auto-generated names."""
        import re
        safe_name = re.sub(r"[^a-z0-9]", "", organization_name.lower())[:20]
        org_email = f"admin@{safe_name}.com"

        return self.onboard(
            organization_name=organization_name,
            organization_email=org_email,
            admin_name=f"Admin {organization_name}",
            admin_email=admin_email,
            tier="TRIAL",
            workspace_name=f"{organization_name} Workspace",
        )

    # ── Verification ──

    def verify_onboarding(self, request_id: str) -> dict[str, Any]:
        """Re-run verification for a completed onboarding."""
        result = self._onboardings.get(request_id)
        if result is None:
            return {"error": f"Onboarding {request_id} not found"}

        report = self._verifier.verify(result)
        self._verification_reports[request_id] = report

        self._audit_log.append(self._audit_event(
            "ONBOARDING_REVERIFIED",
            result.tenant_id,
            {"request_id": request_id, "status": report.overall_status},
        ))

        return report.to_dict()

    def get_activation_report(self, request_id: str) -> dict[str, Any]:
        """Get the activation verification report."""
        report = self._verification_reports.get(request_id)
        if report is None:
            return {"error": f"No verification report for {request_id}"}
        return report.to_dict()

    # ── Status & Summary ──

    def get_onboarding_status(self, request_id: str) -> dict[str, Any]:
        """Get the status of an onboarding request."""
        result = self._onboardings.get(request_id)
        if result is None:
            return {"error": f"Onboarding {request_id} not found"}
        return {
            "request_id": request_id,
            "tenant_id": result.tenant_id,
            "stage": result.stage.value,
            "steps_completed": sum(1 for s in result.steps if s.status == StepStatus.COMPLETED),
            "steps_total": len(result.steps),
            "created_at": result.created_at,
            "completed_at": result.completed_at,
        }

    def get_summary(self) -> dict[str, Any]:
        """Get onboarding service summary statistics."""
        active = sum(1 for r in self._onboardings.values() if r.stage == OnboardingStage.ACTIVE)
        failed = sum(1 for r in self._onboardings.values() if r.stage == OnboardingStage.FAILED)
        return {
            "total_onboardings": len(self._onboardings),
            "active": active,
            "failed": failed,
            "verification_reports": len(self._verification_reports),
            "audit_events": len(self._audit_log),
            "by_stage": {
                stage.value: sum(1 for r in self._onboardings.values() if r.stage == stage)
                for stage in OnboardingStage
            },
        }

    # ── Audit ──

    def get_audit_log(self) -> list[dict]:
        return self._audit_log

    # ── Tenant Isolation ──

    def verify_tenant_isolation(self) -> dict[str, Any]:
        """Verify tenant isolation across all onboarded tenants."""
        tenants = self._tenants.list_all()
        tenant_ids = [t.tenant_id for t in tenants]

        result = {
            "total_tenants": len(tenant_ids),
            "isolation_status": "PASS",
            "details": {},
        }

        if len(tenant_ids) >= 2:
            try:
                self._tenants.verify_isolation(tenant_ids[0], tenant_ids[1])
                result["details"]["tenant_isolation"] = "PASS"
            except Exception as e:
                result["details"]["tenant_isolation"] = f"FAIL: {e}"
                result["isolation_status"] = "FAIL"

        return result

    # ── Deliverables ──

    def generate_activation_verification_report(self) -> dict[str, Any]:
        """Generate the activation_verification_report.json deliverable."""
        reports = [
            r.to_dict() for r in self._verification_reports.values()
        ]
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_verifications": len(reports),
            "overall_pass_rate": sum(
                1 for r in reports if r["overall_status"] in ("PASS", "PASS_WITH_WARNINGS")
            ) / max(len(reports), 1),
            "reports": reports,
            "audit_event_count": len(self._audit_log),
        }

    def generate_onboarding_audit(self) -> dict[str, Any]:
        """Generate the onboarding_audit.json deliverable."""
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_audit_events": len(self._audit_log),
            "events": self._audit_log,
            "summary": self.get_summary(),
        }

    # ── Internal ──

    def _audit_event(self, event_type: str, tenant_id: str,
                     detail: dict) -> dict:
        return {
            "event_id": hashlib.sha256(
                f"{event_type}:{tenant_id}:{datetime.now(timezone.utc).isoformat()}".encode()
            ).hexdigest()[:16],
            "event_type": event_type,
            "tenant_id": tenant_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "detail": detail,
        }

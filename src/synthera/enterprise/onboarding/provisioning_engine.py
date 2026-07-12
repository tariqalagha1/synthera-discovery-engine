"""Provisioning Engine — automated tenant/workspace/user provisioning pipeline.

Orchestrates the complete provisioning flow:
TENANT_CREATION → ADMIN_USER_CREATION → WORKSPACE_CREATION →
API_KEY_ISSUANCE → INITIAL_CONFIG → ACTIVATION_VERIFICATION

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from synthera.enterprise.tenant import TenantService, TenantTier
from synthera.enterprise.workspace import WorkspaceService
from synthera.enterprise.rbac import RBACEngine, Role, User
from synthera.enterprise.auth import AuthenticationService

from .onboarding_types import (
    OnboardingStage, OnboardingRequest, OnboardingResult,
    ProvisioningStep, ProvisioningStepResult, StepStatus,
    EnvironmentConfig, VALID_ONBOARDING_TRANSITIONS,
)


class ProvisioningError(Exception):
    pass


class ProvisioningEngine:
    """Automated self-service provisioning engine.

    Takes an OnboardingRequest and drives it through all provisioning
    steps to produce a fully initialized tenant environment.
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
        self._results: dict[str, OnboardingResult] = {}

    # ── Main Provisioning Pipeline ──

    def provision(self, request: OnboardingRequest) -> OnboardingResult:
        """Execute the full provisioning pipeline for a self-service request.

        Returns OnboardingResult with all step details and credentials.
        """
        # Validate request
        errors = request.validate()
        if errors:
            result = OnboardingResult(
                request_id=request.request_id,
                stage=OnboardingStage.FAILED,
            )
            result.steps.append(ProvisioningStepResult(
                step=ProvisioningStep.TENANT_CREATION,
                status=StepStatus.FAILED,
                error="; ".join(errors),
            ))
            result.seal()
            self._results[request.request_id] = result
            return result

        result = OnboardingResult(request_id=request.request_id)
        result = self._transition_stage(result, OnboardingStage.PROVISIONING)

        # Step 1: Tenant Creation
        result = self._step_tenant_creation(request, result)
        if result.has_failures():
            result = self._transition_stage(result, OnboardingStage.FAILED)
            result.seal()
            self._results[request.request_id] = result
            return result

        # Step 2: Admin User Creation
        result = self._step_admin_user(request, result)
        if result.has_failures():
            result = self._transition_stage(result, OnboardingStage.FAILED)
            result.seal()
            self._results[request.request_id] = result
            return result

        # Step 3: Workspace Creation
        result = self._step_workspace(request, result)
        if result.has_failures():
            result = self._transition_stage(result, OnboardingStage.FAILED)
            result.seal()
            self._results[request.request_id] = result
            return result

        result = self._transition_stage(result, OnboardingStage.INITIALIZED)

        # Step 4: API Key Issuance
        result = self._step_api_keys(request, result)
        if result.has_failures():
            result = self._transition_stage(result, OnboardingStage.FAILED)
            result.seal()
            self._results[request.request_id] = result
            return result

        # Step 5: Initial Configuration
        result = self._step_initial_config(request, result)
        if result.has_failures():
            result = self._transition_stage(result, OnboardingStage.FAILED)
            result.seal()
            self._results[request.request_id] = result
            return result

        # Step 6: Activation Verification
        result = self._step_activation_verification(request, result)
        if result.has_failures():
            result = self._transition_stage(result, OnboardingStage.FAILED)
            result.seal()
            self._results[request.request_id] = result
            return result

        # Success
        result = self._transition_stage(result, OnboardingStage.ACTIVE)
        result.completed_at = datetime.now(timezone.utc).isoformat()
        result.seal()
        self._results[request.request_id] = result
        return result

    # ── Provisioning Steps ──

    def _step_tenant_creation(self, request: OnboardingRequest,
                               result: OnboardingResult) -> OnboardingResult:
        step_result = ProvisioningStepResult(
            step=ProvisioningStep.TENANT_CREATION,
            status=StepStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc).isoformat(),
        )

        try:
            tier = TenantTier(request.tier.upper())
            tenant = self._tenants.create(
                name=request.organization_name,
                organization_name=request.organization_name,
                tier=tier,
                contact_email=request.organization_email,
                data_region=request.data_region,
            )
            result.tenant_id = tenant.tenant_id
            step_result.status = StepStatus.COMPLETED
            step_result.detail = {
                "tenant_id": tenant.tenant_id,
                "tenant_name": tenant.name,
                "tier": tenant.tier.value,
            }
        except Exception as e:
            step_result.status = StepStatus.FAILED
            step_result.error = str(e)

        step_result.completed_at = datetime.now(timezone.utc).isoformat()
        result.steps.append(step_result)
        return result

    def _step_admin_user(self, request: OnboardingRequest,
                          result: OnboardingResult) -> OnboardingResult:
        step_result = ProvisioningStepResult(
            step=ProvisioningStep.ADMIN_USER_CREATION,
            status=StepStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc).isoformat(),
        )

        try:
            # Create admin user with TENANT_ADMIN role
            admin_roles = [Role.TENANT_ADMIN]
            user = self._rbac.create_user(
                tenant_id=result.tenant_id,
                email=request.admin_email,
                display_name=request.admin_name,
                roles=admin_roles,
            )
            step_result.status = StepStatus.COMPLETED
            step_result.detail = {
                "user_id": user.user_id,
                "email": user.email,
                "display_name": user.display_name,
                "roles": [r.value for r in user.roles],
            }
            # Store user_id for credential issuance
            result.credentials["admin_user_id"] = user.user_id
        except Exception as e:
            step_result.status = StepStatus.FAILED
            step_result.error = str(e)

        step_result.completed_at = datetime.now(timezone.utc).isoformat()
        result.steps.append(step_result)
        return result

    def _step_workspace(self, request: OnboardingRequest,
                         result: OnboardingResult) -> OnboardingResult:
        step_result = ProvisioningStepResult(
            step=ProvisioningStep.WORKSPACE_CREATION,
            status=StepStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc).isoformat(),
        )

        try:
            ws = self._workspaces.create(
                tenant_id=result.tenant_id,
                name=request.workspace_name,
                description=f"Default workspace for {request.organization_name}",
            )
            step_result.status = StepStatus.COMPLETED
            step_result.detail = {
                "workspace_id": ws.workspace_id,
                "workspace_name": ws.name,
            }
            result.credentials["default_workspace_id"] = ws.workspace_id
        except Exception as e:
            step_result.status = StepStatus.FAILED
            step_result.error = str(e)

        step_result.completed_at = datetime.now(timezone.utc).isoformat()
        result.steps.append(step_result)
        return result

    def _step_api_keys(self, request: OnboardingRequest,
                        result: OnboardingResult) -> OnboardingResult:
        step_result = ProvisioningStepResult(
            step=ProvisioningStep.API_KEY_ISSUANCE,
            status=StepStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc).isoformat(),
        )

        try:
            admin_user_id = result.credentials.get("admin_user_id", "")
            if self._auth and admin_user_id:
                api_key_info = self._auth.create_api_key(
                    user_id=admin_user_id,
                    tenant_id=result.tenant_id,
                    name=f"Onboarding-{request.organization_name[:20]}",
                    expires_days=365,
                )
                result.credentials["api_key"] = api_key_info.get("api_key", "")
                result.credentials["api_key_hash"] = api_key_info.get("key_hash", "")
                step_result.detail = {
                    "key_hash": api_key_info.get("key_hash", ""),
                    "expires_at": api_key_info.get("expires_at", ""),
                }
                step_result.status = StepStatus.COMPLETED
            else:
                # No auth service available — skip credential issuance
                step_result.status = StepStatus.SKIPPED
                step_result.detail = {"reason": "Authentication service not configured"}
        except Exception as e:
            step_result.status = StepStatus.FAILED
            step_result.error = str(e)

        step_result.completed_at = datetime.now(timezone.utc).isoformat()
        result.steps.append(step_result)
        return result

    def _step_initial_config(self, request: OnboardingRequest,
                              result: OnboardingResult) -> OnboardingResult:
        step_result = ProvisioningStepResult(
            step=ProvisioningStep.INITIAL_CONFIG,
            status=StepStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc).isoformat(),
        )

        try:
            ws_id = result.credentials.get("default_workspace_id", "")
            config = EnvironmentConfig(
                tenant_id=result.tenant_id,
                default_workspace_id=ws_id,
            )
            step_result.status = StepStatus.COMPLETED
            step_result.detail = {
                "config": config.to_dict(),
                "initialized_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as e:
            step_result.status = StepStatus.FAILED
            step_result.error = str(e)

        step_result.completed_at = datetime.now(timezone.utc).isoformat()
        result.steps.append(step_result)
        return result

    def _step_activation_verification(self, request: OnboardingRequest,
                                       result: OnboardingResult) -> OnboardingResult:
        step_result = ProvisioningStepResult(
            step=ProvisioningStep.ACTIVATION_VERIFICATION,
            status=StepStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc).isoformat(),
        )

        try:
            # Verify all provisioning steps completed successfully
            all_ok = all(
                s.status in (StepStatus.COMPLETED, StepStatus.SKIPPED)
                for s in result.steps
            )

            if all_ok:
                step_result.status = StepStatus.COMPLETED
                step_result.detail = {
                    "verification_passed": True,
                    "tenant_exists": bool(self._tenants.get(result.tenant_id)),
                    "steps_completed": len([s for s in result.steps if s.status == StepStatus.COMPLETED]),
                    "steps_skipped": len([s for s in result.steps if s.status == StepStatus.SKIPPED]),
                }
            else:
                step_result.status = StepStatus.FAILED
                step_result.error = "One or more provisioning steps failed"
        except Exception as e:
            step_result.status = StepStatus.FAILED
            step_result.error = str(e)

        step_result.completed_at = datetime.now(timezone.utc).isoformat()
        result.steps.append(step_result)
        return result

    # ── Helpers ──

    def get_result(self, request_id: str) -> OnboardingResult:
        """Retrieve a completed onboarding result."""
        if request_id not in self._results:
            raise ProvisioningError(f"Onboarding result {request_id} not found")
        return self._results[request_id]

    def _transition_stage(self, result: OnboardingResult,
                          new_stage: OnboardingStage) -> OnboardingResult:
        current = result.stage
        if current not in VALID_ONBOARDING_TRANSITIONS:
            raise ProvisioningError(f"Invalid current stage: {current}")
        if new_stage not in VALID_ONBOARDING_TRANSITIONS[current]:
            raise ProvisioningError(
                f"Invalid transition: {current.value} -> {new_stage.value}"
            )
        result.stage = new_stage
        return result

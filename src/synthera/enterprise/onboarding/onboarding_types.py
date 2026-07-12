"""Onboarding Types — shared enums, dataclasses, and state machine.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


# ── Onboarding State Machine ──

class OnboardingStage(str, Enum):
    REGISTERED = "REGISTERED"
    PROVISIONING = "PROVISIONING"
    INITIALIZED = "INITIALIZED"
    VERIFIED = "VERIFIED"
    ACTIVE = "ACTIVE"
    FAILED = "FAILED"


VALID_ONBOARDING_TRANSITIONS: dict[OnboardingStage, set[OnboardingStage]] = {
    OnboardingStage.REGISTERED: {OnboardingStage.PROVISIONING, OnboardingStage.FAILED},
    OnboardingStage.PROVISIONING: {OnboardingStage.INITIALIZED, OnboardingStage.FAILED},
    OnboardingStage.INITIALIZED: {OnboardingStage.VERIFIED, OnboardingStage.ACTIVE, OnboardingStage.FAILED},
    OnboardingStage.VERIFIED: {OnboardingStage.ACTIVE, OnboardingStage.FAILED},
    OnboardingStage.ACTIVE: {OnboardingStage.FAILED},
    OnboardingStage.FAILED: set(),
}


# ── Provisioning Steps ──

class ProvisioningStep(str, Enum):
    TENANT_CREATION = "TENANT_CREATION"
    ADMIN_USER_CREATION = "ADMIN_USER_CREATION"
    WORKSPACE_CREATION = "WORKSPACE_CREATION"
    API_KEY_ISSUANCE = "API_KEY_ISSUANCE"
    INITIAL_CONFIG = "INITIAL_CONFIG"
    ACTIVATION_VERIFICATION = "ACTIVATION_VERIFICATION"


class StepStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"
    FAILED = "FAILED"


# ── Onboarding Request ──

@dataclass
class OnboardingRequest:
    """Self-service onboarding request from a customer."""
    request_id: str = field(default_factory=lambda: str(uuid4()))
    organization_name: str = ""
    organization_email: str = ""
    admin_name: str = ""
    admin_email: str = ""
    tier: str = "TRIAL"
    workspace_name: str = "Default Workspace"
    data_region: str = "us-east-1"
    submitted_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def validate(self) -> list[str]:
        """Validate required fields. Returns list of validation errors."""
        errors = []
        if not self.organization_name.strip():
            errors.append("organization_name is required")
        if not self.organization_email.strip():
            errors.append("organization_email is required")
        elif "@" not in self.organization_email:
            errors.append("organization_email must be a valid email")
        if not self.admin_name.strip():
            errors.append("admin_name is required")
        if not self.admin_email.strip():
            errors.append("admin_email is required")
        elif "@" not in self.admin_email:
            errors.append("admin_email must be a valid email")
        valid_tiers = {"TRIAL", "ACADEMIC", "PROFESSIONAL", "ENTERPRISE"}
        if self.tier.upper() not in valid_tiers:
            errors.append(f"tier must be one of: {', '.join(sorted(valid_tiers))}")
        return errors

    def to_dict(self) -> dict:
        return {
            "request_id": self.request_id,
            "organization_name": self.organization_name,
            "organization_email": self.organization_email,
            "admin_name": self.admin_name,
            "admin_email": self.admin_email,
            "tier": self.tier,
            "workspace_name": self.workspace_name,
            "data_region": self.data_region,
            "submitted_at": self.submitted_at,
        }


# ── Provisioning Result ──

@dataclass
class ProvisioningStepResult:
    step: ProvisioningStep
    status: StepStatus = StepStatus.PENDING
    started_at: str = ""
    completed_at: str = ""
    detail: dict = field(default_factory=dict)
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "step": self.step.value,
            "status": self.status.value,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "detail": self.detail,
            "error": self.error,
        }


@dataclass
class OnboardingResult:
    """Complete onboarding result with all provisioning steps."""
    request_id: str = ""
    tenant_id: str = ""
    stage: OnboardingStage = OnboardingStage.REGISTERED
    steps: list[ProvisioningStepResult] = field(default_factory=list)
    credentials: dict = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    result_hash: str = ""

    def all_steps_completed(self) -> bool:
        return all(s.status in (StepStatus.COMPLETED, StepStatus.SKIPPED) for s in self.steps)

    def has_failures(self) -> bool:
        return any(s.status == StepStatus.FAILED for s in self.steps)

    def compute_hash(self) -> str:
        payload = json.dumps({
            "request_id": self.request_id,
            "tenant_id": self.tenant_id,
            "stage": self.stage.value,
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()[:16]

    def seal(self) -> None:
        self.result_hash = self.compute_hash()

    def to_dict(self) -> dict:
        return {
            "request_id": self.request_id,
            "tenant_id": self.tenant_id,
            "stage": self.stage.value,
            "steps": [s.to_dict() for s in self.steps],
            "credentials": self.credentials,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "result_hash": self.result_hash,
        }


# ── Activation Verification ──

@dataclass
class VerificationCheck:
    check_id: str = field(default_factory=lambda: str(uuid4()))
    check_name: str = ""
    status: str = "PENDING"  # PASS, FAIL, WARN, SKIP
    detail: str = ""
    evidence: dict = field(default_factory=dict)
    checked_at: str = ""

    def to_dict(self) -> dict:
        return {
            "check_id": self.check_id,
            "check_name": self.check_name,
            "status": self.status,
            "detail": self.detail,
            "evidence": self.evidence,
            "checked_at": self.checked_at,
        }


@dataclass
class ActivationReport:
    report_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    onboarding_request_id: str = ""
    checks: list[VerificationCheck] = field(default_factory=list)
    overall_status: str = "PENDING"
    issues: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def all_checks_pass(self) -> bool:
        return all(c.status == "PASS" for c in self.checks)

    def critical_issues(self) -> int:
        return sum(1 for c in self.checks if c.status == "FAIL")

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "tenant_id": self.tenant_id,
            "onboarding_request_id": self.onboarding_request_id,
            "checks": [c.to_dict() for c in self.checks],
            "overall_status": self.overall_status,
            "issues": self.issues,
            "generated_at": self.generated_at,
        }


# ── Environment Config ──

@dataclass
class EnvironmentConfig:
    """Default environment configuration for a new tenant."""
    tenant_id: str = ""
    default_workspace_id: str = ""
    default_quota_profile: str = "STANDARD"
    feature_flags: dict = field(default_factory=lambda: {
        "graph_discovery": True,
        "literature_search": True,
        "ethnomedicine": True,
        "rwe_analysis": True,
        "serendipity": True,
        "mechanism_discovery": True,
        "portfolio_ranking": True,
        "report_export": True,
    })
    notification_preferences: dict = field(default_factory=lambda: {
        "email": True,
        "in_app": True,
        "digest": "weekly",
    })
    retention_policy_days: int = 2555  # 7 years

    def to_dict(self) -> dict:
        return {
            "tenant_id": self.tenant_id,
            "default_workspace_id": self.default_workspace_id,
            "default_quota_profile": self.default_quota_profile,
            "feature_flags": self.feature_flags,
            "notification_preferences": self.notification_preferences,
            "retention_policy_days": self.retention_policy_days,
        }

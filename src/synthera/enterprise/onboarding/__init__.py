"""Onboarding Service — Self-service customer activation.

Eliminates human involvement from standard customer activation:
organization activation, workspace creation, user onboarding,
access provisioning, credential issuance, environment initialization,
activation verification.

Modules:
- onboarding_types: State machine, enums, dataclasses
- provisioning_engine: Automated provisioning pipeline
- activation_verifier: Verification checks, validation reports
- onboarding_service: Self-service orchestrator
"""

from .onboarding_types import (
    OnboardingStage, OnboardingRequest, OnboardingResult,
    ProvisioningStep, ProvisioningStepResult, StepStatus,
    VerificationCheck, ActivationReport, EnvironmentConfig,
    VALID_ONBOARDING_TRANSITIONS,
)
from .provisioning_engine import ProvisioningEngine, ProvisioningError
from .activation_verifier import ActivationVerifier
from .onboarding_service import OnboardingService

__all__ = [
    "OnboardingStage", "OnboardingRequest", "OnboardingResult",
    "ProvisioningStep", "ProvisioningStepResult", "StepStatus",
    "VerificationCheck", "ActivationReport", "EnvironmentConfig",
    "VALID_ONBOARDING_TRANSITIONS",
    "ProvisioningEngine", "ProvisioningError",
    "ActivationVerifier",
    "OnboardingService",
]

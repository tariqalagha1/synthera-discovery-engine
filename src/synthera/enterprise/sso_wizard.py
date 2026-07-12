"""SSO Self-Service Wizard — guided IdP configuration for customer IT teams.

Wraps the IdentityService to provide a step-by-step self-service
SSO setup flow. Tenant admins configure their own IdP without
requiring a Synthera engineer.

Pattern I enterprise operational service. No control plane changes.
No schema modifications. No architecture redesign.
"""

from __future__ import annotations
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4
from typing import Any


# ═══════════════════════════════════════════════════════════════
# Types
# ═══════════════════════════════════════════════════════════════

class WizardStep(str, Enum):
    """Sequential wizard steps for SSO setup."""
    PROVIDER_SELECTION = "PROVIDER_SELECTION"     # Choose IdP type
    METADATA_ENTRY = "METADATA_ENTRY"              # Enter IdP details
    ATTRIBUTE_MAPPING = "ATTRIBUTE_MAPPING"        # Map claims to roles
    VALIDATION = "VALIDATION"                      # Validate configuration
    CONNECTION_TEST = "CONNECTION_TEST"            # Test auth flow
    ACTIVATION = "ACTIVATION"                      # Enable SSO
    COMPLETE = "COMPLETE"                          # Done


class WizardStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ABANDONED = "ABANDONED"


class ProviderTemplate(str, Enum):
    """Pre-configured IdP templates with known endpoints."""
    OKTA = "OKTA"
    AZURE_AD = "AZURE_AD"
    PING_IDENTITY = "PING_IDENTITY"
    GOOGLE_WORKSPACE = "GOOGLE_WORKSPACE"
    ONELOGIN = "ONELOGIN"
    JUMPCLOUD = "JUMPCLOUD"
    CUSTOM = "CUSTOM"


class TestResult(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARN = "WARN"


class SSOWizardError(Exception):
    """Base exception for SSO wizard."""
    pass


class WizardStateError(SSOWizardError):
    """Invalid wizard state transition."""
    pass


class ConfigurationValidationError(SSOWizardError):
    """SSO configuration validation failed."""
    pass


# ═══════════════════════════════════════════════════════════════
# Provider Templates
# ═══════════════════════════════════════════════════════════════

@dataclass
class IdPTemplate:
    """Pre-configured template for a known identity provider."""
    provider: ProviderTemplate
    protocol: str               # "OIDC" or "SAML"
    display_name: str
    description: str
    default_endpoints: dict[str, str] = field(default_factory=dict)
    required_fields: list[str] = field(default_factory=list)
    documentation_url: str = ""
    setup_instructions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "provider": self.provider.value,
            "protocol": self.protocol,
            "display_name": self.display_name,
            "description": self.description,
            "default_endpoints": self.default_endpoints,
            "required_fields": self.required_fields,
            "documentation_url": self.documentation_url,
            "setup_instructions": self.setup_instructions,
        }


# ── Pre-built templates for common IdPs ──

PROVIDER_TEMPLATES: dict[ProviderTemplate, IdPTemplate] = {
    ProviderTemplate.OKTA: IdPTemplate(
        provider=ProviderTemplate.OKTA,
        protocol="OIDC",
        display_name="Okta",
        description="Okta Workforce Identity — the most common enterprise IdP.",
        default_endpoints={
            "issuer_url": "https://{your-okta-domain}/oauth2/default",
            "authorization_endpoint": "https://{your-okta-domain}/oauth2/default/v1/authorize",
            "token_endpoint": "https://{your-okta-domain}/oauth2/default/v1/token",
            "userinfo_endpoint": "https://{your-okta-domain}/oauth2/default/v1/userinfo",
            "jwks_uri": "https://{your-okta-domain}/oauth2/default/v1/keys",
        },
        required_fields=["issuer_url", "client_id", "client_secret"],
        documentation_url="https://developer.okta.com/docs/guides/",
        setup_instructions=[
            "1. In Okta Admin Console, go to Applications → Create App Integration",
            "2. Select OIDC - OpenID Connect, Web Application",
            "3. Set Redirect URI to: https://app.synthera.ai/auth/callback",
            "4. Copy the Client ID and Client Secret",
            "5. Paste them into the wizard below",
        ],
    ),
    ProviderTemplate.AZURE_AD: IdPTemplate(
        provider=ProviderTemplate.AZURE_AD,
        protocol="OIDC",
        display_name="Microsoft Entra ID (Azure AD)",
        description="Microsoft's enterprise identity platform.",
        default_endpoints={
            "issuer_url": "https://login.microsoftonline.com/{tenant-id}/v2.0",
            "authorization_endpoint": "https://login.microsoftonline.com/{tenant-id}/oauth2/v2.0/authorize",
            "token_endpoint": "https://login.microsoftonline.com/{tenant-id}/oauth2/v2.0/token",
            "jwks_uri": "https://login.microsoftonline.com/{tenant-id}/discovery/v2.0/keys",
        },
        required_fields=["issuer_url", "client_id", "client_secret"],
        documentation_url="https://learn.microsoft.com/en-us/entra/identity/",
        setup_instructions=[
            "1. In Azure Portal, go to Microsoft Entra ID → App registrations → New registration",
            "2. Set Redirect URI: https://app.synthera.ai/auth/callback",
            "3. Under Certificates & secrets, create a new client secret",
            "4. Copy the Application (client) ID and Directory (tenant) ID",
            "5. Paste them into the wizard below",
        ],
    ),
    ProviderTemplate.PING_IDENTITY: IdPTemplate(
        provider=ProviderTemplate.PING_IDENTITY,
        protocol="OIDC",
        display_name="Ping Identity (PingOne)",
        description="Ping Identity enterprise SSO platform.",
        default_endpoints={
            "issuer_url": "https://auth.pingone.com/{env-id}/as",
            "authorization_endpoint": "https://auth.pingone.com/{env-id}/as/authorize",
            "token_endpoint": "https://auth.pingone.com/{env-id}/as/token",
            "userinfo_endpoint": "https://auth.pingone.com/{env-id}/as/userinfo",
        },
        required_fields=["issuer_url", "client_id", "client_secret"],
        documentation_url="https://docs.pingidentity.com/",
        setup_instructions=[
            "1. In PingOne Admin, go to Applications → Add Application",
            "2. Select OIDC Web App, set Redirect URI: https://app.synthera.ai/auth/callback",
            "3. Copy the Client ID and Client Secret",
            "4. Paste them into the wizard below",
        ],
    ),
    ProviderTemplate.GOOGLE_WORKSPACE: IdPTemplate(
        provider=ProviderTemplate.GOOGLE_WORKSPACE,
        protocol="OIDC",
        display_name="Google Workspace",
        description="Google's identity platform for Google Workspace organizations.",
        default_endpoints={
            "issuer_url": "https://accounts.google.com",
            "authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth",
            "token_endpoint": "https://oauth2.googleapis.com/token",
            "userinfo_endpoint": "https://openidconnect.googleapis.com/v1/userinfo",
        },
        required_fields=["client_id", "client_secret"],
        documentation_url="https://developers.google.com/identity/openid-connect/",
        setup_instructions=[
            "1. In Google Cloud Console, go to APIs & Services → Credentials",
            "2. Create OAuth 2.0 Client ID (Web application)",
            "3. Add Redirect URI: https://app.synthera.ai/auth/callback",
            "4. Copy the Client ID and Client Secret",
            "5. Paste them into the wizard below",
        ],
    ),
    ProviderTemplate.ONELOGIN: IdPTemplate(
        provider=ProviderTemplate.ONELOGIN,
        protocol="OIDC",
        display_name="OneLogin",
        description="OneLogin unified access management.",
        default_endpoints={
            "issuer_url": "https://{your-subdomain}.onelogin.com/oidc/2",
        },
        required_fields=["issuer_url", "client_id", "client_secret"],
        documentation_url="https://developers.onelogin.com/",
        setup_instructions=[
            "1. In OneLogin Admin, go to Applications → Add App → OpenId Connect",
            "2. Set Redirect URI: https://app.synthera.ai/auth/callback",
            "3. Copy Client ID and Client Secret",
            "4. Paste them into the wizard below",
        ],
    ),
    ProviderTemplate.JUMPCLOUD: IdPTemplate(
        provider=ProviderTemplate.JUMPCLOUD,
        protocol="OIDC",
        display_name="JumpCloud",
        description="JumpCloud open directory platform.",
        default_endpoints={
            "issuer_url": "https://oauth.id.jumpcloud.com",
        },
        required_fields=["issuer_url", "client_id", "client_secret"],
        documentation_url="https://docs.jumpcloud.com/",
        setup_instructions=[
            "1. In JumpCloud Admin, go to SSO Applications → Add Application",
            "2. Configure with Redirect URI: https://app.synthera.ai/auth/callback",
            "3. Copy Client ID and Client Secret",
            "4. Paste them into the wizard below",
        ],
    ),
    ProviderTemplate.CUSTOM: IdPTemplate(
        provider=ProviderTemplate.CUSTOM,
        protocol="OIDC",
        display_name="Custom IdP",
        description="Any OIDC or SAML-compatible identity provider.",
        default_endpoints={},
        required_fields=["issuer_url", "client_id", "client_secret"],
        documentation_url="",
        setup_instructions=[
            "Configure your IdP with Redirect URI: https://app.synthera.ai/auth/callback",
            "Enter your IdP details below.",
        ],
    ),
}


# ═══════════════════════════════════════════════════════════════
# Data Classes
# ═══════════════════════════════════════════════════════════════

@dataclass
class SSOConfiguration:
    """The SSO configuration being built through the wizard."""
    config_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    provider_template: ProviderTemplate = ProviderTemplate.CUSTOM
    protocol: str = "OIDC"
    provider_name: str = ""
    issuer_url: str = ""
    client_id: str = ""
    client_secret: str = ""            # Stored hashed; displayed only during entry
    authorization_endpoint: str = ""
    token_endpoint: str = ""
    userinfo_endpoint: str = ""
    jwks_uri: str = ""
    scopes: list[str] = field(default_factory=lambda: ["openid", "profile", "email"])
    attribute_mappings: dict[str, str] = field(default_factory=lambda: {
        "email": "email",
        "display_name": "name",
        "groups": "groups",
        "roles": "roles",
    })
    current_step: WizardStep = WizardStep.PROVIDER_SELECTION
    status: WizardStatus = WizardStatus.IN_PROGRESS
    provider_id: str = ""              # Set after IdentityService registration
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = ""

    def to_dict(self) -> dict:
        return {
            "config_id": self.config_id,
            "tenant_id": self.tenant_id,
            "provider_template": self.provider_template.value,
            "protocol": self.protocol,
            "provider_name": self.provider_name,
            "issuer_url": self.issuer_url,
            "current_step": self.current_step.value,
            "status": self.status.value,
            "provider_id": self.provider_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class ValidationResult:
    """Result of validating an SSO configuration."""
    valid: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "checks": self.checks,
        }


@dataclass
class ConnectionTestResult:
    """Result of testing an SSO connection."""
    test_id: str = field(default_factory=lambda: str(uuid4()))
    result: TestResult = TestResult.FAIL
    connection_ok: bool = False
    metadata_resolved: bool = False
    endpoints_reachable: bool = False
    token_exchange_ok: bool = False
    user_resolution_ok: bool = False
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    performed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "test_id": self.test_id,
            "result": self.result.value,
            "connection_ok": self.connection_ok,
            "metadata_resolved": self.metadata_resolved,
            "endpoints_reachable": self.endpoints_reachable,
            "token_exchange_ok": self.token_exchange_ok,
            "user_resolution_ok": self.user_resolution_ok,
            "errors": self.errors,
            "warnings": self.warnings,
            "performed_at": self.performed_at,
        }


@dataclass
class SSOHealthStatus:
    """Current health/status of the SSO integration."""
    tenant_id: str = ""
    provider_name: str = ""
    protocol: str = ""
    active: bool = False
    last_test_result: TestResult = TestResult.FAIL
    last_tested_at: str = ""
    days_since_last_auth: int = 0
    certificate_expiry_days: int | None = None
    warnings: list[str] = field(default_factory=list)
    checked_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "tenant_id": self.tenant_id,
            "provider_name": self.provider_name,
            "protocol": self.protocol,
            "active": self.active,
            "last_test_result": self.last_test_result.value,
            "last_tested_at": self.last_tested_at,
            "days_since_last_auth": self.days_since_last_auth,
            "certificate_expiry_days": self.certificate_expiry_days,
            "warnings": self.warnings,
            "checked_at": self.checked_at,
        }


@dataclass
class SSOWizardAuditEvent:
    """Append-only audit event for SSO wizard operations."""
    event_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    event_type: str = ""
    detail: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    previous_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "tenant_id": self.tenant_id,
            "event_type": self.event_type,
            "detail": self.detail,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
        }

    def compute_hash(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, default=str)
        return hashlib.sha256(payload.encode()).hexdigest()


# ═══════════════════════════════════════════════════════════════
# SSO Wizard Service
# ═══════════════════════════════════════════════════════════════

class SSOWizardService:
    """Self-service SSO setup wizard for tenant administrators.

    Wraps IdentityService to provide a guided, validated, audited
    SSO configuration flow that customer IT teams can complete
    without Synthera engineering intervention.

    Dependencies: IdentityService (required), TenantService (validated at start).
    """

    VALID_STEP_TRANSITIONS: dict[WizardStep, set[WizardStep]] = {
        WizardStep.PROVIDER_SELECTION: {WizardStep.METADATA_ENTRY},
        WizardStep.METADATA_ENTRY: {WizardStep.ATTRIBUTE_MAPPING, WizardStep.PROVIDER_SELECTION},
        WizardStep.ATTRIBUTE_MAPPING: {WizardStep.VALIDATION, WizardStep.METADATA_ENTRY},
        WizardStep.VALIDATION: {WizardStep.CONNECTION_TEST, WizardStep.METADATA_ENTRY},
        WizardStep.CONNECTION_TEST: {WizardStep.ACTIVATION, WizardStep.METADATA_ENTRY},
        WizardStep.ACTIVATION: {WizardStep.COMPLETE},
        WizardStep.COMPLETE: set(),
    }

    def __init__(self, identity_service: Any):
        """Initialize the wizard with an IdentityService instance.

        Args:
            identity_service: IdentityService from enterprise.identity.
        """
        self._identity = identity_service
        self._configs: dict[str, SSOConfiguration] = {}       # tenant_id → config
        self._validations: dict[str, ValidationResult] = {}   # tenant_id → result
        self._tests: dict[str, ConnectionTestResult] = {}     # tenant_id → result
        self._audit_events: list[SSOWizardAuditEvent] = []

    # ── Wizard Lifecycle ──

    def start_wizard(self, tenant_id: str) -> SSOConfiguration:
        """Begin the SSO setup wizard for a tenant.

        Creates a new configuration session. Only one wizard session
        per tenant at a time.
        """
        if not tenant_id:
            raise SSOWizardError("tenant_id is required")

        if tenant_id in self._configs:
            existing = self._configs[tenant_id]
            if existing.status == WizardStatus.IN_PROGRESS:
                raise SSOWizardError(
                    f"SSO wizard already in progress for tenant {tenant_id}. "
                    f"Current step: {existing.current_step.value}. Use resume_wizard() "
                    f"or abandon_wizard() first."
                )

        config = SSOConfiguration(tenant_id=tenant_id)
        self._configs[tenant_id] = config
        self._audit("WIZARD_STARTED", tenant_id, {})
        return config

    def resume_wizard(self, tenant_id: str) -> SSOConfiguration:
        """Resume an existing wizard session."""
        config = self._configs.get(tenant_id)
        if config is None:
            raise SSOWizardError(f"No wizard session for tenant {tenant_id}")
        if config.status != WizardStatus.IN_PROGRESS:
            raise SSOWizardError(
                f"Cannot resume wizard in status {config.status.value}"
            )
        return config

    def get_wizard_state(self, tenant_id: str) -> SSOConfiguration | None:
        """Get current wizard state for a tenant."""
        return self._configs.get(tenant_id)

    def abandon_wizard(self, tenant_id: str) -> None:
        """Abandon an in-progress wizard session."""
        config = self._configs.get(tenant_id)
        if config is None:
            return
        if config.status != WizardStatus.IN_PROGRESS:
            raise SSOWizardError("Can only abandon in-progress wizards")
        config.status = WizardStatus.ABANDONED
        self._audit("WIZARD_ABANDONED", tenant_id, {"step": config.current_step.value})

    # ── Step 1: Provider Selection ──

    def list_provider_templates(self) -> list[dict]:
        """List all available IdP templates with setup instructions."""
        return [tpl.to_dict() for tpl in PROVIDER_TEMPLATES.values()]

    def select_provider(
        self, tenant_id: str, provider: str, protocol: str = "OIDC",
    ) -> SSOConfiguration:
        """Select an identity provider template.

        Args:
            tenant_id: Tenant being configured.
            provider: One of ProviderTemplate values (e.g., "OKTA", "AZURE_AD").
            protocol: "OIDC" or "SAML". Defaults to "OIDC".
        """
        config = self._require_wizard(tenant_id)
        self._advance_step(config, WizardStep.PROVIDER_SELECTION, WizardStep.METADATA_ENTRY)

        try:
            template_enum = ProviderTemplate(provider.upper())
        except ValueError:
            raise SSOWizardError(
                f"Unknown provider: {provider}. "
                f"Available: {[p.value for p in ProviderTemplate]}"
            )

        if protocol.upper() not in ("OIDC", "SAML"):
            raise SSOWizardError(f"Unsupported protocol: {protocol}. Use OIDC or SAML.")

        template = PROVIDER_TEMPLATES[template_enum]
        config.provider_template = template_enum
        config.protocol = protocol.upper()
        config.provider_name = template.display_name

        # Pre-fill default endpoints from template
        for key, value in template.default_endpoints.items():
            if hasattr(config, key):
                setattr(config, key, value)

        self._audit("PROVIDER_SELECTED", tenant_id, {
            "provider": provider.upper(),
            "protocol": protocol.upper(),
        })
        return config

    # ── Step 2: Metadata Entry ──

    def enter_metadata(
        self, tenant_id: str,
        issuer_url: str = "",
        client_id: str = "",
        client_secret: str = "",
        authorization_endpoint: str = "",
        token_endpoint: str = "",
        userinfo_endpoint: str = "",
        jwks_uri: str = "",
        scopes: list[str] | None = None,
        **kwargs,
    ) -> SSOConfiguration:
        """Enter IdP metadata details.

        Overrides template defaults with customer-specific values.
        """
        config = self._require_wizard(tenant_id)
        self._advance_step(config, WizardStep.METADATA_ENTRY, WizardStep.ATTRIBUTE_MAPPING)

        if issuer_url:
            config.issuer_url = issuer_url
        if client_id:
            config.client_id = client_id
        if client_secret:
            config.client_secret = hashlib.sha256(client_secret.encode()).hexdigest()
        if authorization_endpoint:
            config.authorization_endpoint = authorization_endpoint
        if token_endpoint:
            config.token_endpoint = token_endpoint
        if userinfo_endpoint:
            config.userinfo_endpoint = userinfo_endpoint
        if jwks_uri:
            config.jwks_uri = jwks_uri
        if scopes is not None:
            config.scopes = scopes

        self._audit("METADATA_ENTERED", tenant_id, {
            "issuer_url": config.issuer_url,
            "has_client_secret": bool(config.client_secret),
        })
        return config

    # ── Step 3: Attribute Mapping ──

    def configure_attribute_mapping(
        self, tenant_id: str, mappings: dict[str, str],
    ) -> SSOConfiguration:
        """Configure how IdP claims map to Synthera user attributes.

        Args:
            tenant_id: Tenant being configured.
            mappings: Dict mapping IdP claim → Synthera attribute.
                      e.g., {"email": "email", "groups": "groups", "roles": "roles"}
        """
        config = self._require_wizard(tenant_id)
        self._advance_step(config, WizardStep.ATTRIBUTE_MAPPING, WizardStep.VALIDATION)

        valid_synthera_attrs = {"email", "display_name", "groups", "roles", "department", "title"}
        for claim, attr in mappings.items():
            if attr not in valid_synthera_attrs and not attr.startswith("custom:"):
                raise ConfigurationValidationError(
                    f"Unknown Synthera attribute: {attr}. "
                    f"Valid attributes: {valid_synthera_attrs} or custom:name"
                )

        config.attribute_mappings = dict(mappings)
        self._audit("ATTRIBUTE_MAPPING_CONFIGURED", tenant_id, {
            "mappings": config.attribute_mappings,
        })
        return config

    # ── Step 4: Validation ──

    def validate_configuration(self, tenant_id: str) -> ValidationResult:
        """Validate the SSO configuration before testing.

        Checks: required fields, URL format, protocol consistency,
        attribute mapping validity.
        """
        config = self._require_wizard(tenant_id)
        self._advance_step(config, WizardStep.VALIDATION, WizardStep.CONNECTION_TEST)

        result = ValidationResult()
        template = PROVIDER_TEMPLATES[config.provider_template]

        # 1. Required fields check
        for field in template.required_fields:
            value = getattr(config, field, "")
            if not value:
                result.errors.append(f"Required field '{field}' is empty")
                result.checks.append({"check": field, "status": "FAIL", "message": f"{field} is required"})
            else:
                result.checks.append({"check": field, "status": "PASS", "message": f"{field} is present"})

        # 2. URL format validation
        url_fields = ["issuer_url", "authorization_endpoint", "token_endpoint",
                       "userinfo_endpoint", "jwks_uri"]
        url_pattern = re.compile(r"^https://[^\s]+$")
        for uf in url_fields:
            value = getattr(config, uf, "")
            if value and not url_pattern.match(value):
                result.errors.append(f"Invalid URL format for {uf}: {value}")
                result.checks.append({"check": uf, "status": "FAIL", "message": f"Invalid URL: {value}"})

        # 3. Issuer URL must be present for OIDC
        if config.protocol == "OIDC" and not config.issuer_url:
            result.errors.append("OIDC requires an issuer_url")
            result.checks.append({"check": "issuer_required_oidc", "status": "FAIL",
                                  "message": "Issuer URL required for OIDC"})

        # 4. Scopes check
        if "openid" not in config.scopes and config.protocol == "OIDC":
            result.warnings.append("OIDC typically requires 'openid' scope")
            result.checks.append({"check": "oidc_openid_scope", "status": "WARN",
                                  "message": "'openid' scope recommended for OIDC"})

        # 5. Attribute mapping check
        if "email" not in config.attribute_mappings:
            result.warnings.append("No email attribute mapping configured")
            result.checks.append({"check": "email_mapping", "status": "WARN",
                                  "message": "Email mapping recommended"})

        result.valid = len(result.errors) == 0
        self._validations[tenant_id] = result
        self._audit("CONFIGURATION_VALIDATED", tenant_id, {
            "valid": result.valid,
            "errors": len(result.errors),
            "warnings": len(result.warnings),
        })
        return result

    # ── Step 5: Connection Test ──

    def test_connection(self, tenant_id: str) -> ConnectionTestResult:
        """Test the SSO connection to the configured IdP.

        In production, this performs actual OIDC discovery and token
        exchange. In the stub, it validates the configuration is
        internally consistent.
        """
        config = self._require_wizard(tenant_id)
        self._advance_step(config, WizardStep.CONNECTION_TEST, WizardStep.ACTIVATION)

        test = ConnectionTestResult()

        # 1. Check connection prerequisites
        if not config.issuer_url:
            test.errors.append("No issuer URL configured")
        if not config.client_id:
            test.errors.append("No client ID configured")
        if not config.client_secret:
            test.errors.append("No client secret configured")

        test.connection_ok = len(test.errors) == 0

        # 2. Simulate OIDC discovery (stub)
        if config.protocol == "OIDC" and config.issuer_url:
            # Check if .well-known/openid-configuration would be reachable
            if config.issuer_url.startswith("https://"):
                test.metadata_resolved = True

        # 3. Endpoint reachability (stub)
        endpoint_count = sum(1 for f in ["authorization_endpoint", "token_endpoint"]
                             if getattr(config, f, ""))
        test.endpoints_reachable = endpoint_count >= 2

        # 4. Token exchange simulation (stub — always passes if configured)
        test.token_exchange_ok = test.connection_ok and test.endpoints_reachable

        # 5. User resolution (stub)
        test.user_resolution_ok = bool(config.attribute_mappings)

        # Determine overall result
        if test.connection_ok and test.metadata_resolved and test.endpoints_reachable:
            test.result = TestResult.PASS
        elif test.connection_ok:
            test.result = TestResult.WARN
            test.warnings.append("Some endpoints could not be verified")
        else:
            test.result = TestResult.FAIL

        self._tests[tenant_id] = test
        self._audit("CONNECTION_TESTED", tenant_id, {
            "result": test.result.value,
            "connection_ok": test.connection_ok,
        })
        return test

    # ── Step 6: Activation ──

    def activate_sso(self, tenant_id: str) -> SSOConfiguration:
        """Activate SSO for the tenant.

        Registers the provider with IdentityService and enables
        federated authentication for the tenant.
        """
        config = self._require_wizard(tenant_id)
        self._advance_step(config, WizardStep.ACTIVATION, WizardStep.COMPLETE)

        if tenant_id not in self._validations:
            raise SSOWizardError("Configuration must be validated before activation")
        validation = self._validations[tenant_id]
        if not validation.valid:
            raise ConfigurationValidationError(
                "Cannot activate with validation errors: " + "; ".join(validation.errors)
            )

        # Register with IdentityService
        try:
            provider_result = self._identity.register_provider(
                tenant_id=tenant_id,
                name=config.provider_name,
                protocol=config.protocol,
                issuer_url=config.issuer_url,
                client_id=config.client_id,
                authorization_endpoint=config.authorization_endpoint,
                token_endpoint=config.token_endpoint,
                userinfo_endpoint=config.userinfo_endpoint,
                jwks_uri=config.jwks_uri,
                scopes=config.scopes,
                attribute_mappings=config.attribute_mappings,
            )
            config.provider_id = provider_result.get("provider_id", "")

            # Activate the provider
            if config.provider_id:
                self._identity.activate_provider(config.provider_id)
        except Exception as exc:
            config.status = WizardStatus.FAILED
            self._audit("SSO_ACTIVATION_FAILED", tenant_id, {"error": str(exc)})
            raise SSOWizardError(f"SSO activation failed: {exc}") from exc

        config.status = WizardStatus.COMPLETED
        config.current_step = WizardStep.COMPLETE
        config.updated_at = datetime.now(timezone.utc).isoformat()

        self._audit("SSO_ACTIVATED", tenant_id, {
            "provider_id": config.provider_id,
            "protocol": config.protocol,
            "provider_name": config.provider_name,
        })
        return config

    # ── Status & Monitoring ──

    def get_sso_status(self, tenant_id: str) -> SSOHealthStatus:
        """Get current SSO health status for a tenant."""
        config = self._configs.get(tenant_id)
        status = SSOHealthStatus(tenant_id=tenant_id)

        if config is None:
            status.warnings.append("No SSO configuration found")
            return status

        status.provider_name = config.provider_name
        status.protocol = config.protocol
        status.active = (config.status == WizardStatus.COMPLETED)

        # Last test result
        test = self._tests.get(tenant_id)
        if test:
            status.last_test_result = test.result
            status.last_tested_at = test.performed_at

        # Check for certificate expiry warning (stub)
        if config.status == WizardStatus.COMPLETED:
            # In production, extract cert from JWKS and check expiry
            status.certificate_expiry_days = 90  # Stub: assume 90 days

        # Warnings
        if config.status == WizardStatus.IN_PROGRESS:
            status.warnings.append(
                f"SSO setup incomplete. Current step: {config.current_step.value}"
            )
        if config.status == WizardStatus.FAILED:
            status.warnings.append("SSO setup failed. Restart wizard to reconfigure.")

        status.checked_at = datetime.now(timezone.utc).isoformat()
        return status

    def rotate_certificate(self, tenant_id: str, new_client_secret: str) -> dict:
        """Rotate the client secret (certificate rotation).

        In production, this updates the secret in IdentityService
        and triggers a sync.
        """
        config = self._configs.get(tenant_id)
        if config is None:
            raise SSOWizardError(f"No SSO configuration for tenant {tenant_id}")

        new_hash = hashlib.sha256(new_client_secret.encode()).hexdigest()
        old_hash = config.client_secret
        config.client_secret = new_hash
        config.updated_at = datetime.now(timezone.utc).isoformat()

        self._audit("CERTIFICATE_ROTATED", tenant_id, {
            "provider_id": config.provider_id,
            "old_hash": old_hash[:8],
            "new_hash": new_hash[:8],
        })

        return {
            "rotated": True,
            "provider_id": config.provider_id,
            "rotated_at": config.updated_at,
        }

    def deactivate_sso(self, tenant_id: str) -> dict:
        """Deactivate SSO for a tenant (fall back to local auth)."""
        config = self._configs.get(tenant_id)
        if config is None:
            raise SSOWizardError(f"No SSO configuration for tenant {tenant_id}")

        if config.provider_id:
            try:
                self._identity.deactivate_provider(config.provider_id)
            except Exception as exc:
                raise SSOWizardError(f"Failed to deactivate SSO: {exc}") from exc

        config.status = WizardStatus.FAILED
        self._audit("SSO_DEACTIVATED", tenant_id, {
            "provider_id": config.provider_id,
        })
        return {"deactivated": True, "tenant_id": tenant_id}

    # ── Audit ──

    def _audit(self, event_type: str, tenant_id: str, detail: dict) -> SSOWizardAuditEvent:
        """Record an append-only audit event with SHA-256 chain."""
        previous_hash = ""
        if self._audit_events:
            previous_hash = self._audit_events[-1].compute_hash()

        event = SSOWizardAuditEvent(
            tenant_id=tenant_id,
            event_type=event_type,
            detail=detail,
            previous_hash=previous_hash,
        )
        self._audit_events.append(event)
        return event

    def get_audit_trail(self, tenant_id: str = "") -> list[dict]:
        """Get SSO wizard audit trail, optionally filtered by tenant."""
        events = self._audit_events
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        return [e.to_dict() for e in events]

    def verify_audit_chain(self, tenant_id: str = "") -> bool:
        """Verify SHA-256 audit chain integrity."""
        events = self._audit_events
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        for i in range(1, len(events)):
            expected = events[i - 1].compute_hash()
            if events[i].previous_hash != expected:
                return False
        return True

    # ── Internal Helpers ──

    def _require_wizard(self, tenant_id: str) -> SSOConfiguration:
        """Get the active wizard configuration or raise."""
        config = self._configs.get(tenant_id)
        if config is None:
            raise SSOWizardError(
                f"No SSO wizard session for tenant {tenant_id}. Call start_wizard() first."
            )
        if config.status != WizardStatus.IN_PROGRESS:
            raise WizardStateError(
                f"Wizard is not in progress (status: {config.status.value}). "
                f"Start a new wizard with start_wizard()."
            )
        return config

    def _advance_step(
        self, config: SSOConfiguration,
        current: WizardStep, target: WizardStep,
    ) -> None:
        """Validate and advance the wizard step."""
        if config.current_step != current:
            allowed = self.VALID_STEP_TRANSITIONS.get(config.current_step, set())
            raise WizardStateError(
                f"Cannot go from {config.current_step.value} to {target.value}. "
                f"Current step: {config.current_step.value}. "
                f"Allowed next steps: {[s.value for s in allowed]}"
            )

        allowed_targets = self.VALID_STEP_TRANSITIONS.get(current, set())
        if target not in allowed_targets:
            raise WizardStateError(
                f"Cannot transition from {current.value} to {target.value}. "
                f"Allowed: {[s.value for s in allowed_targets]}"
            )

        config.current_step = target
        config.updated_at = datetime.now(timezone.utc).isoformat()

"""Test Suite — BL-006 SSO Self-Service Wizard.

Tests for: wizard lifecycle, provider templates, step validation,
connection testing, SSO activation, status monitoring, audit chain.
"""

import pytest

from synthera.enterprise.rbac import RBACEngine
from synthera.enterprise.tenant import TenantService
from synthera.enterprise.identity.identity_service import IdentityService
from synthera.enterprise.sso_wizard import (
    SSOWizardService,
    SSOConfiguration,
    WizardStep,
    WizardStatus,
    ProviderTemplate,
    PROVIDER_TEMPLATES,
    SSOWizardError,
    WizardStateError,
    ConfigurationValidationError,
)


# ═══════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════

@pytest.fixture
def tenant_service():
    svc = TenantService()
    svc.create("Test Corp", "Test Corp", contact_email="admin@test.com")
    return svc


@pytest.fixture
def rbac():
    return RBACEngine()


@pytest.fixture
def identity_service(tenant_service, rbac):
    return IdentityService(rbac=rbac, tenant_service=tenant_service)


@pytest.fixture
def wizard(identity_service):
    return SSOWizardService(identity_service=identity_service)


@pytest.fixture
def tenant_id(tenant_service):
    return tenant_service.list_all()[0].tenant_id


@pytest.fixture
def started_wizard(wizard, tenant_id):
    """Fixture: wizard started for a tenant."""
    config = wizard.start_wizard(tenant_id)
    return wizard, tenant_id, config


# ═══════════════════════════════════════════════════════════════
# Provider Templates Tests
# ═══════════════════════════════════════════════════════════════

class TestProviderTemplates:
    """Test pre-built IdP templates."""

    def test_all_templates_exist(self):
        """All ProviderTemplate values have templates."""
        for pt in ProviderTemplate:
            assert pt in PROVIDER_TEMPLATES, f"Missing template for {pt}"

    def test_template_has_required_fields(self):
        """Every template specifies required fields."""
        for pt, tpl in PROVIDER_TEMPLATES.items():
            assert len(tpl.required_fields) >= 1, f"{pt.value} has no required fields"
            assert len(tpl.display_name) > 0, f"{pt.value} has no display name"
            assert len(tpl.setup_instructions) > 0 or pt == ProviderTemplate.CUSTOM, \
                f"{pt.value} has no setup instructions"

    def test_okta_template(self):
        """Okta template has correct defaults."""
        okta = PROVIDER_TEMPLATES[ProviderTemplate.OKTA]
        assert okta.protocol == "OIDC"
        assert "client_id" in okta.required_fields
        assert "client_secret" in okta.required_fields
        assert "issuer_url" in okta.required_fields
        assert len(okta.default_endpoints) >= 4

    def test_azure_ad_template(self):
        """Azure AD template has correct defaults."""
        azure = PROVIDER_TEMPLATES[ProviderTemplate.AZURE_AD]
        assert azure.protocol == "OIDC"
        assert "login.microsoftonline.com" in azure.default_endpoints["issuer_url"]

    def test_google_workspace_template(self):
        """Google Workspace uses OIDC with Google endpoints."""
        google = PROVIDER_TEMPLATES[ProviderTemplate.GOOGLE_WORKSPACE]
        assert google.protocol == "OIDC"
        assert "accounts.google.com" in google.default_endpoints["issuer_url"]

    def test_custom_template_flexible(self):
        """Custom template allows any OIDC or SAML provider."""
        custom = PROVIDER_TEMPLATES[ProviderTemplate.CUSTOM]
        assert custom.default_endpoints == {}
        assert len(custom.setup_instructions) > 0

    def test_template_to_dict(self):
        """Template serializes to dict correctly."""
        d = PROVIDER_TEMPLATES[ProviderTemplate.OKTA].to_dict()
        assert d["provider"] == "OKTA"
        assert d["protocol"] == "OIDC"
        assert "required_fields" in d
        assert "setup_instructions" in d


# ═══════════════════════════════════════════════════════════════
# Wizard Lifecycle Tests
# ═══════════════════════════════════════════════════════════════

class TestWizardLifecycle:
    """Test wizard start, resume, abandon."""

    def test_start_wizard(self, wizard, tenant_id):
        """Start creates a new wizard session."""
        config = wizard.start_wizard(tenant_id)
        assert config.tenant_id == tenant_id
        assert config.current_step == WizardStep.PROVIDER_SELECTION
        assert config.status == WizardStatus.IN_PROGRESS
        assert config.provider_template == ProviderTemplate.CUSTOM
        assert config.config_id != ""

    def test_cannot_start_duplicate(self, wizard, tenant_id):
        """Cannot start two wizards for same tenant."""
        wizard.start_wizard(tenant_id)
        with pytest.raises(SSOWizardError, match="already in progress"):
            wizard.start_wizard(tenant_id)

    def test_start_after_abandon(self, wizard, tenant_id):
        """Can start new wizard after abandoning."""
        wizard.start_wizard(tenant_id)
        wizard.abandon_wizard(tenant_id)
        config = wizard.start_wizard(tenant_id)  # Should succeed
        assert config.status == WizardStatus.IN_PROGRESS

    def test_resume_wizard(self, started_wizard):
        """Resume retrieves existing session."""
        wizard, tid, config = started_wizard
        resumed = wizard.resume_wizard(tid)
        assert resumed.config_id == config.config_id
        assert resumed.current_step == WizardStep.PROVIDER_SELECTION

    def test_resume_nonexistent(self, wizard, tenant_id):
        """Resume nonexistent wizard fails."""
        with pytest.raises(SSOWizardError, match="No wizard session"):
            wizard.resume_wizard(tenant_id)

    def test_abandon_wizard(self, started_wizard):
        """Abandon marks wizard as abandoned."""
        wizard, tid, _ = started_wizard
        wizard.abandon_wizard(tid)
        config = wizard.get_wizard_state(tid)
        assert config.status == WizardStatus.ABANDONED

    def test_tenant_id_required(self, wizard):
        """Start requires tenant_id."""
        with pytest.raises(SSOWizardError, match="tenant_id"):
            wizard.start_wizard("")

    def test_cannot_resume_completed(self, wizard, tenant_id):
        """Cannot resume a completed wizard."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(tenant_id, issuer_url="https://okta.example.com",
                              client_id="abc", client_secret="xyz")
        wizard.configure_attribute_mapping(tenant_id, {"email": "email", "groups": "groups"})
        wizard.validate_configuration(tenant_id)
        wizard.test_connection(tenant_id)
        wizard.activate_sso(tenant_id)

        with pytest.raises(SSOWizardError, match="Cannot resume"):
            wizard.resume_wizard(tenant_id)


# ═══════════════════════════════════════════════════════════════
# Step 1: Provider Selection Tests
# ═══════════════════════════════════════════════════════════════

class TestProviderSelection:
    """Test provider selection step."""

    def test_select_okta(self, started_wizard):
        """Select Okta as provider."""
        wizard, tid, _ = started_wizard
        config = wizard.select_provider(tid, "OKTA")
        assert config.provider_template == ProviderTemplate.OKTA
        assert config.current_step == WizardStep.METADATA_ENTRY
        assert config.protocol == "OIDC"
        assert "issuer_url" in dir(config)
        assert "okta" in config.issuer_url.lower()

    def test_select_azure_ad(self, started_wizard):
        """Select Azure AD as provider."""
        wizard, tid, _ = started_wizard
        config = wizard.select_provider(tid, "AZURE_AD")
        assert config.provider_template == ProviderTemplate.AZURE_AD
        assert "microsoftonline" in config.issuer_url

    def test_select_custom(self, started_wizard):
        """Select custom provider."""
        wizard, tid, _ = started_wizard
        config = wizard.select_provider(tid, "CUSTOM")
        assert config.provider_template == ProviderTemplate.CUSTOM

    def test_select_unknown_provider(self, started_wizard):
        """Unknown provider raises error."""
        wizard, tid, _ = started_wizard
        with pytest.raises(SSOWizardError, match="Unknown provider"):
            wizard.select_provider(tid, "UNKNOWN_PROVIDER")

    def test_select_invalid_protocol(self, started_wizard):
        """Invalid protocol raises error."""
        wizard, tid, _ = started_wizard
        with pytest.raises(SSOWizardError, match="Unsupported protocol"):
            wizard.select_provider(tid, "OKTA", protocol="KERBEROS")

    def test_list_templates(self, wizard):
        """List all available templates."""
        templates = wizard.list_provider_templates()
        assert len(templates) == len(ProviderTemplate)
        okta = [t for t in templates if t["provider"] == "OKTA"][0]
        assert "setup_instructions" in okta

    def test_select_advances_step(self, started_wizard):
        """Selection advances from PROVIDER_SELECTION to METADATA_ENTRY."""
        wizard, tid, _ = started_wizard
        config = wizard.select_provider(tid, "OKTA")
        assert config.current_step == WizardStep.METADATA_ENTRY

    def test_cannot_select_out_of_order(self, started_wizard):
        """Cannot skip to selection from metadata step."""
        wizard, tid, _ = started_wizard
        wizard.select_provider(tid, "OKTA")
        # Now at METADATA_ENTRY — cannot select provider again
        with pytest.raises(WizardStateError):
            wizard.select_provider(tid, "AZURE_AD")

    def test_list_all_providers(self, wizard):
        """All 7 providers are listable."""
        templates = wizard.list_provider_templates()
        names = [t["display_name"] for t in templates]
        assert "Okta" in names
        assert "Microsoft Entra ID (Azure AD)" in names
        assert "Ping Identity (PingOne)" in names
        assert "Google Workspace" in names


# ═══════════════════════════════════════════════════════════════
# Step 2: Metadata Entry Tests
# ═══════════════════════════════════════════════════════════════

class TestMetadataEntry:
    """Test metadata entry step."""

    @pytest.fixture
    def metadata_wizard(self, started_wizard):
        """Wizard advanced to metadata entry step."""
        wizard, tid, _ = started_wizard
        wizard.select_provider(tid, "OKTA")
        return wizard, tid

    def test_enter_metadata(self, metadata_wizard):
        """Enter IdP metadata details."""
        wizard, tid = metadata_wizard
        config = wizard.enter_metadata(
            tid,
            issuer_url="https://dev-123456.okta.com/oauth2/default",
            client_id="0oabc123",
            client_secret="super-secret-key",
        )
        assert config.issuer_url == "https://dev-123456.okta.com/oauth2/default"
        assert config.client_id == "0oabc123"
        assert config.client_secret != "super-secret-key"  # Hashed
        assert config.current_step == WizardStep.ATTRIBUTE_MAPPING

    def test_metadata_overrides_template_defaults(self, metadata_wizard):
        """Metadata overrides template pre-filled values."""
        wizard, tid = metadata_wizard
        config = wizard.enter_metadata(
            tid,
            issuer_url="https://custom.okta.com/oauth2/v1",
            authorization_endpoint="https://custom.okta.com/oauth2/v1/authorize",
        )
        assert config.issuer_url == "https://custom.okta.com/oauth2/v1"
        assert "custom.okta.com" in config.authorization_endpoint

    def test_metadata_partial_update(self, metadata_wizard):
        """Only provided fields are updated."""
        wizard, tid = metadata_wizard
        config = wizard.enter_metadata(
            tid,
            client_id="my-client-id",
        )
        assert config.client_id == "my-client-id"
        # Template defaults still present
        assert len(config.issuer_url) > 0

    def test_cannot_enter_metadata_before_selection(self, started_wizard):
        """Cannot enter metadata before provider selection."""
        wizard, tid, _ = started_wizard
        with pytest.raises(WizardStateError):
            wizard.enter_metadata(tid, issuer_url="https://example.com")

    def test_enter_metadata_with_scopes(self, metadata_wizard):
        """Custom scopes can be specified."""
        wizard, tid = metadata_wizard
        config = wizard.enter_metadata(
            tid,
            client_id="abc",
            client_secret="xyz",
            scopes=["openid", "profile", "email", "groups"],
        )
        assert "groups" in config.scopes


# ═══════════════════════════════════════════════════════════════
# Step 3: Attribute Mapping Tests
# ═══════════════════════════════════════════════════════════════

class TestAttributeMapping:
    """Test attribute mapping step."""

    @pytest.fixture
    def mapping_wizard(self, wizard, tenant_id):
        """Wizard advanced to attribute mapping step."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://dev.okta.com",
            client_id="abc",
            client_secret="xyz",
        )
        return wizard, tenant_id

    def test_configure_mapping(self, mapping_wizard):
        """Configure custom attribute mappings."""
        wizard, tid = mapping_wizard
        mappings = {
            "email": "email",
            "name": "display_name",
            "groups": "groups",
            "app_roles": "roles",
        }
        config = wizard.configure_attribute_mapping(tid, mappings)
        assert config.attribute_mappings == mappings
        assert config.current_step == WizardStep.VALIDATION

    def test_unknown_attribute_rejected(self, mapping_wizard):
        """Unknown Synthera attribute raises error."""
        wizard, tid = mapping_wizard
        with pytest.raises(ConfigurationValidationError, match="Unknown Synthera attribute"):
            wizard.configure_attribute_mapping(tid, {"email": "nonexistent_attr"})

    def test_custom_prefixed_attributes_allowed(self, mapping_wizard):
        """Custom: prefixed attributes are valid."""
        wizard, tid = mapping_wizard
        config = wizard.configure_attribute_mapping(tid, {
            "email": "email",
            "dept": "custom:department",
        })
        assert config.attribute_mappings["dept"] == "custom:department"

    def test_mapping_advances_to_validation(self, mapping_wizard):
        """Attribute mapping advances to validation step."""
        wizard, tid = mapping_wizard
        config = wizard.configure_attribute_mapping(tid, {"email": "email"})
        assert config.current_step == WizardStep.VALIDATION


# ═══════════════════════════════════════════════════════════════
# Step 4: Validation Tests
# ═══════════════════════════════════════════════════════════════

class TestValidation:
    """Test configuration validation."""

    @pytest.fixture
    def validation_wizard(self, wizard, tenant_id):
        """Wizard advanced to validation step."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://dev-123456.okta.com/oauth2/default",
            client_id="0oabc123",
            client_secret="super-secret",
            authorization_endpoint="https://dev-123456.okta.com/oauth2/default/v1/authorize",
            token_endpoint="https://dev-123456.okta.com/oauth2/default/v1/token",
        )
        wizard.configure_attribute_mapping(tenant_id, {
            "email": "email",
            "groups": "groups",
        })
        return wizard, tenant_id

    def test_validate_valid_config(self, validation_wizard):
        """Valid configuration passes validation."""
        wizard, tid = validation_wizard
        result = wizard.validate_configuration(tid)
        assert result.valid is True
        assert len(result.errors) == 0

    def test_validate_missing_required_field(self, wizard, tenant_id):
        """Missing required fields fail validation."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        # Don't enter client_id
        wizard.enter_metadata(tenant_id, issuer_url="https://okta.example.com")
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})

        result = wizard.validate_configuration(tenant_id)
        assert result.valid is False
        assert any("client_id" in e.lower() for e in result.errors)

    def test_validate_invalid_url_format(self, wizard, tenant_id):
        """Invalid URLs are caught by validation."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="not-a-url",
            client_id="abc",
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})

        result = wizard.validate_configuration(tenant_id)
        assert result.valid is False
        assert any("URL" in e for e in result.errors)

    def test_validate_warns_missing_email_mapping(self, wizard, tenant_id):
        """Missing email mapping produces a warning."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://okta.example.com",
            client_id="abc",
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"groups": "groups"})  # No email

        result = wizard.validate_configuration(tenant_id)
        assert result.valid is True  # Still valid — email is a warning
        assert any("email" in w.lower() for w in result.warnings)

    def test_validate_warns_missing_openid_scope(self, wizard, tenant_id):
        """Missing openid scope warns for OIDC."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://okta.example.com",
            client_id="abc",
            client_secret="xyz",
            scopes=["profile", "email"],  # No openid
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})

        result = wizard.validate_configuration(tenant_id)
        assert any("openid" in w.lower() for w in result.warnings)

    def test_validation_checks_are_tracked(self, validation_wizard):
        """Validation produces individual check results."""
        wizard, tid = validation_wizard
        result = wizard.validate_configuration(tid)
        assert len(result.checks) >= 3  # client_id, client_secret, issuer_url

    def test_validation_advances_step(self, validation_wizard):
        """Validation advances to connection test."""
        wizard, tid = validation_wizard
        config = wizard.validate_configuration(tid)
        state = wizard.get_wizard_state(tid)
        assert state.current_step == WizardStep.CONNECTION_TEST

    def test_validation_result_to_dict(self, validation_wizard):
        """Validation result serializes."""
        wizard, tid = validation_wizard
        result = wizard.validate_configuration(tid)
        d = result.to_dict()
        assert d["valid"] is True
        assert "errors" in d
        assert "warnings" in d
        assert "checks" in d


# ═══════════════════════════════════════════════════════════════
# Step 5: Connection Test Tests
# ═══════════════════════════════════════════════════════════════

class TestConnectionTest:
    """Test connection testing step."""

    @pytest.fixture
    def test_ready_wizard(self, wizard, tenant_id):
        """Wizard ready for connection testing."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://dev-123456.okta.com/oauth2/default",
            client_id="0oabc123",
            client_secret="super-secret",
            authorization_endpoint="https://dev-123456.okta.com/oauth2/default/v1/authorize",
            token_endpoint="https://dev-123456.okta.com/oauth2/default/v1/token",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        wizard.validate_configuration(tenant_id)
        return wizard, tenant_id

    def test_connection_test_passes(self, test_ready_wizard):
        """Valid configuration passes connection test."""
        wizard, tid = test_ready_wizard
        result = wizard.test_connection(tid)
        assert result.result.value == "PASS"
        assert result.connection_ok is True
        assert result.metadata_resolved is True

    def test_connection_test_without_validation(self, wizard, tenant_id):
        """Cannot test before validation."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://okta.example.com",
            client_id="abc",
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        # Skipped validation

        with pytest.raises(WizardStateError):
            wizard.test_connection(tenant_id)

    def test_connection_test_result_to_dict(self, test_ready_wizard):
        """Test result serializes."""
        wizard, tid = test_ready_wizard
        result = wizard.test_connection(tid)
        d = result.to_dict()
        assert d["result"] == "PASS"
        assert "connection_ok" in d
        assert "test_id" in d

    def test_connection_test_advances_to_activation(self, test_ready_wizard):
        """Test advances to activation step."""
        wizard, tid = test_ready_wizard
        wizard.test_connection(tid)
        state = wizard.get_wizard_state(tid)
        assert state.current_step == WizardStep.ACTIVATION


# ═══════════════════════════════════════════════════════════════
# Step 6: Activation Tests
# ═══════════════════════════════════════════════════════════════

class TestActivation:
    """Test SSO activation step."""

    @pytest.fixture
    def activation_ready_wizard(self, wizard, tenant_id):
        """Full wizard through connection test."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://dev-123456.okta.com/oauth2/default",
            client_id="0oabc123",
            client_secret="super-secret",
            authorization_endpoint="https://dev-123456.okta.com/oauth2/default/v1/authorize",
            token_endpoint="https://dev-123456.okta.com/oauth2/default/v1/token",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        wizard.validate_configuration(tenant_id)
        wizard.test_connection(tenant_id)
        return wizard, tenant_id

    def test_activate_sso(self, activation_ready_wizard):
        """Activate SSO for the tenant."""
        wizard, tid = activation_ready_wizard
        config = wizard.activate_sso(tid)
        assert config.status == WizardStatus.COMPLETED
        assert config.current_step == WizardStep.COMPLETE
        assert config.provider_id != ""

    def test_activate_without_validation(self, wizard, tenant_id):
        """Cannot activate without validation."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://okta.example.com",
            client_id="abc",
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        # Skip validation and test

        with pytest.raises(WizardStateError):
            wizard.activate_sso(tenant_id)

    def test_activate_with_validation_errors(self, wizard, tenant_id):
        """Cannot activate with validation errors."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="not-a-url",
            # Missing client_id
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        wizard.validate_configuration(tenant_id)
        wizard.test_connection(tenant_id)

        with pytest.raises(SSOWizardError, match="Cannot activate"):
            wizard.activate_sso(tenant_id)

    def test_activation_registers_with_identity_service(self, activation_ready_wizard, identity_service):
        """Activation registers provider with IdentityService."""
        wizard, tid = activation_ready_wizard
        config = wizard.activate_sso(tid)

        # Verify provider is registered
        providers = identity_service.get_providers(tid)
        assert len(providers) >= 1
        assert any(p["provider_id"] == config.provider_id for p in providers)


# ═══════════════════════════════════════════════════════════════
# Full Flow Tests
# ═══════════════════════════════════════════════════════════════

class TestFullSSOFlow:
    """End-to-end SSO setup flow."""

    def test_full_okta_flow(self, wizard, tenant_id):
        """Complete Okta SSO setup from start to finish."""
        # Step 1: Provider selection
        wizard.start_wizard(tenant_id)
        config = wizard.select_provider(tenant_id, "OKTA")
        assert config.current_step == WizardStep.METADATA_ENTRY

        # Step 2: Metadata
        config = wizard.enter_metadata(
            tenant_id,
            issuer_url="https://dev-123456.okta.com/oauth2/default",
            client_id="0oabc123def456",
            client_secret="a-very-long-client-secret-from-okta",
            authorization_endpoint="https://dev-123456.okta.com/oauth2/default/v1/authorize",
            token_endpoint="https://dev-123456.okta.com/oauth2/default/v1/token",
            userinfo_endpoint="https://dev-123456.okta.com/oauth2/default/v1/userinfo",
            jwks_uri="https://dev-123456.okta.com/oauth2/default/v1/keys",
        )
        assert config.current_step == WizardStep.ATTRIBUTE_MAPPING

        # Step 3: Attribute mapping
        config = wizard.configure_attribute_mapping(tenant_id, {
            "email": "email",
            "name": "display_name",
            "groups": "groups",
            "appuser_roles": "roles",
        })
        assert config.current_step == WizardStep.VALIDATION

        # Step 4: Validation
        result = wizard.validate_configuration(tenant_id)
        assert result.valid is True
        assert config.current_step == WizardStep.CONNECTION_TEST

        # Step 5: Connection test
        test = wizard.test_connection(tenant_id)
        assert test.result.value == "PASS"
        assert config.current_step == WizardStep.ACTIVATION

        # Step 6: Activation
        config = wizard.activate_sso(tenant_id)
        assert config.status == WizardStatus.COMPLETED
        assert config.provider_id != ""

    def test_full_azure_ad_flow(self, wizard, tenant_id):
        """Complete Azure AD SSO setup."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "AZURE_AD")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://login.microsoftonline.com/abc-def-123/v2.0",
            client_id="azure-app-client-id",
            client_secret="azure-client-secret",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email", "groups": "groups"})
        result = wizard.validate_configuration(tenant_id)
        assert result.valid is True
        test = wizard.test_connection(tenant_id)
        assert test.result.value in ("PASS", "WARN")
        config = wizard.activate_sso(tenant_id)
        assert config.status == WizardStatus.COMPLETED

    def test_full_custom_flow(self, wizard, tenant_id):
        """Complete custom IdP setup."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "CUSTOM")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://sso.mycompany.com",
            client_id="custom-client",
            client_secret="custom-secret",
        )
        wizard.configure_attribute_mapping(tenant_id, {
            "mail": "email",
            "displayName": "display_name",
            "memberOf": "groups",
        })
        result = wizard.validate_configuration(tenant_id)
        assert result.valid is True
        wizard.test_connection(tenant_id)
        config = wizard.activate_sso(tenant_id)
        assert config.status == WizardStatus.COMPLETED


# ═══════════════════════════════════════════════════════════════
# Status & Monitoring Tests
# ═══════════════════════════════════════════════════════════════

class TestSSOStatus:
    """Test SSO status and monitoring."""

    def test_status_no_config(self, wizard, tenant_id):
        """Status for tenant with no config."""
        status = wizard.get_sso_status(tenant_id)
        assert status.active is False
        assert len(status.warnings) >= 1

    def test_status_in_progress(self, started_wizard):
        """Status during wizard."""
        wizard, tid, _ = started_wizard
        status = wizard.get_sso_status(tid)
        assert status.active is False
        assert any("incomplete" in w.lower() for w in status.warnings)

    def test_status_active(self, wizard, tenant_id):
        """Status after activation."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://okta.example.com",
            client_id="abc",
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        wizard.validate_configuration(tenant_id)
        wizard.test_connection(tenant_id)
        wizard.activate_sso(tenant_id)

        status = wizard.get_sso_status(tenant_id)
        assert status.active is True
        assert status.provider_name == "Okta"
        assert status.protocol == "OIDC"

    def test_status_to_dict(self, wizard, tenant_id):
        """Status serializes correctly."""
        status = wizard.get_sso_status(tenant_id)
        d = status.to_dict()
        assert d["tenant_id"] == tenant_id
        assert "active" in d
        assert "warnings" in d
        assert "checked_at" in d


# ═══════════════════════════════════════════════════════════════
# Deactivation & Certificate Rotation Tests
# ═══════════════════════════════════════════════════════════════

class TestDeactivateAndRotate:
    """Test SSO deactivation and certificate rotation."""

    @pytest.fixture
    def active_sso(self, wizard, tenant_id):
        """Wizard with activated SSO."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://okta.example.com",
            client_id="abc",
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        wizard.validate_configuration(tenant_id)
        wizard.test_connection(tenant_id)
        wizard.activate_sso(tenant_id)
        return wizard, tenant_id

    def test_deactivate_sso(self, active_sso):
        """Deactivate SSO for a tenant."""
        wizard, tid = active_sso
        result = wizard.deactivate_sso(tid)
        assert result["deactivated"] is True

        status = wizard.get_sso_status(tid)
        assert status.active is False

    def test_deactivate_nonexistent(self, wizard, tenant_id):
        """Deactivate nonexistent config raises."""
        with pytest.raises(SSOWizardError, match="No SSO configuration"):
            wizard.deactivate_sso(tenant_id)

    def test_rotate_certificate(self, active_sso):
        """Rotate client secret."""
        wizard, tid = active_sso
        result = wizard.rotate_certificate(tid, "new-super-secret")
        assert result["rotated"] is True
        assert result["provider_id"] != ""

    def test_rotate_certificate_nonexistent(self, wizard, tenant_id):
        """Rotate on nonexistent config raises."""
        with pytest.raises(SSOWizardError, match="No SSO configuration"):
            wizard.rotate_certificate(tenant_id, "new-secret")


# ═══════════════════════════════════════════════════════════════
# Audit Tests
# ═══════════════════════════════════════════════════════════════

class TestSSOWizardAudit:
    """Test audit trail for SSO wizard."""

    def test_audit_events_recorded(self, wizard, tenant_id):
        """Every operation produces audit events."""
        wizard.start_wizard(tenant_id)
        trail = wizard.get_audit_trail(tenant_id)
        assert len(trail) >= 1
        assert trail[0]["event_type"] == "WIZARD_STARTED"

    def test_full_flow_audit_trail(self, wizard, tenant_id):
        """Full flow produces complete audit trail."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://okta.example.com",
            client_id="abc",
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        wizard.validate_configuration(tenant_id)
        wizard.test_connection(tenant_id)
        wizard.activate_sso(tenant_id)

        trail = wizard.get_audit_trail(tenant_id)
        event_types = [e["event_type"] for e in trail]
        assert "WIZARD_STARTED" in event_types
        assert "PROVIDER_SELECTED" in event_types
        assert "METADATA_ENTERED" in event_types
        assert "ATTRIBUTE_MAPPING_CONFIGURED" in event_types
        assert "CONFIGURATION_VALIDATED" in event_types
        assert "CONNECTION_TESTED" in event_types
        assert "SSO_ACTIVATED" in event_types
        assert len(trail) >= 7

    def test_audit_chain_integrity(self, wizard, tenant_id):
        """SHA-256 audit chain remains intact."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://okta.example.com",
            client_id="abc",
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        wizard.validate_configuration(tenant_id)
        wizard.test_connection(tenant_id)
        wizard.activate_sso(tenant_id)

        assert wizard.verify_audit_chain(tenant_id) is True

    def test_audit_filtered_by_tenant(self, wizard):
        """Audit trail is tenant-filterable."""
        wizard.start_wizard("t1")
        wizard.start_wizard("t2")

        t1_trail = wizard.get_audit_trail("t1")
        t2_trail = wizard.get_audit_trail("t2")
        assert all(e["tenant_id"] == "t1" for e in t1_trail)
        assert all(e["tenant_id"] == "t2" for e in t2_trail)


# ═══════════════════════════════════════════════════════════════
# Multi-Tenant Isolation Tests
# ═══════════════════════════════════════════════════════════════

class TestSSOWizardTenantIsolation:
    """Test tenant isolation for SSO wizard."""

    def test_separate_wizard_sessions(self, wizard, tenant_service):
        """Wizards for different tenants are isolated."""
        t1 = tenant_service.list_all()[0].tenant_id
        ts2 = TenantService()
        ts2.create("Second Corp", "Second Corp")
        t2 = ts2.list_all()[0].tenant_id

        wizard.start_wizard(t1)
        wizard.start_wizard(t2)

        assert wizard.get_wizard_state(t1).tenant_id == t1
        assert wizard.get_wizard_state(t2).tenant_id == t2
        assert wizard.get_wizard_state(t1).config_id != wizard.get_wizard_state(t2).config_id

    def test_audit_isolation(self, wizard, tenant_service):
        """Audit trails are tenant-isolated."""
        t1 = tenant_service.list_all()[0].tenant_id
        ts2 = TenantService()
        ts2.create("Second Corp", "Second Corp")
        t2 = ts2.list_all()[0].tenant_id

        wizard.start_wizard(t1)
        wizard.select_provider(t1, "OKTA")
        wizard.start_wizard(t2)
        wizard.select_provider(t2, "AZURE_AD")

        t1_trail = wizard.get_audit_trail(t1)
        t2_trail = wizard.get_audit_trail(t2)
        # Each tenant only sees their own events
        t1_tenants = set(e["tenant_id"] for e in t1_trail)
        t2_tenants = set(e["tenant_id"] for e in t2_trail)
        assert t1_tenants == {"t1"} or t1_tenants == {t1}
        assert t2_tenants == {"t2"} or t2_tenants == {t2}


# ═══════════════════════════════════════════════════════════════
# Regression Tests
# ═══════════════════════════════════════════════════════════════

class TestSSOWizardRegression:
    """Verify existing systems unaffected."""

    def test_billing_still_works(self, wizard, tenant_id):
        """SSO wizard doesn't affect billing."""
        from synthera.enterprise.billing import BillingService, BillingPlan
        from synthera.enterprise.metering import UsageMeteringService

        metering = UsageMeteringService()
        billing = BillingService(metering_service=metering)
        billing.create_customer(tenant_id, "test@test.com")
        sub = billing.create_subscription(tenant_id, BillingPlan.PROFESSIONAL, trial_days=0)
        assert sub is not None

        # SSO wizard operates independently
        wizard.start_wizard(tenant_id)
        assert wizard.get_wizard_state(tenant_id) is not None

    def test_identity_service_unaffected(self, wizard, tenant_id, identity_service):
        """IdentityService is unaffected by wizard after activation."""
        wizard.start_wizard(tenant_id)
        wizard.select_provider(tenant_id, "OKTA")
        wizard.enter_metadata(
            tenant_id,
            issuer_url="https://okta.example.com",
            client_id="abc",
            client_secret="xyz",
        )
        wizard.configure_attribute_mapping(tenant_id, {"email": "email"})
        wizard.validate_configuration(tenant_id)
        wizard.test_connection(tenant_id)
        wizard.activate_sso(tenant_id)

        # IdentityService should have the provider
        providers = identity_service.get_providers(tenant_id)
        assert len(providers) >= 1

        # Can still deactivate via IdentityService directly
        provider_id = providers[0]["provider_id"]
        identity_service.deactivate_provider(provider_id)

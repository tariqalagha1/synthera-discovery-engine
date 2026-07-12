# Customer Onboarding Guide

## Self-Service Tenant Setup

Synthera supports zero-touch tenant provisioning. A customer administrator can go from contract signature to active platform in under 10 minutes.

### Step 1: Provision Your Tenant

```python
from synthera.enterprise.onboarding import OnboardingService
from synthera.enterprise.tenant import TenantService
from synthera.enterprise.rbac import RBACEngine

tenant_svc = TenantService()
rbac = RBACEngine()
onboarding = OnboardingService(tenant_service=tenant_svc, rbac=rbac)

result = onboarding.onboard(
    organization_name="Your Company",
    organization_email="admin@yourcompany.com",
    admin_name="Jane Admin",
    admin_email="jane@yourcompany.com",
    tier="PROFESSIONAL",
)
print(f"Tenant created: {result.tenant_id}")
print(f"Admin user: {result.admin_user_id}")
```

### Step 2: Configure SSO

Use the self-service SSO wizard:

```python
from synthera.enterprise.sso_wizard import SSOWizardService
from synthera.enterprise.identity import IdentityService

identity_svc = IdentityService(rbac=rbac, tenant_service=tenant_svc)
wizard = SSOWizardService(identity_service=identity_svc)

# Start the wizard for your tenant
wizard.start_wizard(result.tenant_id)

# Select your identity provider
wizard.select_provider(result.tenant_id, "OKTA")  # or AZURE_AD, GOOGLE_WORKSPACE, etc.

# Enter your IdP metadata
wizard.enter_metadata(
    result.tenant_id,
    issuer_url="https://your-company.okta.com/oauth2/default",
    client_id="your-okta-client-id",
    client_secret="your-okta-client-secret",
)

# Map attributes
wizard.configure_attribute_mapping(result.tenant_id, {
    "email": "email",
    "name": "display_name",
    "groups": "groups",
})

# Validate and activate
wizard.validate_configuration(result.tenant_id)
wizard.test_connection(result.tenant_id)
wizard.activate_sso(result.tenant_id)
```

### Step 3: Upload Your Data

```python
from synthera.enterprise.upload import UploadService

upload = UploadService(tenant_id=result.tenant_id)

# Create an upload session
session = upload.create_session("My Compound Library")

# Upload compounds
upload.add_compounds(session.session_id, [
    {"compound_name": "aspirin", "smiles": "CC(=O)Oc1ccccc1C(=O)O"},
    {"compound_name": "metformin", "smiles": "CN(C)C(=N)N=C(N)N"},
])

# Validate and process
validation = upload.validate(session.session_id)
if validation["valid"]:
    upload.process(session.session_id)
```

### Step 4: Run Your First Workflow

```python
result = app.invoke({
    "scientific_state": {
        "normalized_entities": {
            "drug_name": "aspirin",
            "disease_name": "colorectal cancer",
            "drug_id": "DB00945",
            "disease_id": "DOID:9256",
        },
        # ... (initialize all evidence fields as empty lists)
    },
    "control_state": {"workflow_id": "FIRST-WF"},
    "audit_state": {},
    "portfolio_state": {},
    "registry_state": {"repurposing_entries": []},
}, {"configurable": {"thread_id": "first-thread"}})
```

### Step 5: Review and Export

```python
from synthera.enterprise.reports import ReportService, ReportType

reports = ReportService(tenant_id=result.tenant_id)
dossier = reports.generate_report(
    workflow_id="FIRST-WF",
    report_type=ReportType.EXECUTIVE_SUMMARY,
)
pdf_path = reports.export(dossier, format="PDF")
print(f"Report exported: {pdf_path}")
```

## Available Support

- [Troubleshooting Guide](../operations/troubleshooting.md)
- [Operational Runbooks](../operations/README.md)
- [Support Playbooks](../support/README.md)

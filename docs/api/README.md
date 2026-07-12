# API Reference

## Overview

Synthera exposes its capabilities through Python APIs organized into three layers. All APIs are tenant-scoped where applicable.

## State Layer

### WorkflowState

The top-level state container for workflow execution.

```python
from synthera.state.schema import WorkflowState

state = WorkflowState()
state.scientific_state  # ScientificState
state.control_state     # ControlState
state.audit_state       # AuditState
state.portfolio_state   # PortfolioState
state.registry_state    # RegistryState
```

### ScientificState

Contains all evidence from scientific domains.

```python
from synthera.state.schema import ScientificState

sci = ScientificState()
sci.literature_evidence     # list[dict]
sci.traditional_evidence    # list[dict]
sci.rwe_evidence            # list[dict]
sci.serendipity_signals     # list[dict]
sci.candidate_pool          # list[dict]
sci.graph_predictions       # list[dict]
sci.mechanism_dossiers      # list[dict]
sci.molecular_safety_profiles # list[dict]
sci.translational_assessments # list[dict]
sci.negative_evidence       # list[dict]
sci.contradictions          # list[dict]
sci.rankings                # list[dict]
sci.reports                 # list[dict]
```

## Workflow API

```python
from synthera.workflow import build_workflow, create_checkpointer
from langgraph.checkpoint.memory import MemorySaver

# Build the 27-node governed workflow
wf = build_workflow()

# Compile with checkpointer
app = wf.compile(checkpointer=MemorySaver())

# Execute a workflow
result = app.invoke(initial_state, config)
```

## Enterprise APIs

### Tenant Management
```python
from synthera.enterprise.tenant import TenantService, TenantTier

ts = TenantService()
tenant = ts.create("Org Name", "Organization", tier=TenantTier.PROFESSIONAL)
```

### RBAC
```python
from synthera.enterprise.rbac import RBACEngine, Role

rbac = RBACEngine()
rbac.assign_role(user_id, tenant_id, Role.TENANT_ADMIN)
rbac.enforce(user_id, tenant_id, "EXECUTE_WORKFLOW")
```

### Billing
```python
from synthera.enterprise.billing import BillingService, BillingPlan
from synthera.enterprise.metering import UsageMeteringService

metering = UsageMeteringService()
billing = BillingService(metering_service=metering)
billing.create_customer(tenant_id, "billing@company.com")
billing.create_subscription(tenant_id, BillingPlan.PROFESSIONAL, trial_days=0)
billing.generate_invoice(tenant_id)
```

### SSO Federation
```python
from synthera.enterprise.sso_wizard import SSOWizardService
from synthera.enterprise.identity import IdentityService

wizard = SSOWizardService(identity_service=IdentityService(rbac, ts))
wizard.start_wizard(tenant_id)
wizard.select_provider(tenant_id, "OKTA")
wizard.enter_metadata(tenant_id, issuer_url="...", client_id="...", client_secret="...")
wizard.configure_attribute_mapping(tenant_id, {"email": "email", "groups": "groups"})
wizard.validate_configuration(tenant_id)
wizard.test_connection(tenant_id)
wizard.activate_sso(tenant_id)
```

### Reports
```python
from synthera.enterprise.reports import ReportService, ReportType

reports = ReportService(tenant_id=tenant_id)
dossier = reports.generate_report(workflow_id, ReportType.EXECUTIVE_SUMMARY)
pdf_path = reports.export(dossier, format="PDF")
```

### Knowledge Registries
```python
from synthera.enterprise.registries import RegistryService

registry = RegistryService()
registry.ingest_workflow_state(tenant_id, scientific_state, workflow_id)
similar = registry.find_similar(tenant_id, drug_name="aspirin")
report = registry.get_institutional_memory_report(tenant_id)
```

### Operations
```python
from synthera.enterprise.operations import OperationsService

ops = OperationsService()
health = ops.health_assessment()
dashboard = ops.dashboard()
```

### Scoring Policies
```python
from synthera.enterprise.scoring_policies import ScoringPolicyService

scoring = ScoringPolicyService()
scoring.apply_template(tenant_id, "ONCOLOGY")
result = scoring.score_candidate(tenant_id, {"LITERATURE": 0.85, "MECHANISM": 0.70})
```

### Data Retention
```python
from synthera.enterprise.data_retention import DataRetentionService, DataCategory

retention = DataRetentionService()
retention.apply_compliance_template(tenant_id, "HIPAA")
days = retention.get_retention_days(tenant_id, DataCategory.WORKFLOW_RESULTS)
```

### Onboarding
```python
from synthera.enterprise.onboarding import OnboardingService

onboarding = OnboardingService(tenant_service=ts, rbac=rbac)
result = onboarding.onboard(
    organization_name="Company",
    organization_email="admin@company.com",
    admin_name="Admin",
    admin_email="admin@company.com",
    tier="PROFESSIONAL",
)
```

## Data Plane APIs

Each scientific domain exposes a pipeline:

```python
from synthera.data_plane.literature import LiteraturePipeline
from synthera.data_plane.mechanism import MechanismPipeline
from synthera.data_plane.translational import TranslationalPipeline

lit = LiteraturePipeline()
lit_result = lit.process(records, state)

mech = MechanismPipeline()
mech_result = mech.process(state)

trans = TranslationalPipeline()
trans_result = trans.process(state)
```

## Audit API

```python
from synthera.audit.service import AuditService, AuditEvent

audit = AuditService()
audit.record(AuditEvent(event_type="...", workflow_id="...", reason="..."))
events = audit.summary(workflow_id)
```

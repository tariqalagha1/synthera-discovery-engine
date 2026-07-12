# Support Playbooks

## Playbook 1: Customer Reports a Failed Workflow

### Triage
1. Retrieve workflow ID from customer
2. Run diagnostic:
```python
from synthera.audit.service import AuditService
audit = AuditService()
events = audit.summary(workflow_id)
for e in events:
    print(f"{e['timestamp']}: {e['event_type']} — {e['reason']}")
```
3. Identify failure stage and gate

### Common Causes
- **Normalization failure:** Drug/disease not in ontology → suggest alternate identifiers
- **Gate QG-03 FAIL:** Insufficient evidence confidence → run with richer input data
- **Timeout:** Workflow exceeded governance limit → increase limits for this tenant

### Resolution
- If gate failure: review gate output, adjust input, resubmit
- If governance limit: escalate to platform admin for limit adjustment
- If data issue: guide customer through upload validation

## Playbook 2: Customer Cannot Log In

### Triage
1. Verify tenant is ACTIVE:
```python
from synthera.enterprise.tenant import TenantService
ts = TenantService()
tenant = ts.get(tenant_id)
print(f"Status: {tenant.status}")
```
2. Check SSO provider status:
```python
from synthera.enterprise.sso_wizard import SSOWizardService
wizard = SSOWizardService(identity_service=identity)
status = wizard.get_sso_status(tenant_id)
print(f"Active: {status.active}, Provider: {status.provider_name}")
```
3. Verify user exists and has roles:
```python
from synthera.enterprise.rbac import RBACEngine
rbac = RBACEngine()
user = rbac.get_user(user_id)
print(f"Roles: {user.roles}, Active: {user.active}")
```

### Common Causes
- Tenant suspended (non-payment) → check billing status
- SSO certificate expired → guide through certificate rotation
- User deactivated → reactivate in identity service

## Playbook 3: Billing Dispute

### Triage
1. Retrieve billing summary:
```python
from synthera.enterprise.billing import BillingService
billing = BillingService(metering_service=metering)
summary = billing.get_billing_summary(tenant_id)
print(f"Plan: {summary['subscription']['plan']}")
print(f"Usage: {summary['usage']['total_usage_units']}")
print(f"Invoices: {summary['invoices']}")
```
2. List all invoices:
```python
from synthera.enterprise.billing import InvoiceEngine
engine = InvoiceEngine()
invoices = engine.get_invoices_for_tenant(tenant_id)
for inv in invoices:
    print(f"{inv.billing_period}: ${inv.total_amount_cents/100:.2f} ({inv.status.value})")
```

### Common Causes
- Overage charges → explain usage-based pricing
- Annual vs monthly mismatch → verify subscription billing cycle
- Trial not converted → guide through plan upgrade

### Resolution
- Refund if warranted:
```python
billing.process_refund(tenant_id, payment_id, amount_cents)
```
- Adjust plan: `billing.change_plan(tenant_id, new_plan)`

## Playbook 4: Data Upload Fails

### Triage
```python
from synthera.enterprise.upload import UploadService
upload = UploadService(tenant_id=tenant_id)
session = upload.get_session(session_id)
print(f"Status: {session.status}")
print(f"Valid: {session.validation_result}")
print(f"Errors: {session.errors}")
```

### Common Causes
- Missing required fields (compound_name, smiles)
- Invalid SMILES strings
- Duplicate compound names
- Unsupported file format

### Resolution
- Guide customer to fix data issues
- Provide example CSV template
- Recommend compound normalization service for name resolution

## Escalation Matrix

| Severity | Response Time | Escalation |
|----------|:---:|------------|
| 🔴 CRITICAL — Platform down | 15 minutes | → Engineering lead |
| 🟠 HIGH — Customer blocked | 1 hour | → Support lead |
| 🟡 MEDIUM — Workflow failing | 4 hours | → Domain expert |
| 🟢 LOW — Question/request | 24 hours | → Support team |

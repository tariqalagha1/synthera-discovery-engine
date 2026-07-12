# Troubleshooting Guide

## Common Issues

### 1. Workflow Returns No Candidates

**Symptom:** `len(sci.candidate_pool) == 0`

**Causes:**
- Drug or disease identifier not in test datasets
- Normalization failed — check `sci.normalized_entities`
- TDC adapter returned empty results

**Resolution:**
```python
# Verify normalization
sci = result["scientific_state"]
print(sci.normalized_entities)
# Expected: {"drug_name": "aspirin", "drug_id": "DB00945", ...}

# Try a known-good drug/disease pair
# aspirin + colorectal cancer, metformin + breast cancer
```

### 2. ImportError: No module named 'synthera'

**Symptom:** `ModuleNotFoundError: No module named 'synthera'`

**Resolution:**
```bash
# Install in development mode
cd Discovery-Engine
pip install -e .

# Verify
python -c "import synthera; print('OK')"
```

### 3. Tests Failing After Package Update

**Symptom:** Previously passing tests now fail.

**Resolution:**
```bash
# Reinstall with clean environment
pip uninstall synthera -y
pip install -e .

# Clear pytest cache
rm -rf .pytest_cache __pycache__

# Re-run
python -m pytest tests/ -q
```

### 4. LangGraph State Coercion Error

**Symptom:** `Input should be a valid dictionary or instance of ScientificState`

**Resolution:** Pass initial state as a plain dict, not a Pydantic model instance:
```python
# WRONG
result = app.invoke(WorkflowState(), config)

# CORRECT
result = app.invoke({
    "scientific_state": {...},
    "control_state": {...},
    ...
}, config)
```

### 5. PDF Export Crashes with Unicode Error

**Symptom:** `FPDFUnicodeEncodingException` on em-dash or special characters.

**Resolution:** The export engine sanitizes text automatically. If you encounter this, verify you're using the latest version of the reports module.

### 6. Circuit Breaker Stays Open

**Symptom:** Circuit breaker in OPEN state, never transitions to HALF_OPEN.

**Resolution:**
```python
# Check failure timestamps
cb = circuit_breaker_registry.get("service_name")
print(f"State: {cb.state}, Failures: {cb.failure_count}, Last failure: {cb.last_failure_time}")

# Reset manually after confirming dependency is healthy
from synthera.enterprise.operations import OperationsService
ops = OperationsService()
ops.reset_circuit_breaker("service_name")
```

### 7. Cross-Tenant Data Access Blocked

**Symptom:** `TenantIsolationError` or `BillingServiceError: does not belong to this tenant`

**Resolution:** This is expected behavior. Tenant data is strictly isolated. Verify the correct `tenant_id` is being used for the operation.

### 8. SSO Activation Fails

**Symptom:** SSO wizard activation raises `SSOWizardError`.

**Resolution:**
```python
# Check validation results first
wizard.validate_configuration(tenant_id)
result = wizard._validations[tenant_id]
print(f"Valid: {result.valid}")
print(f"Errors: {result.errors}")
print(f"Warnings: {result.warnings}")

# Verify IdP metadata
# - Issuer URL must start with https://
# - Client ID and secret must be non-empty
# - Attribute mapping must include "email"
```

### 9. Billing Invoice Generation Fails

**Symptom:** `InvoiceGenerationError` or `BillingServiceError: No active subscription`

**Resolution:**
```python
# Verify customer and subscription exist
customer = billing.get_customer(tenant_id)
subscription = billing.get_subscription(tenant_id)
print(f"Customer: {customer.stripe_customer_id}")
print(f"Plan: {subscription.plan.value}, Status: {subscription.status.value}")

# Generate usage first
from synthera.enterprise.metering import UsageMeteringService, MeteringEvent
metering = UsageMeteringService()
metering.record(tenant_id, MeteringEvent.WORKFLOW_COMPLETED)
metering.record(tenant_id, MeteringEvent.API_CALL)
```

## Diagnostic Commands

```bash
# Full test suite
python -m pytest tests/ -q

# E2E workflow only
python -m pytest tests/test_e2e_workflow.py -v

# Specific domain
python -m pytest tests/test_vs0002_literature.py -v

# Verbose with traceback
python -m pytest tests/ -v --tb=long

# Fail on first error
python -m pytest tests/ -x
```

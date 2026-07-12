# Operational Runbooks

## Daily Health Check

```bash
python -m pytest tests/test_e2e_workflow.py -q
# Verify: 6 passed
```

**If tests fail:** See [Troubleshooting Guide](troubleshooting.md).

## Monitoring Dashboard

Access the operational dashboard:

```python
from synthera.enterprise.operations import OperationsService

ops = OperationsService()
health = ops.health_assessment()
print(f"Platform status: {health['overall']}")
print(f"Active workflows: {health['active_workflows']}")
print(f"Degraded dependencies: {health['degraded_dependencies']}")
```

**Alert thresholds:**
- Workflow failure rate > 5%: 🟡 WARNING
- Queue depth > 50: 🟠 DEGRADED
- Storage growth > 1 GB/day: 🟡 WARNING
- Circuit breaker open: 🔴 CRITICAL

## Circuit Breaker Management

```python
from synthera.enterprise.operations import OperationsService

ops = OperationsService()

# Check circuit breaker status
cbs = ops.get_circuit_breakers()
for name, cb in cbs.items():
    print(f"{name}: {cb.state} (failures: {cb.failure_count})")

# Reset a tripped breaker (after root cause is resolved)
ops.reset_circuit_breaker("external_api")
```

## Recovery Procedures

### Workflow Stuck in Processing

```python
from synthera.enterprise.operations import RecoveryManager, RecoveryStrategy

rm = RecoveryManager()
plan = rm.create_plan("stuck-workflow", [
    RecoveryStrategy.RETRY,
    RecoveryStrategy.RESTART,
    RecoveryStrategy.ESCALATE,
])

# Execute recovery
result = rm.attempt_recovery(plan.plan_id, lambda: None, "workflow-stuck")
print(f"Recovery: {result.status}")
```

### Dependency Failure

```python
from synthera.enterprise.operations import DependencyMonitor

monitor = DependencyMonitor()
monitor.report_health("external_source", "UNHEALTHY", "Connection timeout")

# Check affected services
unhealthy = monitor.get_unhealthy()
for dep in unhealthy:
    print(f"Unhealthy: {dep.name} — {dep.error}")
```

### Database Recovery

```bash
# Stop application
# Restore from backup
cp /backup/synthera-YYYYMMDD.db $SYNTHERA_DB_PATH
# Restart application
# Verify with smoke test
python -c "from synthera.workflow import build_workflow, create_checkpointer; from langgraph.checkpoint.memory import MemorySaver; wf = build_workflow(); app = wf.compile(checkpointer=MemorySaver()); print('Recovery verified')"
```

## Backup Procedures

### Automated Daily Backup

```bash
#!/bin/bash
BACKUP_DIR="/backup/synthera"
mkdir -p $BACKUP_DIR
cp $SYNTHERA_DB_PATH "$BACKUP_DIR/synthera-$(date +%Y%m%d).db"
# Keep last 30 days
find $BACKUP_DIR -name "*.db" -mtime +30 -delete
echo "Backup complete: $(date)"
```

### Manual Backup

```bash
cp $SYNTHERA_DB_PATH /backup/synthera-manual-$(date +%Y%m%d_%H%M%S).db
```

## Tenant Management

### Health Assessment

```python
from synthera.enterprise.admin import AdminConsoleService
from synthera.enterprise.tenant import TenantService
from synthera.enterprise.rbac import RBACEngine

admin = AdminConsoleService(
    tenant_service=TenantService(),
    rbac=RBACEngine(),
)
health = admin.assess_all_health()
for tenant_id, status in health.items():
    print(f"{tenant_id}: {status['health_grade']} ({status['health_score']:.0f}%)")
```

### Suspend Non-Paying Tenant

```python
from synthera.enterprise.billing import BillingService

billing = BillingService(metering_service=metering)
billing.suspend_for_nonpayment(tenant_id)
```

## Anomaly Detection

```python
from synthera.enterprise.operations import AnomalyDetector

detector = AnomalyDetector()
detector.record_metric(tenant_id, "api_calls", 150.0)

anomalies = detector.detect(tenant_id)
for a in anomalies:
    print(f"Anomaly: {a.metric} = {a.current_value} (expected: {a.expected_value})")
```

# 18A — ADAPTER INTERFACE SPECIFICATION

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 18A_ADAPTER_INTERFACE_SPEC  
**Version:** 1.0  
**Status:** CERTIFICATION ARTIFACT  
**Purpose:** Define the standard adapter interface — 11 methods with full contracts  
**Depends on:** 18_ENGINE_ADAPTER_SPEC  
**Referenced by:** All 10 engine adapters

---

## 1. Interface Declaration

Every Discovery Engine adapter SHALL implement the following interface:

```python
class DiscoveryEngineAdapter(ABC):
    """Standard interface for all scientific engine adapters."""

    @abstractmethod
    async def initialize(self, config: AdapterConfig) -> AdapterResult: ...

    @abstractmethod
    async def validate(self, input: AdapterInput) -> ValidationResult: ...

    @abstractmethod
    async def execute(self, input: AdapterInput) -> AdapterOutput: ...

    @abstractmethod
    async def pause(self) -> AdapterResult: ...

    @abstractmethod
    async def resume(self) -> AdapterResult: ...

    @abstractmethod
    async def cancel(self) -> AdapterResult: ...

    @abstractmethod
    async def rollback(self) -> AdapterResult: ...

    @abstractmethod
    async def health(self) -> HealthStatus: ...

    @abstractmethod
    async def metrics(self) -> MetricsSnapshot: ...

    @abstractmethod
    async def shutdown(self) -> AdapterResult: ...
```

All methods are asynchronous. All methods return within their timeout or raise `AdapterTimeoutError`.

---

## 2. Shared Types

### 2.1 AdapterConfig

```json
{
  "adapter_id": "string (UUID)",
  "engine_name": "string (from engine inventory, 18 §2.3)",
  "adapter_version": "string (semver)",
  "engine_version": "string (semver)",
  "workflow_id": "string (UUID)",
  "timeout_seconds": "integer",
  "max_retries": "integer (from 15 §WL-02)",
  "capabilities": "CapabilityManifest (18 §13.2)",
  "secrets_ref": "string (vault reference)",
  "audit_config": { "enabled": true, "event_size_limit_bytes": 10240 }
}
```

### 2.2 AdapterInput

```json
{
  "execution_id": "string (UUID)",
  "workflow_id": "string (UUID)",
  "candidate_id": "string (UUID)",
  "scientific_state_section": "object (typed per engine, from 04 §3)",
  "config_override": "object | null",
  "trace_context": { "trace_id": "string", "span_id": "string" }
}
```

### 2.3 AdapterOutput

```json
{
  "execution_id": "string (UUID)",
  "status": "SUCCESS | PARTIAL | FAILURE",
  "partial_state_update": "object (typed per engine, conforms to 04 §3)",
  "artifact": "object (conforms to 07 artifact contract for this engine)",
  "confidence": "float (0.0-1.0)",
  "uncertainty": "string (description of uncertainty sources)",
  "engine_version": "string",
  "adapter_version": "string",
  "model_version": "string | null",
  "execution_latency_ms": "integer",
  "input_hash": "string (SHA-256)",
  "output_hash": "string (SHA-256)",
  "reproducibility": {
    "provenance": "string",
    "input_snapshot_hash": "string",
    "configuration_hash": "string",
    "random_seed": "integer | null",
    "transformation_history": ["string"]
  }
}
```

### 2.4 AdapterResult

```json
{
  "success": "boolean",
  "message": "string",
  "adapter_state": "string (lifecycle state from 18 §3)",
  "timestamp": "string (ISO 8601)"
}
```

### 2.5 ValidationResult

```json
{
  "valid": "boolean",
  "errors": ["string (validation error messages)"],
  "warnings": ["string (non-blocking issues)"],
  "input_schema_version": "string",
  "timestamp": "string (ISO 8601)"
}
```

### 2.6 HealthStatus

```json
{
  "state": "HEALTHY | DEGRADED | UNHEALTHY | UNKNOWN",
  "latency_ms": "integer",
  "error_rate": "float (0.0-1.0)",
  "engine_version": "string",
  "adapter_version": "string",
  "uptime_seconds": "integer",
  "last_successful_execution": "string (ISO 8601 | null)",
  "timestamp": "string (ISO 8601)"
}
```

### 2.7 MetricsSnapshot

```json
{
  "execution_count": "integer",
  "execution_success_count": "integer",
  "execution_failure_count": "integer",
  "execution_latency_ms": { "p50": "float", "p95": "float", "p99": "float" },
  "execution_timeout_count": "integer",
  "retry_count": "integer",
  "input_size_bytes": { "p50": "float", "p95": "float" },
  "output_size_bytes": { "p50": "float", "p95": "float" },
  "error_rate": "float",
  "health_state": "integer (0=UNHEALTHY, 1=HEALTHY)",
  "timestamp": "string (ISO 8601)"
}
```

### 2.8 AdapterError

```json
{
  "failure_class": "string (from 10 §'Failure Classes and Default Actions')",
  "engine_error_message": "string",
  "engine_error_type": "string",
  "is_retryable": "boolean",
  "partial_output": "AdapterOutput | null",
  "adapter_state": "string",
  "adapter_version": "string",
  "timestamp": "string (ISO 8601)"
}
```

---

## 3. Method Contracts

### 3.1 `initialize()`

| Field | Value |
|-------|-------|
| **Purpose** | Provision resources, load engine, verify connectivity, prepare for execution |
| **Inputs** | `config: AdapterConfig` |
| **Outputs** | `AdapterResult` |
| **Preconditions** | Adapter state = REGISTERED (18 §3.1). Config is valid. Secrets are accessible. |
| **Postconditions** | Adapter state = INITIALIZED. Engine loaded and connected. Resources provisioned. |
| **Errors** | `DATA_INSUFFICIENT` — missing config. `EXECUTION_TIMEOUT` — init timed out. `HUMAN_REVIEW_REQUIRED` — unhandled init error. |
| **Retry behavior** | May be called once. Second call after success is no-op. Second call after failure SHALL attempt re-initialization. |
| **Timeout behavior** | 60-second timeout. Exceeding → EXECUTION_TIMEOUT → adapter state = FAILED. |
| **Audit events** | `adapter.initialize` — records config hash, engine version, adapter version. |
| **State transitions** | REGISTERED → INITIALIZED (success) or FAILED (failure). |

### 3.2 `validate()`

| Field | Value |
|-------|-------|
| **Purpose** | Pre-flight validation — verify that the input meets engine requirements before execution |
| **Inputs** | `input: AdapterInput` |
| **Outputs** | `ValidationResult` |
| **Preconditions** | Adapter state = INITIALIZED. Input conforms to input schema. |
| **Postconditions** | Adapter state = READY (if valid). Adapter state unchanged if invalid. Validation result returned. |
| **Errors** | `SCHEMA_INVALID` — input does not conform to engine schema. `DATA_INSUFFICIENT` — required fields missing. |
| **Retry behavior** | Idempotent. May be called multiple times with different inputs. |
| **Timeout behavior** | 10-second timeout. Validation is a lightweight schema check. |
| **Audit events** | `adapter.validate` — records validation result, input hash. |
| **State transitions** | INITIALIZED → READY (success). State unchanged (failure). |

### 3.3 `execute()`

| Field | Value |
|-------|-------|
| **Purpose** | Run the scientific engine with the provided input and return normalized output |
| **Inputs** | `input: AdapterInput` |
| **Outputs** | `AdapterOutput` (on success) or `AdapterError` (on failure) |
| **Preconditions** | Adapter state = READY. Input validated. Engine healthy. WL-02 retry limit not exceeded. |
| **Postconditions** | Adapter state = READY. Output produced and validated. Audit event recorded. Metrics updated. |
| **Errors** | Any of the 14 failure classes (18 §5.1). Error mapped deterministically from engine exception. |
| **Retry behavior** | Control plane SHALL call `execute()` again on REVISE. Adapter SHALL NOT retry autonomously. Adapter SHALL reject execution if `retry_count >= max_retries` (WL-02). |
| **Timeout behavior** | Per-engine timeout (18 §6.1). Exceeding → EXECUTION_TIMEOUT. Adapter SHALL attempt to cancel engine and preserve partial output. |
| **Audit events** | `adapter.execute` — records input hash, output hash, failure class (or null), execution_latency_ms, engine version, adapter version, model version. |
| **State transitions** | READY → EXECUTING → READY (success/failure). EXECUTING → FAILED (unrecoverable). EXECUTING → CANCELLED (control plane cancel). |

**Execution contract (per 00 §"Separation of Duties"):**
- Adapter SHALL NOT decide routing
- Adapter SHALL NOT invoke loops
- Adapter SHALL NOT request retries
- Adapter SHALL NOT terminate the workflow
- Adapter SHALL NOT escalate directly to humans
- Adapter SHALL ONLY: execute engine, normalize output, translate errors, report metrics

### 3.4 `pause()`

| Field | Value |
|-------|-------|
| **Purpose** | Suspend execution at a checkpoint; preserve engine state for later resume |
| **Inputs** | None |
| **Outputs** | `AdapterResult` |
| **Preconditions** | Adapter state = EXECUTING. Engine supports pause (declared in capability manifest). |
| **Postconditions** | Adapter state = PAUSED. Engine suspended at checkpoint. Partial output preserved. |
| **Errors** | `POLICY_ABORT` — engine does not support pause. `EXECUTION_TIMEOUT` — pause did not complete within timeout. |
| **Retry behavior** | Not retryable — if pause fails, escalate to cancel. |
| **Timeout behavior** | 30-second grace period for engine to reach checkpoint. Exceeding → force cancel. |
| **Audit events** | `adapter.pause` — records checkpoint identifier, partial output hash. |
| **State transitions** | EXECUTING → PAUSED. |

### 3.5 `resume()`

| Field | Value |
|-------|-------|
| **Purpose** | Resume execution from a previously paused state |
| **Inputs** | None (checkpoint state is internal to adapter/engine) |
| **Outputs** | `AdapterResult` (on resume initiation). Execution completes via `execute()` output path. |
| **Preconditions** | Adapter state = PAUSED. Valid checkpoint exists. |
| **Postconditions** | Adapter state = EXECUTING. Engine resumed from checkpoint. |
| **Errors** | `DATA_QUALITY_FAILURE` — checkpoint corrupted. `EXECUTION_TIMEOUT` — resume timed out. |
| **Retry behavior** | One retry. If resume fails again, rollback and re-execute from start. |
| **Timeout behavior** | 30-second timeout for engine to resume. Exceeding → FAILED. |
| **Audit events** | `adapter.resume` — records checkpoint identifier, resume timestamp. |
| **State transitions** | PAUSED → EXECUTING. |

### 3.6 `cancel()`

| Field | Value |
|-------|-------|
| **Purpose** | Terminate execution by control plane order. Preserve partial output. |
| **Inputs** | None |
| **Outputs** | `AdapterResult` |
| **Preconditions** | Adapter state = EXECUTING or PAUSED. Cancel signal from control plane. |
| **Postconditions** | Adapter state = CANCELLED. Engine terminated. Partial output preserved if available. Resources held for rollback. |
| **Errors** | `EXECUTION_TIMEOUT` — engine did not respond to cancel signal. Force-terminate after grace period. |
| **Retry behavior** | Cancel is terminal — not retryable. |
| **Timeout behavior** | 30-second grace period. Exceeding → force SIGKILL equivalent. |
| **Audit events** | `adapter.cancel` — records cancel reason, partial output hash, execution progress. |
| **State transitions** | EXECUTING → CANCELLED. PAUSED → CANCELLED. |

### 3.7 `rollback()`

| Field | Value |
|-------|-------|
| **Purpose** | Revert engine to pre-execution state. Release resources acquired during cancelled/failed execution. |
| **Inputs** | None |
| **Outputs** | `AdapterResult` |
| **Preconditions** | Adapter state = CANCELLED or FAILED. |
| **Postconditions** | Adapter state = READY. Resources released. Engine in pre-execution state. |
| **Errors** | `DATA_QUALITY_FAILURE` — rollback incomplete (resources may leak). `EXECUTION_TIMEOUT` — rollback timed out. |
| **Retry behavior** | One retry. If rollback fails twice, adapter transitions to FAILED and requires manual intervention. |
| **Timeout behavior** | 60-second timeout. Exceeding → force cleanup, log resource leak warning. |
| **Audit events** | `adapter.rollback` — records rollback result, resources released, any leak warnings. |
| **State transitions** | CANCELLED → READY. FAILED → READY (or FAILED if rollback itself fails). |

### 3.8 `health()`

| Field | Value |
|-------|-------|
| **Purpose** | Report engine and adapter health status for routing decisions |
| **Inputs** | None |
| **Outputs** | `HealthStatus` |
| **Preconditions** | Adapter state = INITIALIZED or READY or EXECUTING. |
| **Postconditions** | No state change. Health status returned. |
| **Errors** | Returns UNHEALTHY state instead of raising — health check failures are data, not exceptions. |
| **Retry behavior** | Control plane calls periodically (every 30s per 18 §8.2). Not retried on UNHEALTHY — state persists until engine recovers. |
| **Timeout behavior** | 5-second timeout. Exceeding → returns UNKNOWN state. |
| **Audit events** | `adapter.health` — only if state changes (HEALTHY → DEGRADED, DEGRADED → UNHEALTHY, etc.). |
| **State transitions** | None. Health is orthogonal to adapter lifecycle. |

### 3.9 `metrics()`

| Field | Value |
|-------|-------|
| **Purpose** | Expose execution and performance metrics for observability and billing |
| **Inputs** | None |
| **Outputs** | `MetricsSnapshot` |
| **Preconditions** | Adapter state ≠ UNREGISTERED. |
| **Postconditions** | No state change. Metrics returned. |
| **Errors** | Returns partial metrics on error — does not raise. Missing metrics reported as null. |
| **Retry behavior** | Idempotent. Control plane polls periodically. |
| **Timeout behavior** | 5-second timeout. Exceeding → returns last known metrics. |
| **Audit events** | None. Metrics are aggregated by Cost and Usage Service; individual polls are not audited. |
| **State transitions** | None. |

### 3.10 `shutdown()`

| Field | Value |
|-------|-------|
| **Purpose** | Release all resources, terminate engine process, deregister from control plane |
| **Inputs** | None |
| **Outputs** | `AdapterResult` |
| **Preconditions** | Adapter state ≠ UNREGISTERED. No active execution (EXECUTING or PAUSED must be cancelled first). |
| **Postconditions** | Adapter state = SHUTDOWN. All resources released. Engine terminated. |
| **Errors** | `POLICY_ABORT` — shutdown called during active execution (cancel first). `EXECUTION_TIMEOUT` — engine did not terminate. |
| **Retry behavior** | Not retryable. |
| **Timeout behavior** | 60-second timeout. Exceeding → force SIGKILL. |
| **Audit events** | `adapter.shutdown` — records final metrics snapshot, engine version, adapter version. |
| **State transitions** | READY → SHUTDOWN. FAILED → SHUTDOWN. Terminal. |

---

## 4. Method State Transition Table

```
Method       From State(s)              → To State (Success)        → To State (Failure)
─────────────────────────────────────────────────────────────────────────────────────────
initialize   REGISTERED                 → INITIALIZED               → FAILED
validate     INITIALIZED                → READY                     → (unchanged)
execute      READY                      → READY                     → FAILED
pause        EXECUTING                  → PAUSED                    → CANCELLED (force)
resume       PAUSED                     → EXECUTING                 → FAILED
cancel       EXECUTING, PAUSED          → CANCELLED                 → (force CANCELLED)
rollback     CANCELLED, FAILED          → READY                     → FAILED
health       Any (except UNREGISTERED)  → (unchanged)               → (unchanged, UNHEALTHY)
metrics      Any (except UNREGISTERED)  → (unchanged)               → (unchanged)
shutdown     READY, FAILED              → SHUTDOWN                  → (force SHUTDOWN)
```

---

## 5. Method Audit Event Types

| Method | Audit Event Type | Severity |
|--------|-----------------|----------|
| initialize | `adapter.lifecycle.initialize` | INFO |
| validate | `adapter.lifecycle.validate` | INFO |
| execute | `adapter.execution.complete` or `adapter.execution.failed` | INFO / WARN |
| pause | `adapter.lifecycle.pause` | INFO |
| resume | `adapter.lifecycle.resume` | INFO |
| cancel | `adapter.lifecycle.cancel` | WARN |
| rollback | `adapter.lifecycle.rollback` | WARN |
| health | `adapter.health.change` | WARN (only on state change) |
| shutdown | `adapter.lifecycle.shutdown` | INFO |

---

## 6. Interface Compliance Checklist

| # | Rule | Reference |
|---|------|-----------|
| 1 | All methods are async | §1 |
| 2 | All methods return within timeout | §3 per-method |
| 3 | `execute()` never routes, retries, loops, or escalates | 00 §"Separation of Duties" |
| 4 | `execute()` always returns `AdapterOutput` or `AdapterError` | §3.3 |
| 5 | Error translation is 1:1 with 10 failure classes | 18 §5.1 |
| 6 | Every method produces an audit event | §5 |
| 7 | Input/output hashing performed on every `execute()` | §2.3 |
| 8 | `metrics()` includes all 10 required metrics | 18 §9.1 |
| 9 | State transitions follow the lifecycle diagram | 18 §3, §4 |
| 10 | Secrets never appear in output, errors, or audit | 18 §11.3 |
| 11 | Capability manifest declared at registration | 18 §13.2 |

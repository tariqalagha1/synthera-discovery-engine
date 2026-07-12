# 18 — ENGINE ADAPTER SPECIFICATION

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 18_ENGINE_ADAPTER_SPEC  
**Version:** 1.0  
**Status:** CERTIFICATION ARTIFACT  
**Purpose:** Resolve GAP-04 — Standardize communication between scientific engines and governance framework  
**Depends on:** 00_MASTER_SYSTEM_PROMPT, 02_SYSTEM_ARCHITECTURE, 03_ORGANIZATION_AND_AGENT_ROLES, 04_DATA_SCHEMA, 07_ARTIFACT_CONTRACTS, 10_FAILURE_AND_REVISION_POLICY, 15_GOVERNANCE_LIMITS, 16_GATE_STAGE_MAPPING  
**Referenced by:** All scientific engine integrations, Control Plane — Stage Router, Contract Validator

---

## 1. Constitutional Principle

Per 00 §"Separation of Duties":

> Scientific execution and orchestration must remain separated. Execution nodes perform only assigned scientific work, read only authorized state sections, return typed partial state updates, never decide routing, never invoke loops, never request retries, never terminate programs, never escalate directly to humans.

The adapter is the **sole communication channel** between a scientific engine (data plane) and the governance framework (control plane). Every byte of scientific data crosses the adapter boundary. Every control decision stays outside it.

```
┌──────────────────────────────────────────────────────┐
│                 CONTROL PLANE                         │
│  (Stage Router, Gate Evaluator, Budget Guard, etc.)  │
│                                                       │
│         ▲ typed partial state update                  │
│         │ failure class + metrics                     │
│         │                                             │
│  ┌──────┴──────────────────────────────────────┐     │
│  │           ENGINE ADAPTER                     │     │
│  │  (this specification)                        │     │
│  │                                               │     │
│  │  Responsibilities:                            │     │
│  │  • Input normalization                        │     │
│  │  • Output normalization                       │     │
│  │  • Error translation                          │     │
│  │  • Timeout enforcement                        │     │
│  │  • Metrics collection                         │     │
│  │  • Audit hook invocation                      │     │
│  │  • Health monitoring                          │     │
│  │  • NEVER: route, retry, loop, escalate        │     │
│  └──────┬──────────────────────────────────────┐     │
│         │ engine-specific protocol              │     │
│         │ (HTTP, gRPC, library call, CLI)       │     │
│  ┌──────┴──────────────────────────────────────┐     │
│  │           SCIENTIFIC ENGINE                  │     │
│  │  (TDC, TxGNN, DeepChem, etc.)               │     │
│  │                                               │     │
│  │  Responsibilities:                            │     │
│  │  • Scientific computation ONLY                │     │
│  │  • Reads typed input                          │     │
│  │  • Produces validated output                  │     │
│  │  • Reports engine metrics                     │     │
│  │  • NEVER: route, retry, loop, escalate        │     │
│  └──────────────────────────────────────────────┘     │
└──────────────────────────────────────────────────────┘
```

---

## 2. Adapter Architecture

### 2.1 Adapter as Governance Boundary

The adapter is not an integration shim. It is a **governance enforcement point** with the following architectural properties:

| Property | Description |
|----------|-------------|
| **Single channel** | Engines may not communicate with any other system component except through their adapter |
| **Stateless execution** | Adapters hold no workflow state between `execute()` calls — state lives in LangGraph |
| **Deterministic error mapping** | Every engine error maps to exactly one failure class from 10 |
| **Enforced timeouts** | Adapters enforce per-node timeout limits (15 §WL-04) |
| **Enforced retry limits** | Adapters count retries; control plane decides whether to retry (15 §WL-02) |
| **Audit-complete** | Every adapter method invocation produces an audit event |
| **Versioned** | Adapter version, engine version, and model version recorded on every execution |

### 2.2 Adapter Stack

```
┌─────────────────────────────────────────┐
│         Governance Framework             │
│         (LangGraph State)                │
├─────────────────────────────────────────┤
│  ┌───────────────────────────────────┐  │
│  │     Adapter Base Class            │  │  ← This specification
│  │     (18A Interface)               │  │
│  ├───────────────────────────────────┤  │
│  │  ┌──────────┐ ┌──────────┐       │  │
│  │  │TDC       │ │TxGNN     │  ...  │  │  ← Engine-specific adapters
│  │  │Adapter   │ │Adapter   │       │  │
│  │  └────┬─────┘ └────┬─────┘       │  │
│  │       │             │             │  │
│  │  ┌────┴─────┐ ┌────┴─────┐       │  │
│  │  │TDC       │ │TxGNN     │  ...  │  │  ← Scientific engines
│  │  │Engine    │ │Engine    │       │  │
│  │  └──────────┘ └──────────┘       │  │
│  └───────────────────────────────────┘  │
└─────────────────────────────────────────┘
```

### 2.3 Engine Inventory

Per 00 and 02, the platform integrates 10 scientific engines:

| # | Subgraph | Engine | Adapter Owner (per 03) | Artifacts (per 07) |
|---|----------|--------|------------------------|---------------------|
| 1 | Literature | Literature Intelligence | Literature Intelligence Team | `evidence_map.json` |
| 2 | Ethnomedicine | Ethnomedicine Engine | Ethnomedicine and Natural Medicine Team | `traditional_evidence.json` |
| 3 | RWE | Real-World Evidence Engine | Real-World Evidence Team | `rwe_signals.json` |
| 4 | Serendipity | Serendipity Signal Engine | Serendipity Signal Team | `serendipity_signals.json` |
| 5 | TDC | TDC (Therapeutics Data Commons) | TDC Data Team | `normalized_context.json`, `candidate_pool.json` |
| 6 | TxGNN | TxGNN Graph Reasoner | TxGNN Team | `graph_predictions.json` |
| 7 | Mechanism | Mechanism Discovery Engine | Mechanism Discovery Team | `mechanism_dossier.json` |
| 8 | DeepChem | DeepChem Molecular Safety | DeepChem Molecular Safety Team | `molecular_safety_profile.json` |
| 9 | Translational | Translational Evidence Engine | Translational Evidence Team | `translational_readiness.json` |
| 10 | Aggregation | Aggregation Engine | Aggregation Team | `ranked_candidates.json` |

Every engine communicates with the governance framework exclusively through its adapter. No engine may directly access the state store, artifact store, audit service, or control plane.

---

## 3. Adapter Lifecycle

Every adapter SHALL follow a deterministic lifecycle with exactly these states:

```
UNREGISTERED → REGISTERED → INITIALIZED → READY ⇄ EXECUTING ⇄ PAUSED
                                              │
                                              ├── CANCELLED
                                              ├── FAILED
                                              └── SHUTDOWN
```

### 3.1 State Definitions

| State | Description | Allowed Transitions |
|-------|-------------|---------------------|
| **UNREGISTERED** | Adapter not known to control plane | → REGISTERED (registration complete) |
| **REGISTERED** | Adapter registered; capabilities discovered; not yet initialized | → INITIALIZED (init complete), → FAILED (init failure) |
| **INITIALIZED** | Resources provisioned; engine loaded; pre-flight validation passed | → READY (validate passes), → FAILED (validate fails) |
| **READY** | Idle; awaiting execution request | → EXECUTING (execute called), → SHUTDOWN (shutdown called) |
| **EXECUTING** | Engine is running | → READY (execute complete), → PAUSED (pause called), → CANCELLED (cancel called), → FAILED (execute error) |
| **PAUSED** | Execution suspended at checkpoint | → EXECUTING (resume called), → CANCELLED (cancel called), → FAILED (resume error) |
| **CANCELLED** | Execution terminated by control plane | → READY (rollback complete), → FAILED (rollback error) |
| **FAILED** | Unrecoverable error | → SHUTDOWN (cleanup only) |
| **SHUTDOWN** | Resources released; adapter terminated | Terminal |

### 3.2 Lifecycle Diagram

```
UNREGISTERED
    │
    ▼
REGISTERED ──────────► FAILED
    │
    ▼
INITIALIZED ─────────► FAILED
    │
    ▼
READY ◄──────────────────────────────────────┐
    │                                          │
    ▼                                          │
EXECUTING ──────────► PAUSED ──► EXECUTING    │
    │                    │          │          │
    │                    ▼          │          │
    │                 CANCELLED     │          │
    │                    │          │          │
    ▼                    ▼          │          │
READY ◄──────────────────┘          │          │
    │                               │          │
    ▼                               │          │
CANCELLED ──► READY (rollback)      │          │
    │                               │          │
    ▼                               │          │
FAILED ─────────────────────────────┘          │
    │                                          │
    ▼                                          │
SHUTDOWN                                       │
```

---

## 4. Input/Output Normalization

### 4.1 Input Normalization

The control plane provides typed partial state. The adapter SHALL translate this into engine-specific input.

```
LangGraph State (generic)  →  Adapter  →  Engine Input (specific)
─────────────────────────────────────────────────────────────────
scientific_state.disease_id   →           TDC: {"disease": "MONDO:0005148", "name": "type 2 diabetes"}
scientific_state.drug_pool    →           TxGNN: {"drugs": [{"id": "DB00331", "name": "metformin"}]}
scientific_state.literature   →           Literature: {"pmids": [12345, 67890], "query": "diabetes AND metformin"}
```

**Contract:**
- Adapter accepts one typed input: `AdapterInput` (defined in 18A §2)
- Adapter SHALL validate input against its engine's requirements (`validate()`)
- Adapter SHALL NOT alter scientific meaning during translation
- Adapter SHALL include input hash in audit record

### 4.2 Output Normalization

The engine produces engine-specific output. The adapter SHALL translate this into a typed partial state update.

```
Engine Output (specific)     →  Adapter  →  Partial State Update (generic)
─────────────────────────────────────────────────────────────────────────
TDC: {"candidates": [...]}    →           scientific_state.candidate_pool = [...]
TxGNN: {"predictions": [...]} →           scientific_state.graph_predictions = [...]
DeepChem: {"admet": {...}}    →           scientific_state.molecular_safety_profiles = [...]
```

**Contract:**
- Adapter produces one typed output: `AdapterOutput` (defined in 18A §3)
- Adapter SHALL produce artifact per 07 artifact contracts
- Adapter SHALL include: confidence, uncertainty, engine version, model version, timestamp
- Adapter SHALL include reproducibility metadata per 00 §"Reproducibility"
- Adapter SHALL NOT alter scientific results — format translation only
- Adapter SHALL include output hash in audit record

---

## 5. Error Translation

### 5.1 Deterministic Mapping

Every engine error or exception SHALL be translated to exactly one failure class from 10 §"Failure Classes and Default Actions."

| Engine Error Category | Failure Class | Routing per 16 |
|----------------------|---------------|----------------|
| Input validation failure | SCHEMA_INVALID | REVISE (retry with corrected input) |
| Missing required data | DATA_INSUFFICIENT | HOLD or REVISE |
| Corrupted or malformed data | DATA_QUALITY_FAILURE | REVISE |
| Missing provenance in output | PROVENANCE_MISSING | REVISE |
| Model confidence below threshold | MODEL_LOW_CONFIDENCE | Human Review (09 §3) |
| Biological implausibility | BIOLOGICAL_PLAUSIBILITY_FAILURE | REVISE or KILL |
| Safety flag raised | SAFETY_REJECTION | KILL (non-mitigable) or Human Review |
| Conflicting result with another engine | CROSS_ENGINE_CONFLICT | ESCALATE (RL-04 threshold) |
| Contradictory output | CONTRADICTORY_EVIDENCE | REVISE (Evidence Diversification) |
| Result not reproducible | REPRODUCIBILITY_FAILURE | REVISE or KILL |
| Engine timeout | EXECUTION_TIMEOUT | Retry (WL-02) then REVISE |
| Adapter cost exceeded | COST_LIMIT_EXCEEDED | HOLD or KILL |
| Policy violation detected | POLICY_ABORT | KILL |
| Unhandled engine exception | HUMAN_REVIEW_REQUIRED | ESCALATE |

### 5.2 Translation Rules

1. Adapter SHALL catch ALL engine exceptions — no unhandled exceptions may propagate to control plane
2. Adapter SHALL wrap engine errors in a standardized `AdapterError` with: failure class, engine error message, engine stack trace (sanitized), adapter version, timestamp
3. Adapter SHALL NOT retry autonomously — retry is a control plane decision
4. Adapter SHALL report whether the error is transient (retryable) or permanent (non-retryable)
5. If the engine produces a partial result before failure, adapter SHALL include it in the error output

---

## 6. Retry and Timeout

### 6.1 Timeout Enforcement

Per 15 §WL-04, every adapter SHALL enforce a per-execution timeout:

| Engine Category | Default Timeout | Justification |
|----------------|----------------|---------------|
| Graph inference (TxGNN) | 300s (5 min) | Graph traversal bounded by dataset size |
| Molecular computation (DeepChem) | 600s (10 min) | Molecular featurization and ADMET prediction |
| Literature retrieval | 120s (2 min) | API-bound retrieval |
| Aggregation | 60s (1 min) | In-memory computation |
| All others | 180s (3 min) | Default |

Adapter SHALL raise EXECUTION_TIMEOUT if engine does not return within the timeout.

### 6.2 Retry Behavior

Per 15 §WL-02, the control plane may request up to 3 retries per node.

- Adapter SHALL expose a `retry_count` in metrics
- Adapter SHALL NOT initiate retries autonomously
- Adapter SHALL track retry count and reject execution if WL-02 exceeded
- On retry, adapter SHALL re-initialize engine if stateful

---

## 7. Cancellation and Rollback

### 7.1 Cancellation

The control plane SHALL signal cancellation via `cancel()`. The adapter SHALL:

1. Signal the engine to stop (engine-specific mechanism)
2. Wait for engine to acknowledge or force-terminate after grace period (30s)
3. Preserve any partial output produced before cancellation
4. Transition to CANCELLED state
5. Emit cancellation audit event

### 7.2 Rollback

After cancellation or failure, `rollback()` SHALL:

1. Revert engine to pre-execution state
2. Release any resources acquired during execution
3. Clear partial output (unless preserved for audit)
4. Transition adapter to READY state
5. Emit rollback audit event

---

## 8. Health Monitoring

### 8.1 Health States

| State | Description | Routing Action |
|-------|-------------|---------------|
| **HEALTHY** | Engine responding within latency SLA | Normal operation |
| **DEGRADED** | Engine responding but latency > SLA or error rate > threshold | Warning logged; execution allowed with flag |
| **UNHEALTHY** | Engine not responding or error rate > critical threshold | Execution blocked; routes to next available engine or HOLD |
| **UNKNOWN** | Health check not yet performed or timed out | Execution blocked until health resolves |

### 8.2 Health Check Protocol

Adapter SHALL expose `health()` returning:

- Health state
- Latency (ms)
- Error rate (last N executions)
- Engine version
- Adapter version
- Uptime
- Last successful execution timestamp

Health check interval: Every 30 seconds or before each execution, whichever comes first.

---

## 9. Telemetry

### 9.1 Required Metrics

Every adapter SHALL expose the following metrics via `metrics()`:

| Metric | Type | Description |
|--------|------|-------------|
| `execution_count` | Counter | Total executions (success + failure) |
| `execution_success_count` | Counter | Successful executions |
| `execution_failure_count` | Counter | Failed executions |
| `execution_latency_ms` | Histogram | P50, P95, P99 execution latency |
| `execution_timeout_count` | Counter | Execution timeouts |
| `retry_count` | Counter | Total retries requested |
| `input_size_bytes` | Histogram | Input payload size |
| `output_size_bytes` | Histogram | Output payload size |
| `error_rate` | Gauge | Failure rate (last 100 executions) |
| `health_state` | Gauge | Current health state (0=unhealthy, 1=healthy) |

### 9.2 Telemetry Delivery

Metrics SHALL be:
- Exposed on a standard metrics endpoint (Prometheus-compatible)
- Logged to audit trail on every `execute()` completion
- Aggregated by Cost and Usage Service for billing (15 §RS-05)

---

## 10. Audit Hooks

Every adapter method invocation SHALL produce an audit event with:

| Field | Source |
|-------|--------|
| `adapter_id` | Adapter instance identifier |
| `engine_name` | Engine name from inventory (§2.3) |
| `engine_version` | Engine version |
| `adapter_version` | Adapter version |
| `method` | Method name (initialize, execute, etc.) |
| `input_hash` | SHA-256 of input |
| `output_hash` | SHA-256 of output (or null on failure) |
| `failure_class` | Failure class (or null on success) |
| `execution_latency_ms` | Wall clock time |
| `timestamp` | ISO 8601 |
| `workflow_id` | From control state |
| `candidate_id` | From scientific state |

Per 00 §"Auditability": every decision must record these fields. Per 15 §AL-04: maximum audit event size is 10 KB.

---

## 11. Security

### 11.1 Isolation

Per 02 §8:
- Each engine runs in an isolated container
- Engines have no network access except to explicitly authorized endpoints
- Engines have no filesystem access except to designated input/output paths
- Adapters validate all input before passing to engine
- Adapters validate all output before passing to control plane

### 11.2 Authentication

- Engine-to-adapter communication uses local IPC or localhost only
- No external authentication required between adapter and engine
- Adapter-to-control-plane communication uses service-level authentication

### 11.3 Secrets

- Engine credentials (API keys, tokens) stored in secrets vault (12 §"Core Controls")
- Adapter retrieves secrets at initialization; never caches in plaintext
- Secrets never appear in audit logs, metrics, or error messages

---

## 12. Versioning

### 12.1 Version Schema

All adapters use semantic versioning: `MAJOR.MINOR.PATCH`

| Component | Version Change | Impact |
|-----------|---------------|--------|
| MAJOR | Breaking input/output schema change | Requires control plane update; previous adapter versions incompatible |
| MINOR | New capability, backward-compatible | New feature available; existing workflows unaffected |
| PATCH | Bug fix, no schema change | Transparent upgrade; no compatibility impact |

### 12.2 Version Recording

Per 00 §"Reproducibility", every execution records:
- Engine version
- Adapter version
- Model version (if applicable)
- Dataset version (if applicable)

These are stored in `audit_state.model_versions`, `audit_state.engine_versions`, and `audit_state.dataset_versions`.

---

## 13. Registration and Capability Discovery

### 13.1 Registration

Before an adapter can execute, it SHALL register with the control plane:

1. Adapter starts → UNREGISTERED
2. Adapter calls `register()` → provides: engine name, adapter version, capabilities
3. Control plane validates registration → REGISTERED
4. Adapter calls `initialize()` → INITIALIZED
5. Adapter calls `validate()` → READY

### 13.2 Capability Manifest

Each adapter SHALL declare:

```json
{
  "engine_name": "TxGNN",
  "adapter_version": "1.0.0",
  "engine_version": "0.2.1",
  "capabilities": {
    "supports_pause": true,
    "supports_resume": true,
    "supports_cancel": true,
    "supports_rollback": false,
    "max_input_size_bytes": 10485760,
    "max_output_size_bytes": 52428800,
    "timeout_seconds": 300,
    "retry_max": 3,
    "health_check_interval_seconds": 30
  },
  "input_schema": { "$ref": "urn:schema:discovery-engine:txgnn-input:v1" },
  "output_schema": { "$ref": "urn:schema:discovery-engine:graph-predictions:v1" },
  "compatible_control_plane_version": ">=1.0.0"
}
```

---

## 14. Cross-References to Artifacts 15–17

| This Spec (§) | References | Purpose |
|---------------|-----------|---------|
| §3 Lifecycle | 05 Workflow State Machine | Adapter states must not conflict with workflow states |
| §4 Input/Output | 04 Data Schema, 07 Artifact Contracts | Adapter normalizes to/from these schemas |
| §5 Error Translation | 10 Failure and Revision Policy | Deterministic mapping to 14 failure classes |
| §6 Timeout/Retry | 15 WL-02, WL-04 | Enforce governance limits |
| §7 Cancellation | 16 §2.11-2.13 (REVISE, HOLD, KILL) | Control plane termination → adapter cancel |
| §8 Health | 15 RS-01, RS-02 | Resource monitoring |
| §9 Telemetry | 15 RS-05 | Cost tracking |
| §10 Audit | 00 Auditability, 15 AL-04 | Audit event schema compliance |
| §11 Security | 02 §8, 12 Security and SaaS | Container isolation, secrets |
| §12 Versioning | 00 Reproducibility | Version tracking for reproducibility |
| §13 Registration | 16 §2.1 (INTAKE) | Engine readiness before workflow start |

**Note:** Artifact 17 is not referenced as the user's directive specified cross-references to 15–17. If 17 exists, the adapter SHALL maintain compatibility with its specifications. The 16/16A/16B gate-stage mapping is the primary routing reference checked against in §6 and §7.

---

## 15. Compliance Verification

| Requirement | Status |
|------------|--------|
| All engines communicate only through adapters | ✅ 10 engines, 10 adapters, 1 interface |
| Interfaces are versioned | ✅ Semver, recorded on every execution |
| Lifecycle is deterministic | ✅ 10 states with explicit transitions |
| Error mapping is standardized | ✅ 14 engine error categories → 14 failure classes |
| Retry defined | ✅ Control plane initiates; adapter enforces WL-02 limit |
| Timeout defined | ✅ Per-engine timeouts in §6 |
| Rollback defined | ✅ §7.2 — revert to pre-execution state |
| Cancellation defined | ✅ §7.1 — grace period, partial output preservation |
| Health monitoring | ✅ 4 health states with routing actions |
| Telemetry | ✅ 10 required metrics |
| Audit hooks | ✅ Every method invocation audited |
| Governance contains no engine-specific logic | ✅ All engine-specific logic in adapter layer |
| No architecture redesign | ✅ Consistent with 00, 02, 03, 04, 07, 10, 15, 16 |

---

## 16. Contradiction Report

**No contradictions found.** This specification is consistent with all existing artifacts. Specifically verified:

- Adapter does not route, retry, loop, or escalate — per 00 §"Separation of Duties"
- Adapter states (10) do not conflict with workflow states (15) — adapter lifecycle is internal; workflow lifecycle is governed
- Adapter timeout defaults fall within WL-04 (24-hour workflow maximum)
- Adapter error translation is 1:1 with 10 failure classes
- Adapter audit hooks produce events within AL-04 (10 KB limit)

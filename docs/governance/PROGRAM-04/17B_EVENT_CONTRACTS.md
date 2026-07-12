# 17B — EVENT CONTRACTS

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 17B_EVENT_CONTRACTS  
**Version:** 1.0  
**Status:** CERTIFICATION ARTIFACT  
**Companion to:** 17_API_CONTRACTS.md  
**Purpose:** Define event-driven communication contracts for the control plane  
**Depends on:** 05_WORKFLOW_STATE_MACHINE, 16_GATE_STAGE_MAPPING, 15_GOVERNANCE_LIMITS  

---

## 1. Event Architecture

### 1.1 Principles

| Rule | Description |
|------|-------------|
| **Event-driven control plane** | State transitions, gate evaluations, and governance actions are communicated via events |
| **Immutable** | Events are append-only. Once emitted, an event SHALL NOT be modified |
| **Ordered** | Events within a workflow are strictly ordered by sequence number |
| **Idempotent consumers** | All consumers SHALL handle duplicate delivery gracefully |
| **At-least-once delivery** | Events may be delivered more than once; exactly-once processing is the consumer's responsibility |
| **Schema versioned** | Event schemas carry a version field; consumers reject unknown versions |

### 1.2 Common Event Envelope

```json
{
  "event_id": "string (ULID)",
  "event_type": "string",
  "event_version": "1.0",
  "workflow_id": "string (UUID)",
  "candidate_id": "string (UUID)",
  "sequence_number": "integer (monotonic per workflow)",
  "timestamp": "string (ISO 8601)",
  "producer": "string (service name)",
  "correlation_id": "string (UUID)",
  "payload": { }
}
```

### 1.3 Delivery Guarantees

| Event Category | Delivery | Ordering | Retention |
|---------------|----------|----------|-----------|
| Lifecycle (stage transitions) | At-least-once | Strict per workflow | Permanent (audit) |
| Gate (PASS/FAIL) | At-least-once | Strict per workflow | Permanent (audit) |
| Governance (review, escalation) | At-least-once | Strict per workflow | Permanent (audit) |
| Notification (informational) | At-most-once | Best-effort | 90 days |

---

## 2. Event Catalog

### 2.1 StageEntered

| Field | Value |
|-------|-------|
| **Event Type** | `stage.entered` |
| **Producer** | Stage Router |
| **Consumer(s)** | Audit Service, Notification Service, Policy Engine, Gate Engine |
| **Trigger** | Workflow transitions into a new lifecycle stage (05) |

**Payload:**
```json
{
  "stage": "EVIDENCE_REVIEW",
  "previous_stage": "DISCOVERY",
  "entry_gates_passed": ["QG-03", "QG-04", "QG-05"],
  "strategy": null,
  "routing_decision": "PROMOTE",
  "loop_count": 0,
  "retry_count": 0
}
```

**Delivery guarantee:** At-least-once. Strict ordering per workflow.

**Idempotency:** `(workflow_id, sequence_number, stage)` — duplicate `StageEntered` for the same stage with the same sequence number SHALL be discarded by consumers.

**Retry policy:** Producer retries 3 times with exponential backoff. Dead-letter after 24 hours.

**Version compatibility:** `event_version: "1.0"`. Breaking changes to payload schema increment MAJOR version.

---

### 2.2 StageCompleted

| Field | Value |
|-------|-------|
| **Event Type** | `stage.completed` |
| **Producer** | Stage Router |
| **Consumer(s)** | Audit Service, Notification Service, Certification Engine |
| **Trigger** | All exit gates for the current stage have passed (16 §2) |

**Payload:**
```json
{
  "stage": "DISCOVERY",
  "exit_gates_passed": ["QG-03", "QG-04", "QG-05"],
  "artifacts_produced": ["evidence_map.json", "traditional_evidence.json", "candidate_pool.json"],
  "execution_latency_ms": 45200,
  "cost_usd": 35.75,
  "confidence": 0.82
}
```

**Delivery guarantee:** At-least-once. Strict ordering per workflow.

**Idempotency:** `(workflow_id, sequence_number, stage)`.

**Retry policy:** Producer retries 3 times. Dead-letter after 24 hours.

**Dead-letter handling:** If `StageCompleted` cannot be delivered, the Audit Service records the event directly via its API (17 §10.1) as a fallback.

---

### 2.3 GatePassed

| Field | Value |
|-------|-------|
| **Event Type** | `gate.passed` |
| **Producer** | Gate Engine |
| **Consumer(s)** | Audit Service, Stage Router, Certification Engine |
| **Trigger** | Quality gate evaluates to PASS (06) |

**Payload:**
```json
{
  "gate_id": "QG-03",
  "gate_name": "Provenance",
  "stage": "EVIDENCE_REVIEW",
  "score": 1.0,
  "detail": "32/32 claims have traceable provenance",
  "evidence_ids": ["ev-001", "ev-002"]
}
```

**Delivery guarantee:** At-least-once. Ordering per workflow within a stage. `GatePassed` events within the same stage may arrive in any order (gates are independent per 16 §6).

**Idempotency:** `(workflow_id, candidate_id, gate_id, stage)` — a gate SHALL NOT pass twice in the same stage.

---

### 2.4 GateFailed

| Field | Value |
|-------|-------|
| **Event Type** | `gate.failed` |
| **Producer** | Gate Engine |
| **Consumer(s)** | Audit Service, Stage Router, Notification Service |
| **Trigger** | Quality gate evaluates to FAIL (06) |

**Payload:**
```json
{
  "gate_id": "QG-06",
  "gate_name": "Biological Plausibility",
  "stage": "MECHANISM_VALIDATION",
  "score": 0.25,
  "detail": "No traceable target-pathway-disease rationale found",
  "failure_class": "BIOLOGICAL_PLAUSIBILITY_FAILURE",
  "failure_action": "REVISE (Mechanism Reframing) or KILL",
  "escalation_triggered": false
}
```

**Delivery guarantee:** At-least-once. Ordering per workflow within a stage.

**Idempotency:** `(workflow_id, candidate_id, gate_id, stage)`.

---

### 2.5 ArtifactCreated

| Field | Value |
|-------|-------|
| **Event Type** | `artifact.created` |
| **Producer** | Artifact Registry |
| **Consumer(s)** | Audit Service, Stage Router, Certification Engine |
| **Trigger** | Validated artifact stored (07 contract compliance confirmed) |

**Payload:**
```json
{
  "artifact_id": "string (UUID)",
  "artifact_type": "evidence_map",
  "schema_version": "1.0",
  "producer_team": "Literature Intelligence Team",
  "producer_agent": "Evidence Extractor",
  "artifact_hash": "sha256:abc123...",
  "size_bytes": 45800,
  "validation_passed": true
}
```

**Delivery guarantee:** At-least-once. Ordering per workflow.

**Idempotency:** `artifact_id` is globally unique — duplicate delivery is handled by artifact ID deduplication.

**Version compatibility:** `event_version: "1.0"`. Artifact `schema_version` tracked independently in payload.

---

### 2.6 ReviewRequested

| Field | Value |
|-------|-------|
| **Event Type** | `review.requested` |
| **Producer** | Review Queue |
| **Consumer(s)** | Notification Service, Audit Service, Escalation Service |
| **Trigger** | Candidate submitted for human scientific review (09 §3 trigger activated) |

**Payload:**
```json
{
  "review_id": "string (UUID)",
  "review_type": "SCIENTIFIC_REVIEW",
  "trigger": "NOVEL_MECHANISM_WEAK_EVIDENCE",
  "priority": "HIGH",
  "stage": "MECHANISM_VALIDATION",
  "assigned_to": "HUMAN_SCIENTIFIC_AUTHORITY",
  "sla_hours": 72,
  "sla_deadline": "2026-07-13T10:00:00Z",
  "escalation_timeout": "2026-07-11T10:00:00Z"
}
```

**Delivery guarantee:** At-least-once. Strict ordering per workflow.

**Idempotency:** `review_id` is globally unique.

**Retry policy:** Producer retries 5 times (notification criticality). Dead-letter after 1 hour — Escalation Service checks for undelivered reviews on HL-02 timeout.

---

### 2.7 EscalationRaised

| Field | Value |
|-------|-------|
| **Event Type** | `escalation.raised` |
| **Producer** | Escalation Service |
| **Consumer(s)** | Notification Service, Audit Service, Review Queue |
| **Trigger** | Escalation condition met (16B matrix trigger) |

**Payload:**
```json
{
  "escalation_id": "string (UUID)",
  "trigger": "RL-04_THRESHOLD",
  "source_stage": "EVIDENCE_REVIEW",
  "target_authority": "HUMAN_SCIENTIFIC_AUTHORITY",
  "sla_hours": 72,
  "sla_deadline": "2026-07-13T10:00:00Z",
  "timeout_hours": 24,
  "timeout_deadline": "2026-07-11T10:00:00Z",
  "context": {
    "contradiction_count": 3,
    "conflicting_engines": ["TDC", "TxGNN"],
    "gate_results": { "QG-07": "FAIL" }
  }
}
```

**Delivery guarantee:** At-least-once. Strict ordering per workflow.

**Idempotency:** `escalation_id` is globally unique.

**Retry policy:** Producer retries 5 times. Dead-letter after 1 hour.

---

### 2.8 CertificationCompleted

| Field | Value |
|-------|-------|
| **Event Type** | `certification.completed` |
| **Producer** | Certification Engine |
| **Consumer(s)** | Audit Service, Notification Service |
| **Trigger** | Architecture certification evaluation completes (CERT-0003 criteria) |

**Payload:**
```json
{
  "certification_report_id": "string",
  "program_id": "PROGRAM-04",
  "verdict": "CONDITIONAL_PASS",
  "blockers_remaining": 2,
  "blockers": ["GAP-03", "CONTRA-03"],
  "resolved": ["GAP-01", "GAP-02", "GAP-04"],
  "evaluated_at": "2026-07-10T12:00:00Z",
  "evaluated_by": "CERTIFICATION_ENGINE"
}
```

**Delivery guarantee:** At-least-once. No ordering requirement (certification is independent of workflow execution).

**Idempotency:** `certification_report_id` is globally unique.

---

### 2.9 PolicyViolationDetected

| Field | Value |
|-------|-------|
| **Event Type** | `policy.violation_detected` |
| **Producer** | Policy Engine |
| **Consumer(s)** | Audit Service, Notification Service, Escalation Service |
| **Trigger** | Governance limit violated (hard or soft, 15) |

**Payload:**
```json
{
  "violation_id": "string (UUID)",
  "limit_id": "WL-01",
  "severity": "HARD",
  "current_value": 6,
  "limit_value": 5,
  "workflow_id": "string",
  "candidate_id": "string",
  "stage": "REVISE",
  "action_taken": "POLICY_ABORT → KILL",
  "override_requested": false
}
```

**Delivery guarantee:** At-least-once. Strict ordering per workflow.

**Idempotency:** `violation_id` is globally unique.

**Retry policy:** Hard limit violations: 5 retries. Soft limit violations: 3 retries.

---

## 3. Event Consumer Matrix

| Event | Audit Service | Stage Router | Gate Engine | Policy Engine | Notification Service | Review Queue | Escalation Service | Certification Engine |
|-------|:-----------:|:-----------:|:---------:|:-----------:|:------------------:|:----------:|:----------------:|:------------------:|
| StageEntered | ✅ | — | ✅ | ✅ | ✅ | — | — | — |
| StageCompleted | ✅ | — | — | — | ✅ | — | — | ✅ |
| GatePassed | ✅ | ✅ | — | — | — | — | — | ✅ |
| GateFailed | ✅ | ✅ | — | — | ✅ | — | — | — |
| ArtifactCreated | ✅ | ✅ | — | — | — | — | — | ✅ |
| ReviewRequested | ✅ | — | — | — | ✅ | — | ✅ | — |
| EscalationRaised | ✅ | — | — | — | ✅ | ✅ | — | — |
| CertificationCompleted | ✅ | — | — | — | ✅ | — | — | — |
| PolicyViolationDetected | ✅ | — | — | — | ✅ | — | ✅ | — |

---

## 4. Event Ordering Guarantees

Within a single workflow:

```
StageEntered(INTAKE)
  → StageCompleted(INTAKE)
    → StageEntered(NORMALIZATION)
      → ArtifactCreated(normalized_context.json)
      → StageCompleted(NORMALIZATION)
        → StageEntered(DISCOVERY)
          → ArtifactCreated(evidence_map.json)
          → ArtifactCreated(traditional_evidence.json)
          → ...
          → GatePassed(QG-03)
          → GatePassed(QG-04)
          → GatePassed(QG-05)
          → StageCompleted(DISCOVERY)
            → StageEntered(EVIDENCE_REVIEW)
              → GateFailed(QG-07)
                → EscalationRaised(RL-04_THRESHOLD)
                  → ReviewRequested(CONTRADICTION)
```

Events within a stage (e.g., multiple `ArtifactCreated` in DISCOVERY) are partially ordered — artifacts from parallel engines may arrive in any sequence. Stage completion events (`StageCompleted`, `StageEntered`) provide ordering barriers.

---

## 5. Dead-Letter Handling

| Failure Scenario | Handling |
|-----------------|----------|
| Consumer unreachable (503) | Producer retries per event retry policy; event dead-letters after timeout |
| Consumer rejects event (400) | Event logged to dead-letter queue; Audit Service records rejection |
| Schema version mismatch | Event dead-lettered; producer alerted via Notification Service |
| Dead-letter queue full | Oldest events evicted (FIFO); Audit Service records eviction |

---

## 6. Version Compatibility

| Change Type | Event Version | Consumer Behavior |
|------------|:------------:|-------------------|
| New optional field added | MINOR bump | Old consumers ignore unknown field |
| New required field added | MAJOR bump | Old consumers reject event → dead-letter |
| Field removed | MAJOR bump | Old consumers reject event |
| Field type changed | MAJOR bump | Old consumers reject event |
| New event type added | N/A | Old consumers ignore unknown event type |

**Rule:** Producers emit the latest event version they support. Consumers SHALL process events at their declared compatible version range (`>=1.0.0 <2.0.0`).

---

## 7. Cross-References

| This Spec (§) | References | 
|---------------|-----------|
| §1 Event principles | 00 §"LangGraph Runtime Architecture" (event-driven control plane) |
| §2.1 StageEntered | 05 workflow states, 16 §2 stage definitions |
| §2.2 StageCompleted | 05 allowed transitions, 16 §2 exit logic |
| §2.3 GatePassed | 06 quality gates, 16 §3 gate bindings |
| §2.4 GateFailed | 06 gate failure actions, 16 §5 failure routing |
| §2.5 ArtifactCreated | 07 artifact contracts |
| §2.6 ReviewRequested | 09 §3 human-in-the-loop triggers, 15 §HL |
| §2.7 EscalationRaised | 16B escalation matrix, 15 §HL |
| §2.8 CertificationCompleted | CERT-0003 certification criteria |
| §2.9 PolicyViolationDetected | 15 governance limits, 09 execution governance |
| §3 Consumer matrix | 17 API contracts (service definitions) |
| §4 Event ordering | 16 §4 transition matrix |
| §5 Dead-letter | 02 §9 availability and recovery |
| §6 Versioning | 18 §12 (adapter versioning — consistent approach) |

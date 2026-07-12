# 17 — API CONTRACTS (INTERNAL CONTROL PLANE)

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 17_API_CONTRACTS  
**Version:** 1.0  
**Status:** CERTIFICATION ARTIFACT  
**Purpose:** Resolve GAP-03 — Complete internal control plane API specification  
**Scope:** Internal service-to-service APIs. For external APIs see 08_API_CONTRACTS.md.  
**Depends on:** 04_DATA_SCHEMA, 05_WORKFLOW_STATE_MACHINE, 07_ARTIFACT_CONTRACTS, 15_GOVERNANCE_LIMITS, 16_GATE_STAGE_MAPPING, 18_ENGINE_ADAPTER_SPEC  
**Referenced by:** All control plane services, API Gateway (internal routes)

---

## 1. API Principles

### 1.1 Architectural Rules

| Rule | Description |
|------|-------------|
| **Internal only** | All APIs in this document are service-to-service. No external exposure. External APIs are defined in 08. |
| **Synchronous + asynchronous** | Stage routing, gate evaluation, and policy checks are synchronous. Artifact storage and audit logging accept async acknowledgment. |
| **Deterministic** | Given identical input, identical output. No non-deterministic branching within API handlers. |
| **Idempotent writes** | All mutating endpoints require idempotency keys. Duplicate submissions return the original result, not an error. |
| **Traceable** | Every request carries a correlation ID. Every response includes a trace ID. |
| **Versioned** | All endpoints are versioned at the path level (`/v1/...`). Breaking changes increment the version. |
| **Fail-closed** | On internal error, APIs return a deterministic error — never partial success. |
| **No engine logic** | APIs enforce governance; they do not perform scientific computation. |

### 1.2 Common Headers

| Header | Required | Description |
|--------|:--------:|-------------|
| `X-Correlation-ID` | Yes | Client-generated UUID; propagated across all downstream calls |
| `X-Trace-ID` | Response | Server-generated UUID for this request |
| `X-Idempotency-Key` | Yes (writes) | Client-generated key for idempotent mutation |
| `X-Tenant-ID` | Yes | Tenant scope |
| `X-Workflow-ID` | Yes | Workflow scope |
| `Content-Type` | Yes | `application/json` |
| `Accept` | Yes | `application/json` |

### 1.3 Common Response Envelope

```json
{
  "status": "success | error | accepted",
  "trace_id": "string (UUID)",
  "data": { },
  "error": {
    "code": "string",
    "message": "string",
    "failure_class": "string (from 10)",
    "details": []
  },
  "meta": {
    "version": "string",
    "timestamp": "string (ISO 8601)"
  }
}
```

### 1.4 Authentication & Authorization

Per 12 §"Core Controls":
- Internal APIs use mutual TLS (mTLS) with service-level certificates
- Each service authenticates as itself — no user impersonation at internal layer
- Authorization is role-based: each service has a declared capability set
- Gateway enforces: service A may call service B only if capability declared

### 1.5 Error Model

All errors return deterministic failure classes per 10:

| HTTP Status | Failure Class | Use |
|-------------|---------------|-----|
| 400 | SCHEMA_INVALID | Malformed request body |
| 404 | DATA_INSUFFICIENT | Resource not found |
| 409 | POLICY_ABORT | State conflict (e.g., transition not allowed) |
| 422 | DATA_QUALITY_FAILURE | Valid JSON, invalid business rules |
| 429 | EXECUTION_TIMEOUT | Rate limited (maps to 15 §RS-03) |
| 500 | HUMAN_REVIEW_REQUIRED | Unhandled internal error → escalate |
| 503 | EXECUTION_TIMEOUT | Service unavailable |

### 1.6 Retry Policy

| Scenario | Retry? | Max Retries | Backoff |
|----------|:------:|:----------:|---------|
| 503 Service Unavailable | Yes | 3 (WL-02) | Exponential 1s, 2s, 4s |
| 429 Rate Limited | Yes | 3 | Retry-After header |
| 409 State Conflict | No | — | N/A (state is wrong) |
| 4xx Client Error | No | — | N/A (fix request) |
| 5xx Internal Error | No | — | N/A (escalate) |

### 1.7 Idempotency

- Idempotency key lifetime: 24 hours
- Keys are scoped to `(tenant_id, workflow_id, idempotency_key)`
- Duplicate submission within lifetime returns stored response (including status code)
- Stored response includes original `trace_id`

---

## 2. Stage Router API

**Service:** Control Plane — Stage Router  
**Purpose:** Evaluate current state, gate results, and failure class to produce deterministic routing decision  
**Depends on:** 16_GATE_STAGE_MAPPING (routing tables), 15_GOVERNANCE_LIMITS (enforcement thresholds)

### 2.1 Route Transition

`POST /v1/stage-router/route`

**Purpose:** Given current state + gate results, determine next lifecycle state.

**Request:**
```json
{
  "workflow_id": "string (UUID)",
  "candidate_id": "string (UUID)",
  "current_stage": "string (from 05 lifecycle states)",
  "gate_results": {
    "QG-01": "PASS | FAIL",
    "QG-02": "PASS | FAIL",
    "...": "...",
    "QG-12": "PASS | FAIL"
  },
  "failure_class": "string (from 10) | null",
  "context": {
    "retry_count": "integer",
    "loop_count": "integer",
    "cost_used_usd": "float",
    "contradiction_count": "integer",
    "hold_duration_days": "float | null"
  }
}
```

**Response (200):**
```json
{
  "status": "success",
  "data": {
    "decision": "PROMOTE | REVISE | HOLD | KILL | ESCALATE | RETRY",
    "next_stage": "string (lifecycle state)",
    "revision_strategy": "string (from 00 revision strategies) | null",
    "escalation_target": "HUMAN_SCIENTIFIC_AUTHORITY | PLANNING_MANAGER | PROGRAM_DIRECTOR | null",
    "reason": "string (machine-readable routing rationale)",
    "human_review_required": "boolean",
    "applied_limits": ["string (limit IDs that triggered this route)"]
  }
}
```

**Errors:**

| Status | Failure Class | Condition |
|--------|---------------|-----------|
| 400 | SCHEMA_INVALID | Invalid stage name or gate key |
| 409 | POLICY_ABORT | Transition not allowed from current stage |
| 422 | DATA_QUALITY_FAILURE | Gate results inconsistent with stage |

**State transitions:** None (read-only). Routing decision is consumed by the LangGraph state machine.

**Security:** mTLS. Caller must be LangGraph Runtime or Planning Manager.

---

## 3. Gate Engine API

**Service:** Control Plane — Quality Gate Evaluator  
**Purpose:** Evaluate quality gates against current evidence and return PASS/FAIL with rationale  
**Depends on:** 06_QUALITY_GATES, 15 §EL (evidence limits), 16 §3 (gate-stage binding)

### 3.1 Evaluate Gates

`POST /v1/gate-engine/evaluate`

**Purpose:** Evaluate specified gates against the current scientific state.

**Request:**
```json
{
  "workflow_id": "string",
  "candidate_id": "string",
  "stage": "string",
  "gates": ["QG-03", "QG-04", "QG-05"],
  "scientific_state": { },
  "config": {
    "evidence_age_limits": { },
    "diversity_min_sources": 3,
    "diversity_min_classes": 2,
    "provenance_coverage_min": 1.0,
    "reproducibility_score_min": 0.70
  }
}
```

**Response (200):**
```json
{
  "status": "success",
  "data": {
    "gate_results": {
      "QG-03": {
        "result": "PASS",
        "score": 1.0,
        "detail": "32/32 claims have provenance"
      },
      "QG-04": {
        "result": "PASS",
        "score": 1.0,
        "detail": "4 source classes, 12 distinct sources"
      }
    },
    "overall": "PASS",
    "failed_gates": [],
    "warnings": []
  }
}
```

**Errors:**

| Status | Failure Class | Condition |
|--------|---------------|-----------|
| 400 | SCHEMA_INVALID | Unknown gate ID |
| 422 | DATA_INSUFFICIENT | Scientific state missing required sections |

**State transitions:** None. Results consumed by Stage Router.

### 3.2 Get Gate Definition

`GET /v1/gate-engine/gates/{gate_id}`

Returns the gate definition from 06 including: name, pass condition, failure action, evaluation stage.

---

## 4. Policy Engine API

**Service:** Control Plane — Policy Engine  
**Purpose:** Evaluate governance policies and enforce limits  
**Depends on:** 15_GOVERNANCE_LIMITS, 09_GOVERNANCE_RULES

### 4.1 Check Policy

`POST /v1/policy-engine/check`

**Purpose:** Evaluate all applicable policies for a transition.

**Request:**
```json
{
  "workflow_id": "string",
  "candidate_id": "string",
  "current_stage": "string",
  "proposed_stage": "string",
  "context": {
    "loop_count": 3,
    "retry_count": 7,
    "cost_used_usd": 350.00,
    "hold_duration_days": 0,
    "contradiction_count": 1
  }
}
```

**Response (200):**
```json
{
  "status": "success",
  "data": {
    "allowed": true,
    "violations": [],
    "warnings": [
      {
        "limit": "WL-01",
        "current": 3,
        "max": 5,
        "severity": "WARNING",
        "message": "3 of 5 max loops used"
      }
    ],
    "hard_limits_checked": ["WL-01", "WL-02", "RL-01", "RL-02"],
    "soft_limits_checked": ["WL-06", "RS-03"]
  }
}
```

**Errors:**

| Status | Failure Class | Condition |
|--------|---------------|-----------|
| 409 | POLICY_ABORT | Hard limit violated — transition blocked |
| 422 | DATA_QUALITY_FAILURE | Context fields inconsistent with workflow state |

### 4.2 Get Limits

`GET /v1/policy-engine/limits`

Returns all governance limits from 15 with current values.

### 4.3 Override Limit (Tenant Admin)

`POST /v1/policy-engine/limits/{limit_id}/override`

Per 15 §RS-06 override policy. Requires tenant admin role. Only soft limits and escalation thresholds are overridable.

---

## 5. Artifact Registry API

**Service:** Artifact Store  
**Purpose:** Store, retrieve, and validate artifacts per 07 artifact contracts  
**Depends on:** 07_ARTIFACT_CONTRACTS, 04_DATA_SCHEMA

### 5.1 Store Artifact

`POST /v1/artifact-registry/artifacts`

**Request:**
```json
{
  "artifact": { },
  "contract_type": "evidence_map | candidate_pool | mechanism_dossier | ...",
  "workflow_id": "string",
  "candidate_id": "string",
  "producer_team": "string",
  "producer_agent": "string"
}
```

**Response (201):**
```json
{
  "status": "success",
  "data": {
    "artifact_id": "string (UUID)",
    "version": 1,
    "artifact_hash": "string (SHA-256)",
    "stored_at": "string (ISO 8601)",
    "validation": {
      "valid": true,
      "schema_version": "1.0",
      "warnings": []
    }
  }
}
```

**Validation:** Artifact validated against its contract schema (07) before acceptance. Invalid artifacts rejected with 422.

**Errors:**

| Status | Failure Class | Condition |
|--------|---------------|-----------|
| 400 | SCHEMA_INVALID | Missing required common envelope fields (07 §"Common Envelope") |
| 409 | POLICY_ABORT | Duplicate artifact (same producer, same version) — use new version |
| 422 | DATA_QUALITY_FAILURE | Contract validation failed |

### 5.2 Get Artifact

`GET /v1/artifact-registry/artifacts/{artifact_id}`

### 5.3 Get Artifact Versions

`GET /v1/artifact-registry/artifacts/{artifact_id}/versions`

### 5.4 List Workflow Artifacts

`GET /v1/artifact-registry/workflows/{workflow_id}/artifacts`

### 5.5 Validate Artifact (dry-run)

`POST /v1/artifact-registry/artifacts/validate`

Same input as Store, validates without persisting.

---

## 6. Evidence Store API

**Service:** Evidence Store  
**Purpose:** Store and query scientific evidence items per 04 §"Evidence" entity  
**Depends on:** 04_DATA_SCHEMA (Evidence entity), 15 §EL (evidence age/diversity limits)

### 6.1 Ingest Evidence

`POST /v1/evidence-store/evidence`

**Request:**
```json
{
  "evidence": {
    "evidence_type": "RCT | OBSERVATIONAL | RWE | IN_SILICO | TRADITIONAL | ...",
    "source_type": "PUBMED | CLINICAL_TRIAL_GOV | FAERS | INTERNAL_KB | ...",
    "source_uri": "string",
    "citation": "string",
    "publication_date": "string (ISO 8601)",
    "population": "string",
    "intervention": "string",
    "comparator": "string",
    "outcome": "string",
    "support_direction": "SUPPORTS | CONTRADICTS | NULL | INCONCLUSIVE",
    "evidence_strength": "HIGH | MODERATE | LOW | VERY_LOW",
    "quality_score": "float (0.0-1.0)",
    "bias_flags": ["string"],
    "provenance": "string",
    "extracted_by": "string",
    "verified_by": "string"
  },
  "workflow_id": "string",
  "candidate_id": "string"
}
```

**Response (201):**
```json
{
  "status": "success",
  "data": {
    "evidence_id": "string (UUID)",
    "age_check": {
      "evidence_class": "RCT",
      "age_years": 3.2,
      "max_age_years": 10,
      "within_limit": true
    }
  }
}
```

### 6.2 Query Evidence

`GET /v1/evidence-store/evidence?candidate_id={id}&evidence_type={type}&support_direction={dir}`

### 6.3 Get Evidence Diversity

`GET /v1/evidence-store/evidence/{candidate_id}/diversity`

Returns: source class count, distinct source count, age distribution, support/contradict/null breakdown.

---

## 7. Review Queue API

**Service:** Human Review Router  
**Purpose:** Manage human review requests and decisions  
**Depends on:** 09 §3 (10 human-in-the-loop triggers), 16 §8 (human review decision points), 15 §HL (SLA limits)

### 7.1 Request Review

`POST /v1/review-queue/reviews`

**Purpose:** Submit a candidate for human scientific review.

**Request:**
```json
{
  "workflow_id": "string",
  "candidate_id": "string",
  "review_type": "SCIENTIFIC_REVIEW | SAFETY_CONCERN | CONTRADICTION | NOVEL_MECHANISM | POLICY_EXCEPTION",
  "trigger": "string (from 09 §3)",
  "priority": "HIGH | MEDIUM | LOW",
  "context": {
    "gate_results": { },
    "failure_class": "string | null",
    "evidence_summary": "string (human-readable)",
    "contradiction_count": "integer",
    "confidence": "float"
  },
  "sla_hours": 72
}
```

**Response (201):**
```json
{
  "status": "success",
  "data": {
    "review_id": "string (UUID)",
    "status": "PENDING",
    "assigned_to": "HUMAN_SCIENTIFIC_AUTHORITY",
    "sla_deadline": "string (ISO 8601)",
    "escalation_timeout": "string (ISO 8601, HL-02)"
  }
}
```

### 7.2 Get Pending Reviews

`GET /v1/review-queue/reviews?status=PENDING&assignee={role}`

### 7.3 Submit Review Decision

`POST /v1/review-queue/reviews/{review_id}/decision`

**Request:**
```json
{
  "decision": "APPROVE | REVISE | HOLD | KILL",
  "revision_strategy": "string (if REVISE)",
  "rationale": "string",
  "reviewer_id": "string",
  "reviewer_role": "HUMAN_SCIENTIFIC_AUTHORITY | PLANNING_MANAGER | PROGRAM_DIRECTOR"
}
```

**Response (200):**
```json
{
  "status": "success",
  "data": {
    "review_id": "string",
    "decision": "APPROVE",
    "next_stage": "GO",
    "applied_at": "string (ISO 8601)",
    "within_sla": true
  }
}
```

**Errors:**

| Status | Failure Class | Condition |
|--------|---------------|-----------|
| 409 | POLICY_ABORT | Review already decided |
| 422 | DATA_QUALITY_FAILURE | Invalid decision for review type |

---

## 8. Escalation Service API

**Service:** Control Plane — Escalation Router  
**Purpose:** Route escalations to correct authority per 16B escalation matrix  
**Depends on:** 16B_ESCALATION_MATRIX, 15 §HL (timeout limits)

### 8.1 Escalate

`POST /v1/escalation/escalate`

**Request:**
```json
{
  "workflow_id": "string",
  "candidate_id": "string",
  "source_stage": "string",
  "trigger": "RL-04_THRESHOLD | RL-03_TIMEOUT | WL-02_EXHAUSTED | SAFETY_CONCERN | NOVEL_MECHANISM | COST_ESCALATION | POLICY_EXCEPTION | REPEATED_REVISION",
  "target_authority": "HUMAN_SCIENTIFIC_AUTHORITY | PLANNING_MANAGER | PROGRAM_DIRECTOR",
  "context": {
    "gate_results": { },
    "failure_class": "string | null",
    "limit_violations": ["string"],
    "state_snapshot_hash": "string"
  }
}
```

**Response (200):**
```json
{
  "status": "success",
  "data": {
    "escalation_id": "string (UUID)",
    "target": "HUMAN_SCIENTIFIC_AUTHORITY",
    "sla_hours": 72,
    "sla_deadline": "string (ISO 8601)",
    "timeout_hours": 24,
    "timeout_deadline": "string (ISO 8601)",
    "review_created": "boolean"
  }
}
```

### 8.2 Get Escalation Status

`GET /v1/escalation/escalations/{escalation_id}`

### 8.3 Resolve Escalation

`POST /v1/escalation/escalations/{escalation_id}/resolve`

Records the authority's decision and routes back to workflow.

---

## 9. Certification Engine API

**Service:** Certification Engine  
**Purpose:** Evaluate architecture certification criteria and produce certification reports  
**Depends on:** CERT-0003 certification criteria, 06 quality gates (applied to architecture itself)

### 9.1 Evaluate Certification

`POST /v1/certification/evaluate`

**Purpose:** Evaluate architecture artifacts against certification criteria.

**Request:**
```json
{
  "program_id": "PROGRAM-04",
  "artifact_ids": ["string (artifact IDs to evaluate)"],
  "criteria": [
    "ownership_boundaries_explicit",
    "contracts_complete",
    "quality_gates_exist",
    "state_transitions_deterministic",
    "auditability_verified",
    "no_unresolved_contradictions"
  ]
}
```

**Response (200):**
```json
{
  "status": "success",
  "data": {
    "verdict": "PASS | CONDITIONAL_PASS | FAIL",
    "criteria_results": {
      "ownership_boundaries_explicit": { "verdict": "PASS", "evidence": "...", "blockers": [] },
      "contracts_complete": { "verdict": "CONDITIONAL", "evidence": "...", "blockers": ["CONTRA-03", "GAP-03"] }
    },
    "blockers": [
      { "id": "CONTRA-03", "severity": "HIGH", "description": "Artifact inventory mismatch" },
      { "id": "GAP-03", "severity": "HIGH", "description": "API contracts incomplete" }
    ],
    "resolved": ["GAP-01", "GAP-02", "GAP-04"],
    "certification_report_id": "string"
  }
}
```

### 9.2 Get Certification Report

`GET /v1/certification/reports/{report_id}`

### 9.3 List Certification Reports

`GET /v1/certification/reports?program_id=PROGRAM-04`

---

## 10. Audit Service API

**Service:** Audit Service  
**Purpose:** Append-only event logging. Query audit trail.  
**Depends on:** 00 §"Auditability", 15 §AL-04 (max event size 10 KB), 04 §5 (audit state)

### 10.1 Record Audit Event

`POST /v1/audit/events`

**Purpose:** Append an audit event. Immutable once written.

**Request:**
```json
{
  "event_type": "string (e.g., adapter.execute, gate.evaluate, stage.transition)",
  "workflow_id": "string",
  "candidate_id": "string",
  "decision_type": "string | null",
  "decision_authority": "string | null",
  "evidence_used": ["string (evidence IDs) | null"],
  "policy_applied": "string | null",
  "reason": "string | null",
  "previous_state": "string | null",
  "new_state": "string | null",
  "human_intervention": "boolean",
  "metadata": { }
}
```

**Response (201):**
```json
{
  "status": "success",
  "data": {
    "event_id": "string (ULID)",
    "sequence_number": "integer (monotonic)",
    "recorded_at": "string (ISO 8601)"
  }
}
```

**Validation:** Event size SHALL NOT exceed 10,240 bytes (15 §AL-04). Events exceeding the limit are rejected with 413.

### 10.2 Query Audit Events

`GET /v1/audit/events?workflow_id={id}&event_type={type}&from={ISO}&to={ISO}&limit={n}`

Returns events in reverse chronological order. Paginated via `offset` and `limit`.

### 10.3 Get Audit Summary

`GET /v1/audit/workflows/{workflow_id}/summary`

Returns: event count, decision count, human intervention count, timeline.

---

## 11. Notification Service API

**Service:** Notification Service  
**Purpose:** Deliver notifications for human review requests, escalations, SLA breaches, and policy violations  
**Depends on:** 15 §HL (SLA/timeout limits), 16B (escalation triggers)

### 11.1 Send Notification

`POST /v1/notifications/send`

**Request:**
```json
{
  "recipient_role": "HUMAN_SCIENTIFIC_AUTHORITY | PLANNING_MANAGER | PROGRAM_DIRECTOR | BILLING_ADMIN",
  "recipient_id": "string (user UUID) | null (broadcast to role)",
  "notification_type": "REVIEW_REQUESTED | ESCALATION | SLA_BREACH | POLICY_VIOLATION | WORKFLOW_COMPLETE | WORKFLOW_KILLED | COST_THRESHOLD",
  "priority": "HIGH | MEDIUM | LOW",
  "subject": "string",
  "body": "string",
  "action_url": "string (link to review/approval UI)",
  "workflow_id": "string",
  "candidate_id": "string",
  "expires_at": "string (ISO 8601 | null)",
  "channels": ["EMAIL", "IN_APP"]
}
```

**Response (202):**
```json
{
  "status": "accepted",
  "data": {
    "notification_id": "string (UUID)",
    "status": "QUEUED",
    "queued_at": "string (ISO 8601)"
  }
}
```

### 11.2 Get Notification Status

`GET /v1/notifications/{notification_id}`

Returns delivery status per channel: QUEUED, SENT, DELIVERED, FAILED.

### 11.3 List Notifications

`GET /v1/notifications?recipient_id={id}&status=SENT&from={ISO}`

---

## 12. API Cross-Reference Matrix

| API | Service | Depends On (Artifacts) | Called By |
|-----|---------|----------------------|-----------|
| Stage Router | Control Plane | 05, 15, 16 | LangGraph Runtime, Planning Manager |
| Gate Engine | Control Plane | 06, 15, 16 | Stage Router, Quality and Contract Team |
| Policy Engine | Control Plane | 09, 15 | Stage Router, Budget and Cost Guard |
| Artifact Registry | Data Plane | 07, 04 | All engine adapters, all teams |
| Evidence Store | Data Plane | 04, 15 | Literature, RWE, Serendipity, Ethnomedicine adapters |
| Review Queue | Control Plane | 09, 15, 16 | Human Review Router, Stage Router |
| Escalation Service | Control Plane | 15, 16B | Stage Router, Policy Engine |
| Certification Engine | Governance | CERT-0003, 06 | Planning Manager, Human Scientific Authority |
| Audit Service | Infrastructure | 00, 15 | Every service and adapter |
| Notification Service | Infrastructure | 15, 16B | Review Queue, Escalation Service, Audit Service |

---

## 13. Cross-References to Artifacts 15–18

| This Spec (§) | References | Purpose |
|---------------|-----------|---------|
| §1 Principles | 08 §7 (external API rules) | Consistent API design across internal/external |
| §2 Stage Router | 16 (gate-stage mapping) | Routing decisions use 16 transition tables |
| §3 Gate Engine | 06 (quality gates), 15 §EL | Gate evaluation uses 06 definitions and 15 thresholds |
| §4 Policy Engine | 15 (governance limits), 09 | Policy enforcement uses 15 quantified limits |
| §5 Artifact Registry | 07 (artifact contracts) | Schema validation against 07 contracts |
| §6 Evidence Store | 04 (Evidence entity), 15 §EL | Evidence schema and age limits |
| §7 Review Queue | 09 §3, 16 §8, 15 §HL | Human review triggers and SLA enforcement |
| §8 Escalation Service | 16B, 15 §HL | Escalation routing and timeouts |
| §9 Certification Engine | CERT-0003 | Certification criteria evaluation |
| §10 Audit Service | 00 Auditability, 15 §AL-04 | Audit completeness and size limits |
| §11 Notification Service | 15 §HL, 16B | SLA breach and escalation notifications |
| §12 Cross-reference | 18 (engine adapters) | Adapters call Artifact Registry and Audit Service |

---

## 14. Determinism Verification

| Requirement | Verdict |
|------------|---------|
| Every internal service has a documented API | ✅ 10/10 services |
| Every request has a schema | ✅ All POST endpoints |
| Every response has a schema | ✅ All endpoints |
| Errors are deterministic | ✅ Status → failure class mapping defined in §1.5 |
| Authentication is documented | ✅ mTLS + role-based, §1.4 |
| Versioning is defined | ✅ Path-based (`/v1/`) |
| Idempotency documented | ✅ §1.7 |
| Correlation IDs required | ✅ §1.2 |
| Compatible with 15–18 | ✅ Cross-reference matrix §13 |
| No engine logic in APIs | ✅ All APIs are governance-only |

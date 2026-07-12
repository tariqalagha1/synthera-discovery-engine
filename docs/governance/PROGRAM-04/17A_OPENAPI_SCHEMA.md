# 17A — OPENAPI SCHEMA REFERENCE

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 17A_OPENAPI_SCHEMA  
**Version:** 1.0  
**Status:** CERTIFICATION ARTIFACT  
**Companion to:** 17_API_CONTRACTS.md  
**Purpose:** Machine-readable endpoint definitions, schemas, status codes, and examples

---

## 1. OpenAPI Metadata

```yaml
openapi: 3.1.0
info:
  title: Discovery Engine — Internal Control Plane API
  version: 1.0.0
  description: >
    Service-to-service API for the LangGraph control plane and
    governance layer. External APIs defined separately in 08_API_CONTRACTS.md.
servers:
  - url: https://control-plane.internal/v1
    description: Internal control plane (mTLS only)
```

---

## 2. Common Schemas

### CommonResponse

```yaml
CommonResponse:
  type: object
  required: [status, trace_id]
  properties:
    status:
      type: string
      enum: [success, error, accepted]
    trace_id:
      type: string
      format: uuid
    data:
      type: object
    error:
      $ref: '#/components/schemas/ApiError'
    meta:
      $ref: '#/components/schemas/ResponseMeta'
```

### ApiError

```yaml
ApiError:
  type: object
  required: [code, message, failure_class]
  properties:
    code:
      type: string
      example: "SCHEMA_INVALID"
    message:
      type: string
      example: "gate_results missing required key: QG-01"
    failure_class:
      type: string
      enum: [DATA_INSUFFICIENT, DATA_QUALITY_FAILURE, SCHEMA_INVALID, PROVENANCE_MISSING, MODEL_LOW_CONFIDENCE, BIOLOGICAL_PLAUSIBILITY_FAILURE, SAFETY_REJECTION, CROSS_ENGINE_CONFLICT, CONTRADICTORY_EVIDENCE, REPRODUCIBILITY_FAILURE, EXECUTION_TIMEOUT, COST_LIMIT_EXCEEDED, POLICY_ABORT, HUMAN_REVIEW_REQUIRED]
    details:
      type: array
      items:
        type: object
        properties:
          field: { type: string }
          issue: { type: string }
```

### ResponseMeta

```yaml
ResponseMeta:
  type: object
  properties:
    version:
      type: string
      example: "1.0.0"
    timestamp:
      type: string
      format: date-time
```

---

## 3. Stage Router Endpoints

### POST /stage-router/route

```yaml
/stage-router/route:
  post:
    summary: Determine next lifecycle state
    operationId: routeTransition
    tags: [Stage Router]
    parameters:
      - $ref: '#/components/parameters/CorrelationId'
      - $ref: '#/components/parameters/TenantId'
      - $ref: '#/components/parameters/WorkflowId'
      - $ref: '#/components/parameters/IdempotencyKey'
    requestBody:
      required: true
      content:
        application/json:
          schema:
            $ref: '#/components/schemas/RouteRequest'
          example:
            workflow_id: "550e8400-e29b-41d4-a716-446655440000"
            candidate_id: "660e8400-e29b-41d4-a716-446655440001"
            current_stage: "EVIDENCE_REVIEW"
            gate_results:
              QG-03: "PASS"
              QG-04: "PASS"
              QG-05: "PASS"
              QG-07: "PASS"
            failure_class: null
            context:
              retry_count: 1
              loop_count: 0
              cost_used_usd: 45.50
              contradiction_count: 1
              hold_duration_days: null
    responses:
      '200':
        description: Routing decision
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/RouteResponse'
      '400':
        description: Invalid stage name or gate key
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CommonResponse'
      '409':
        description: Transition not allowed from current stage
      '422':
        description: Gate results inconsistent with stage
```

### RouteRequest

```yaml
RouteRequest:
  type: object
  required: [workflow_id, candidate_id, current_stage, gate_results]
  properties:
    workflow_id:
      type: string
      format: uuid
    candidate_id:
      type: string
      format: uuid
    current_stage:
      type: string
      enum: [INTAKE, NORMALIZATION, DISCOVERY, EVIDENCE_REVIEW, MECHANISM_VALIDATION, EXPERIMENTAL_READINESS, TRANSLATIONAL_REVIEW, RANKING, SCIENTIFIC_REVIEW, GO, REVISE, HOLD, KILL, COMPLETE, POST_MARKET_MONITORING]
    gate_results:
      type: object
      patternProperties:
        "^QG-(0[1-9]|1[0-2])$":
          type: string
          enum: [PASS, FAIL]
      minProperties: 1
    failure_class:
      type: string
      enum: [DATA_INSUFFICIENT, DATA_QUALITY_FAILURE, SCHEMA_INVALID, PROVENANCE_MISSING, MODEL_LOW_CONFIDENCE, BIOLOGICAL_PLAUSIBILITY_FAILURE, SAFETY_REJECTION, CROSS_ENGINE_CONFLICT, CONTRADICTORY_EVIDENCE, REPRODUCIBILITY_FAILURE, EXECUTION_TIMEOUT, COST_LIMIT_EXCEEDED, POLICY_ABORT, HUMAN_REVIEW_REQUIRED]
      nullable: true
    context:
      $ref: '#/components/schemas/RoutingContext'
```

### RoutingContext

```yaml
RoutingContext:
  type: object
  properties:
    retry_count:
      type: integer
      minimum: 0
    loop_count:
      type: integer
      minimum: 0
    cost_used_usd:
      type: number
      minimum: 0
    contradiction_count:
      type: integer
      minimum: 0
    hold_duration_days:
      type: number
      nullable: true
```

### RouteResponse

```yaml
RouteResponse:
  type: object
  properties:
    decision:
      type: string
      enum: [PROMOTE, REVISE, HOLD, KILL, ESCALATE, RETRY]
    next_stage:
      type: string
      enum: [INTAKE, NORMALIZATION, DISCOVERY, EVIDENCE_REVIEW, MECHANISM_VALIDATION, EXPERIMENTAL_READINESS, TRANSLATIONAL_REVIEW, RANKING, SCIENTIFIC_REVIEW, GO, REVISE, HOLD, KILL, COMPLETE, POST_MARKET_MONITORING]
    revision_strategy:
      type: string
      nullable: true
    escalation_target:
      type: string
      enum: [HUMAN_SCIENTIFIC_AUTHORITY, PLANNING_MANAGER, PROGRAM_DIRECTOR]
      nullable: true
    reason:
      type: string
    human_review_required:
      type: boolean
    applied_limits:
      type: array
      items:
        type: string
```

---

## 4. Gate Engine Endpoints

### POST /gate-engine/evaluate

```yaml
/gate-engine/evaluate:
  post:
    summary: Evaluate quality gates
    operationId: evaluateGates
    tags: [Gate Engine]
    parameters:
      - $ref: '#/components/parameters/CorrelationId'
      - $ref: '#/components/parameters/TenantId'
      - $ref: '#/components/parameters/WorkflowId'
    requestBody:
      required: true
      content:
        application/json:
          schema:
            $ref: '#/components/schemas/GateEvalRequest'
    responses:
      '200':
        description: Gate evaluation results
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/GateEvalResponse'
```

### GateEvalRequest

```yaml
GateEvalRequest:
  type: object
  required: [workflow_id, candidate_id, stage, gates, scientific_state]
  properties:
    workflow_id: { type: string, format: uuid }
    candidate_id: { type: string, format: uuid }
    stage:
      type: string
      enum: [INTAKE, NORMALIZATION, DISCOVERY, EVIDENCE_REVIEW, MECHANISM_VALIDATION, EXPERIMENTAL_READINESS, TRANSLATIONAL_REVIEW, RANKING, SCIENTIFIC_REVIEW]
    gates:
      type: array
      items:
        type: string
        pattern: "^QG-(0[1-9]|1[0-2])$"
      minItems: 1
    scientific_state:
      type: object
    config:
      $ref: '#/components/schemas/GateConfig'
```

### GateConfig

```yaml
GateConfig:
  type: object
  properties:
    evidence_age_limits:
      type: object
    diversity_min_sources:
      type: integer
      default: 3
    diversity_min_classes:
      type: integer
      default: 2
    provenance_coverage_min:
      type: number
      default: 1.0
    reproducibility_score_min:
      type: number
      default: 0.70
```

### GateEvalResponse

```yaml
GateEvalResponse:
  type: object
  properties:
    gate_results:
      type: object
      additionalProperties:
        type: object
        properties:
          result:
            type: string
            enum: [PASS, FAIL]
          score:
            type: number
          detail:
            type: string
    overall:
      type: string
      enum: [PASS, FAIL]
    failed_gates:
      type: array
      items: { type: string }
    warnings:
      type: array
      items: { type: string }
```

---

## 5. Policy Engine Endpoints

### POST /policy-engine/check

```yaml
/policy-engine/check:
  post:
    summary: Check governance limits for a proposed transition
    operationId: checkPolicy
    tags: [Policy Engine]
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            required: [workflow_id, candidate_id, current_stage, proposed_stage, context]
            properties:
              workflow_id: { type: string, format: uuid }
              candidate_id: { type: string, format: uuid }
              current_stage: { type: string }
              proposed_stage: { type: string }
              context:
                type: object
                properties:
                  loop_count: { type: integer }
                  retry_count: { type: integer }
                  cost_used_usd: { type: number }
                  hold_duration_days: { type: number }
                  contradiction_count: { type: integer }
    responses:
      '200':
        description: Policy check result
        content:
          application/json:
            schema:
              type: object
              properties:
                allowed: { type: boolean }
                violations:
                  type: array
                  items:
                    type: object
                    properties:
                      limit: { type: string }
                      current: { type: number }
                      max: { type: number }
                      severity: { type: string, enum: [HARD, SOFT, WARNING, ESCALATION] }
                      message: { type: string }
                warnings:
                  type: array
                  items: { type: object }
                hard_limits_checked: { type: array, items: { type: string } }
                soft_limits_checked: { type: array, items: { type: string } }
      '409':
        description: Hard limit violation — transition blocked
```

---

## 6. Artifact Registry Endpoints

### POST /artifact-registry/artifacts

```yaml
/artifact-registry/artifacts:
  post:
    summary: Store a validated artifact
    operationId: storeArtifact
    tags: [Artifact Registry]
    parameters:
      - $ref: '#/components/parameters/IdempotencyKey'
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            required: [artifact, contract_type, workflow_id, candidate_id, producer_team, producer_agent]
            properties:
              artifact: { type: object }
              contract_type:
                type: string
                enum: [intake_hypothesis, normalized_context, evidence_map, traditional_evidence, candidate_pool, rwe_signals, serendipity_signals, graph_predictions, mechanism_dossier, molecular_safety_profile, translational_readiness, ranked_candidates, quality_gate_report, portfolio_decision, scientific_review, final_evidence_package]
              workflow_id: { type: string, format: uuid }
              candidate_id: { type: string, format: uuid }
              producer_team: { type: string }
              producer_agent: { type: string }
    responses:
      '201':
        description: Artifact stored and validated
      '400':
        description: Missing common envelope fields
      '409':
        description: Duplicate artifact
      '422':
        description: Contract validation failed
```

---

## 7. Evidence Store Endpoints

### POST /evidence-store/evidence

```yaml
/evidence-store/evidence:
  post:
    summary: Ingest evidence item
    operationId: ingestEvidence
    tags: [Evidence Store]
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            required: [evidence, workflow_id, candidate_id]
            properties:
              evidence:
                type: object
                required: [evidence_type, source_type, source_uri, citation, support_direction, evidence_strength, provenance]
                properties:
                  evidence_type:
                    type: string
                    enum: [RCT, OBSERVATIONAL, RWE, IN_SILICO, PRECLINICAL, SYSTEMATIC_REVIEW, TRADITIONAL, ETHNOPHARMACOLOGY, ADVERSE_EVENT]
                  source_type:
                    type: string
                    enum: [PUBMED, CLINICAL_TRIAL_GOV, FAERS, INTERNAL_KB, ETHNOMEDICINE_KB, SEMANTIC_SCHOLAR, OMOP, FHIR, CUSTOM]
                  source_uri: { type: string }
                  citation: { type: string }
                  publication_date: { type: string, format: date }
                  population: { type: string }
                  intervention: { type: string }
                  comparator: { type: string }
                  outcome: { type: string }
                  support_direction:
                    type: string
                    enum: [SUPPORTS, CONTRADICTS, NULL, INCONCLUSIVE]
                  evidence_strength:
                    type: string
                    enum: [HIGH, MODERATE, LOW, VERY_LOW]
                  quality_score: { type: number, minimum: 0, maximum: 1 }
                  bias_flags: { type: array, items: { type: string } }
                  provenance: { type: string }
                  extracted_by: { type: string }
                  verified_by: { type: string }
              workflow_id: { type: string, format: uuid }
              candidate_id: { type: string, format: uuid }
    responses:
      '201':
        description: Evidence ingested
```

---

## 8. Review Queue Endpoints

### POST /review-queue/reviews

```yaml
/review-queue/reviews:
  post:
    summary: Submit for human review
    operationId: requestReview
    tags: [Review Queue]
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            required: [workflow_id, candidate_id, review_type, trigger, priority]
            properties:
              workflow_id: { type: string, format: uuid }
              candidate_id: { type: string, format: uuid }
              review_type:
                type: string
                enum: [SCIENTIFIC_REVIEW, SAFETY_CONCERN, CONTRADICTION, NOVEL_MECHANISM, POLICY_EXCEPTION]
              trigger:
                type: string
                enum: [LOW_CONFIDENCE, ENGINE_DISAGREEMENT, HIGH_VALUE_CANDIDATE, NOVEL_MECHANISM_WEAK_EVIDENCE, SAFETY_CONCERN, POPULATION_VULNERABILITY, PUBLICATION, POLICY_EXCEPTION, REPEATED_REVISION, COST_ESCALATION]
              priority:
                type: string
                enum: [HIGH, MEDIUM, LOW]
              context:
                type: object
                properties:
                  gate_results: { type: object }
                  failure_class: { type: string }
                  evidence_summary: { type: string }
                  contradiction_count: { type: integer }
                  confidence: { type: number }
              sla_hours:
                type: integer
                default: 72
    responses:
      '201':
        description: Review created
```

### POST /review-queue/reviews/{review_id}/decision

```yaml
/review-queue/reviews/{review_id}/decision:
  post:
    summary: Submit review decision
    operationId: submitReviewDecision
    tags: [Review Queue]
    parameters:
      - name: review_id
        in: path
        required: true
        schema: { type: string, format: uuid }
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            required: [decision, rationale, reviewer_id, reviewer_role]
            properties:
              decision:
                type: string
                enum: [APPROVE, REVISE, HOLD, KILL]
              revision_strategy:
                type: string
                nullable: true
              rationale: { type: string }
              reviewer_id: { type: string }
              reviewer_role:
                type: string
                enum: [HUMAN_SCIENTIFIC_AUTHORITY, PLANNING_MANAGER, PROGRAM_DIRECTOR]
    responses:
      '200':
        description: Decision recorded
      '409':
        description: Review already decided
```

---

## 9. Escalation Service Endpoints

### POST /escalation/escalate

```yaml
/escalation/escalate:
  post:
    summary: Raise escalation
    operationId: escalate
    tags: [Escalation]
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            required: [workflow_id, candidate_id, source_stage, trigger, target_authority]
            properties:
              workflow_id: { type: string, format: uuid }
              candidate_id: { type: string, format: uuid }
              source_stage: { type: string }
              trigger:
                type: string
                enum: [RL-04_THRESHOLD, RL-03_TIMEOUT, WL-02_EXHAUSTED, SAFETY_CONCERN, NOVEL_MECHANISM, COST_ESCALATION, POLICY_EXCEPTION, REPEATED_REVISION]
              target_authority:
                type: string
                enum: [HUMAN_SCIENTIFIC_AUTHORITY, PLANNING_MANAGER, PROGRAM_DIRECTOR]
              context:
                type: object
                properties:
                  gate_results: { type: object }
                  failure_class: { type: string }
                  limit_violations: { type: array, items: { type: string } }
                  state_snapshot_hash: { type: string }
    responses:
      '200':
        description: Escalation raised
```

---

## 10. Audit Service Endpoints

### POST /audit/events

```yaml
/audit/events:
  post:
    summary: Record immutable audit event
    operationId: recordAuditEvent
    tags: [Audit]
    parameters:
      - $ref: '#/components/parameters/IdempotencyKey'
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            required: [event_type, workflow_id, candidate_id]
            properties:
              event_type:
                type: string
                maxLength: 128
              workflow_id: { type: string, format: uuid }
              candidate_id: { type: string, format: uuid }
              decision_type: { type: string, nullable: true }
              decision_authority: { type: string, nullable: true }
              evidence_used: { type: array, items: { type: string }, nullable: true }
              policy_applied: { type: string, nullable: true }
              reason: { type: string, nullable: true }
              previous_state: { type: string, nullable: true }
              new_state: { type: string, nullable: true }
              human_intervention: { type: boolean, default: false }
              metadata: { type: object }
    responses:
      '201':
        description: Event recorded
      '413':
        description: Event exceeds 10 KB size limit (15 §AL-04)
```

---

## 11. Notification Service Endpoints

### POST /notifications/send

```yaml
/notifications/send:
  post:
    summary: Send notification
    operationId: sendNotification
    tags: [Notification]
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            required: [recipient_role, notification_type, priority, subject, body]
            properties:
              recipient_role:
                type: string
                enum: [HUMAN_SCIENTIFIC_AUTHORITY, PLANNING_MANAGER, PROGRAM_DIRECTOR, BILLING_ADMIN]
              recipient_id: { type: string, format: uuid, nullable: true }
              notification_type:
                type: string
                enum: [REVIEW_REQUESTED, ESCALATION, SLA_BREACH, POLICY_VIOLATION, WORKFLOW_COMPLETE, WORKFLOW_KILLED, COST_THRESHOLD]
              priority:
                type: string
                enum: [HIGH, MEDIUM, LOW]
              subject: { type: string, maxLength: 256 }
              body: { type: string, maxLength: 4096 }
              action_url: { type: string }
              workflow_id: { type: string, format: uuid }
              candidate_id: { type: string, format: uuid }
              expires_at: { type: string, format: date-time, nullable: true }
              channels:
                type: array
                items:
                  type: string
                  enum: [EMAIL, IN_APP]
                default: [EMAIL, IN_APP]
    responses:
      '202':
        description: Notification queued
```

---

## 12. Certification Engine Endpoints

### POST /certification/evaluate

```yaml
/certification/evaluate:
  post:
    summary: Evaluate architecture certification
    operationId: evaluateCertification
    tags: [Certification]
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            required: [program_id, criteria]
            properties:
              program_id: { type: string }
              artifact_ids: { type: array, items: { type: string } }
              criteria:
                type: array
                items:
                  type: string
                  enum: [ownership_boundaries_explicit, contracts_complete, quality_gates_exist, state_transitions_deterministic, auditability_verified, no_unresolved_contradictions]
    responses:
      '200':
        description: Certification evaluation result
```

---

## 13. Common Parameters

```yaml
parameters:
  CorrelationId:
    name: X-Correlation-ID
    in: header
    required: true
    schema:
      type: string
      format: uuid
  TenantId:
    name: X-Tenant-ID
    in: header
    required: true
    schema:
      type: string
      format: uuid
  WorkflowId:
    name: X-Workflow-ID
    in: header
    required: true
    schema:
      type: string
      format: uuid
  IdempotencyKey:
    name: X-Idempotency-Key
    in: header
    required: true
    schema:
      type: string
      format: uuid
    description: Required for all POST/PUT/PATCH endpoints
```

---

## 14. Status Code Reference

| Code | Meaning | Failure Class | Retryable |
|:----:|---------|---------------|:---------:|
| 200 | Success | — | — |
| 201 | Created | — | — |
| 202 | Accepted (async) | — | — |
| 400 | Bad request — schema invalid | SCHEMA_INVALID | No |
| 404 | Not found | DATA_INSUFFICIENT | No |
| 409 | Conflict — state violation | POLICY_ABORT | No |
| 413 | Payload too large | DATA_QUALITY_FAILURE | No |
| 422 | Unprocessable — business rule violation | DATA_QUALITY_FAILURE | No |
| 429 | Rate limited | EXECUTION_TIMEOUT | Yes |
| 500 | Internal error | HUMAN_REVIEW_REQUIRED | No |
| 503 | Service unavailable | EXECUTION_TIMEOUT | Yes |

---

## 15. Endpoint Summary Table

| Method | Path | Service | Idempotent |
|--------|------|---------|:----------:|
| POST | `/v1/stage-router/route` | Stage Router | Yes |
| POST | `/v1/gate-engine/evaluate` | Gate Engine | Yes |
| GET | `/v1/gate-engine/gates/{id}` | Gate Engine | — |
| POST | `/v1/policy-engine/check` | Policy Engine | Yes |
| GET | `/v1/policy-engine/limits` | Policy Engine | — |
| POST | `/v1/policy-engine/limits/{id}/override` | Policy Engine | Yes |
| POST | `/v1/artifact-registry/artifacts` | Artifact Registry | Yes |
| GET | `/v1/artifact-registry/artifacts/{id}` | Artifact Registry | — |
| GET | `/v1/artifact-registry/artifacts/{id}/versions` | Artifact Registry | — |
| GET | `/v1/artifact-registry/workflows/{id}/artifacts` | Artifact Registry | — |
| POST | `/v1/artifact-registry/artifacts/validate` | Artifact Registry | No |
| POST | `/v1/evidence-store/evidence` | Evidence Store | Yes |
| GET | `/v1/evidence-store/evidence` | Evidence Store | — |
| GET | `/v1/evidence-store/evidence/{id}/diversity` | Evidence Store | — |
| POST | `/v1/review-queue/reviews` | Review Queue | Yes |
| GET | `/v1/review-queue/reviews` | Review Queue | — |
| POST | `/v1/review-queue/reviews/{id}/decision` | Review Queue | No |
| POST | `/v1/escalation/escalate` | Escalation | Yes |
| GET | `/v1/escalation/escalations/{id}` | Escalation | — |
| POST | `/v1/escalation/escalations/{id}/resolve` | Escalation | No |
| POST | `/v1/certification/evaluate` | Certification Engine | Yes |
| GET | `/v1/certification/reports/{id}` | Certification Engine | — |
| GET | `/v1/certification/reports` | Certification Engine | — |
| POST | `/v1/audit/events` | Audit Service | Yes |
| GET | `/v1/audit/events` | Audit Service | — |
| GET | `/v1/audit/workflows/{id}/summary` | Audit Service | — |
| POST | `/v1/notifications/send` | Notification Service | Yes |
| GET | `/v1/notifications/{id}` | Notification Service | — |
| GET | `/v1/notifications` | Notification Service | — |

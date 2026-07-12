# Governance Documentation

## Constitutional Rules

Synthera is a **governed scientific platform.** The following rules are constitutional — they cannot be modified without architecture recertification.

1. **Separation of Duties** — Control plane routes; data plane computes. Scientific nodes never route, retry, loop, or escalate. Control plane never performs scientific computation.

2. **Human Review Mandatory** — Outputs flagged as HIGH_IMPACT, LOW_CONFIDENCE, CONFLICTING, or PUBLICATION_READY require human review before publication.

3. **Audit Trail Immutable** — Every state transition, gate evaluation, and decision produces an append-only audit event with SHA-256 chain integrity.

4. **Evidence Discipline** — Traditional use, off-label use, mechanistic plausibility, observational association, model prediction = hypothesis-generating signals. NOT proof of clinical efficacy.

5. **Negative Evidence Preserved** — Failed hypotheses, contradictions, and null results are never suppressed. They are surfaced alongside supporting evidence.

6. **Provenance Required** — Every claim includes source, version, timestamp, pipeline hash, and uncertainty statement.

7. **No Medical Claims** — Synthera never claims efficacy, predicts regulatory outcomes, or provides medical advice, diagnosis, or prescribing recommendations.

8. **Tenant Isolation** — Customer data is strictly isolated. No query, operation, or storage crosses tenant boundaries. Verified by automated test suite.

## Governance Limits

| Limit ID | Description | Enforcement |
|----------|-------------|-------------|
| WL-01 | Max retries per stage | PolicyEngine — KILL on violation |
| WL-02 | Max workflow loops | PolicyEngine — ESCALATE on violation |
| WL-03 | Max cost per workflow | PolicyEngine — KILL on violation |
| WL-04 | Max stages per workflow | StageRouter — REJECT on violation |

## Quality Gates

12 quality gates are evaluated at stage boundaries. Each returns binary PASS/FAIL. FAIL triggers revision, escalation, or termination depending on severity.

Full gate definitions in `docs/governance/PROGRAM-04/06_QUALITY_GATES.md`.

## Audit Trail

Every audit event records:

| Field | Description |
|-------|-------------|
| `event_id` | Unique UUID |
| `event_type` | Stage transition, gate evaluation, decision, human review |
| `workflow_id` | Scoped to the workflow |
| `reason` | Human-readable justification |
| `metadata` | Structured context (pipeline hash, scores, etc.) |
| `timestamp` | ISO 8601 UTC |
| `previous_hash` | SHA-256 of previous event (chain integrity) |

## Data Retention

Per-tenant retention policies via `DataRetentionService`. Default platform policy:

| Category | Default Retention |
|----------|:---:|
| Evidence data | INDEFINITE |
| Audit logs | INDEFINITE |
| Registry entries | INDEFINITE |
| Workflow results | 7 years |
| Artifacts | 7 years |
| Reports | 7 years |
| Uploaded data | 7 years |
| User activity | 3 years |
| API logs | 365 days |

Pre-built compliance templates: FDA 21 CFR 11, EU GDPR, HIPAA.

## Certification

The Discovery Engine architecture was certified on 2026-07-10 with verdict **PASS** — 38 artifacts, 116 dependencies, 67 cross-references, zero errors. See `docs/governance/PROGRAM-04/19C_CERTIFICATION_RECONCILIATION.md`.

## Escalation Path

| Condition | Action |
|-----------|--------|
| Quality gate FAIL (recoverable) | REVISE — return to prior stage |
| Quality gate FAIL (unrecoverable) | KILL — terminate workflow |
| Governance limit violation | KILL — PolicyEngine terminates |
| Human review rejection | REVISE or HOLD |
| Contradiction detected | Surface in report, preserve in contradictions list |

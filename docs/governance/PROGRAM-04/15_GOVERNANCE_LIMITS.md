# 15 — GOVERNANCE LIMITS

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 15_GOVERNANCE_LIMITS  
**Version:** 1.0  
**Status:** CERTIFICATION ARTIFACT  
**Author:** Chief Systems Architect  
**Purpose:** Resolve Certification Blocker #1 (GAP-01)  
**Depends on:** 00_MASTER_SYSTEM_PROMPT, 05_WORKFLOW_STATE_MACHINE, 06_QUALITY_GATES, 09_GOVERNANCE_RULES, 10_FAILURE_AND_REVISION_POLICY  
**Referenced by:** Control plane enforcement logic, Quality Gate Evaluator, Budget and Cost Guard, Revision Strategy Planner

---

## 1. Classification Taxonomy

Every governance limit is assigned one of four enforcement classes:

| Class | Symbol | Behavior |
|-------|--------|----------|
| **Hard Limit** | 🔴 | Enforced at control plane. Violation triggers immediate termination of the violating node or workflow. Cannot be overridden without architecture change. |
| **Soft Limit** | 🟡 | Enforced at control plane. Violation triggers a WARNING event and escalation to Planning Manager. Workflow continues but is flagged. |
| **Warning Threshold** | 🟢 | Enforced at control plane. Violation is logged to audit trail only. No routing action. |
| **Escalation Threshold** | 🔵 | Enforced at Quality Gate Evaluator. Violation routes to Human Review Router for human decision. |

---

## 2. Workflow Limits

### WL-01 — Maximum Workflow Loops

| Field | Value |
|-------|-------|
| **Name** | Maximum workflow loops |
| **Default value** | 5 |
| **Unit** | loops (REVISE → prior stage transitions) |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Control Plane — Revision Strategy Planner |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Prevents infinite revision loops. Per 10 §"Anti-Loop Rules": "No candidate may exceed the configured loop limit." A value of 5 allows meaningful iteration across multiple strategies (Broaden Search, Evidence Diversification, Mechanism Reframing, Population Restratification, Safety Refinement) while bounding cost and preventing sunk-cost fallacies. Exceeding 5 loops indicates the hypothesis is either not testable with available evidence or requires fundamental reframing beyond the platform's scope. |

### WL-02 — Maximum Retries Per Node

| Field | Value |
|-------|-------|
| **Name** | Maximum retries per node |
| **Default value** | 3 |
| **Unit** | retries per individual subgraph node execution |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Control Plane — Stage Router |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Per 09 §"Execution Governance": "Every retry is bounded." Three retries is the standard for transient failures (network timeouts, API rate limits, temporary resource unavailability). After 3 failures, the failure is classified as non-transient and routed to the Failure Taxonomy handler. Per 10, EXECUTION_TIMEOUT maps to "bounded retry" — this limit is the bound. |

### WL-03 — Maximum Retries Per Workflow

| Field | Value |
|-------|-------|
| **Name** | Maximum retries per workflow |
| **Default value** | 15 |
| **Unit** | total retries across all nodes in one workflow run |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Control Plane — Stage Router |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Aggregates across all 10 subgraphs and 15 lifecycle stages. 15 total retries = approximately 1 retry per lifecycle stage on average, with headroom for stages that legitimately need more (DISCOVERY, where parallel engines run). Prevents a single workflow from consuming disproportionate retry budget. |

### WL-04 — Maximum Workflow Runtime

| Field | Value |
|-------|-------|
| **Name** | Maximum workflow runtime |
| **Default value** | 24 |
| **Unit** | hours |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Control Plane — Budget and Cost Guard |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Scientific engines (TDC, TxGNN, DeepChem) each require seconds to minutes. 10 parallel discovery engines + mechanism validation + translational review + human review should complete well within 24 hours. Workflows exceeding 24 hours indicate a stuck node, unresolvable external dependency, or resource starvation. Maps to EXECUTION_TIMEOUT failure class (10). |

### WL-05 — Maximum Workflow Execution Cost

| Field | Value |
|-------|-------|
| **Name** | Maximum workflow execution cost |
| **Default value** | 500.00 |
| **Unit** | USD |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Control Plane — Budget and Cost Guard |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Covers API costs for TDC inference, TxGNN graph traversal, DeepChem molecular property prediction, literature retrieval, and compute. $500 per candidate evaluation ensures cost predictability. Maps to COST_LIMIT_EXCEEDED failure class (10). Per 05 §"Kill Conditions": "Cost exceeds value → KILL." |

### WL-06 — Maximum Concurrent Candidate Evaluations

| Field | Value |
|-------|-------|
| **Name** | Maximum concurrent candidate evaluations |
| **Default value** | 10 |
| **Unit** | active workflow executions per tenant |
| **Enforcement class** | 🟡 Soft limit |
| **Enforcement owner** | Workflow Orchestrator |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | Yes — enterprise tenants only |
| **Tenant configurable** | Yes — enterprise tier |
| **Justification** | Prevents resource exhaustion. 10 concurrent evaluations per tenant allows parallel candidate screening while ensuring fair multi-tenant resource allocation. Exceeding this limit triggers a warning and queueing rather than termination. |

---

## 3. Revision Limits

### RL-01 — Maximum Revisions Per Strategy

| Field | Value |
|-------|-------|
| **Name** | Maximum revisions per strategy |
| **Default value** | 2 |
| **Unit** | REVISE transitions using the same named strategy |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Control Plane — Revision Strategy Planner |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Per 10 §"Anti-Loop Rules": "No identical strategy may run twice without new evidence." Two revisions per strategy provides one initial attempt plus one refinement. After two failures with the same strategy, the approach is ineffective and a different strategy must be selected from the 12-strategy catalog (00). |

### RL-02 — Maximum Revisions Per Candidate

| Field | Value |
|-------|-------|
| **Name** | Maximum revisions per candidate |
| **Default value** | 10 |
| **Unit** | total REVISE transitions across all strategies |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Control Plane — Revision Strategy Planner |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | 5 strategies × 2 revisions each = 10 maximum. If a candidate has been revised 10 times across multiple strategies, the evidence base is insufficient to support any conclusion. Per 05 §"Kill Conditions": "Repeated revision without information gain → KILL." |

### RL-03 — Maximum HOLD Duration

| Field | Value |
|-------|-------|
| **Name** | Maximum HOLD duration |
| **Default value** | 30 |
| **Unit** | calendar days |
| **Enforcement class** | 🔵 Escalation threshold |
| **Enforcement owner** | Control Plane — Human Review Router |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | Yes — Human Scientific Authority |
| **Tenant configurable** | Yes — 14-90 day range |
| **Justification** | HOLD state implies external evidence dependency. If evidence does not resolve within 30 days, the candidate should be escalated to human review for a decision: extend HOLD, REVISE with narrowed scope, or KILL. Prevents candidates from accumulating indefinitely in HOLD state. 09 §3 triggers: "repeated revision" and "policy exception" escalation. |

### RL-04 — Maximum Unresolved Contradictions

| Field | Value |
|-------|-------|
| **Name** | Maximum unresolved contradictions before escalation |
| **Default value** | 3 |
| **Unit** | active, unresolved contradictions |
| **Enforcement class** | 🔵 Escalation threshold |
| **Enforcement owner** | Control Plane — Quality Gate Evaluator |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Per 06 §"Gate Failure Actions": "High-value unresolved conflict → ESCALATE." Three unresolved contradictions indicate systemic disagreement across engines or evidence sources. At this threshold, automated resolution is unlikely and human scientific judgment is required. Preserved in Contradiction Registry (11) regardless of outcome. |

---

## 4. Evidence Limits

### EL-01 — Maximum Evidence Age by Class

| Evidence Class | Max Age | Unit | Justification |
|---------------|---------|------|---------------|
| Clinical Trial (RCT) | 10 | years | Regulatory standards evolve; older trials may not reflect current endpoints or populations |
| Clinical Trial (Observational) | 7 | years | Observational methods and confounding adjustment improve over time |
| Real-World Evidence | 5 | years | Healthcare practice, coding, and populations shift rapidly |
| Molecular / Biochemical | 5 | years | Assay technology and molecular understanding advance quickly |
| In Silico / Computational | 3 | years | Model architectures and training data have short half-life |
| Preclinical (Animal) | 10 | years | Animal models evolve slowly; foundational findings remain relevant |
| Systematic Review / Meta-Analysis | 5 | years | Should reflect current evidence base |
| Traditional Medicine / Historical | No limit | — | Per 09 §"Scientific Governance": traditional knowledge is historical by nature; age is not a validity criterion. Must still meet provenance requirements. |
| Ethnopharmacology | No limit | — | Cross-cultural knowledge is transmitted across generations; temporal relevance is not applicable. |
| Adverse Event Reports | 10 | years | Safety signals may emerge slowly; older reports remain relevant for rare events |

| Field | Value |
|-------|-------|
| **Name** | Maximum evidence age by evidence class |
| **Enforcement class** | 🟡 Soft limit |
| **Enforcement owner** | Quality Gate Evaluator — QG-04 (Evidence Diversity) |
| **Enforcement layer** | Quality gate evaluation |
| **Override allowed** | Yes — with documented justification |
| **Tenant configurable** | Yes — per-evidence-class adjustment |

**Justification:** Per 00 §"Governance Limits": "Maximum acceptable evidence age by domain." Evidence age is domain-dependent: a 1950 clinical trial may be obsolete, but a 1950 ethnobotanical record is a primary source. QG-04 (Evidence Diversity) evaluates age as one dimension of evidence quality. Exceeding age limits does not reject evidence — it flags it for weighting consideration.

### EL-02 — Minimum Evidence Diversity

| Field | Value |
|-------|-------|
| **Name** | Minimum evidence diversity |
| **Default value** | 2 distinct source classes, 3 distinct sources |
| **Unit** | source classes / sources |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Quality Gate Evaluator — QG-04 (Evidence Diversity) |
| **Enforcement layer** | Quality gate evaluation |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Per 06 QG-04: "Pass when evidence is not dependent on one source, one model, or one evidence class unless explicitly approved." Minimum 2 distinct source classes (e.g., clinical trial + in silico, or literature + RWE) and 3 distinct sources ensures triangulation. Single-source candidates fail QG-04 and are routed to HOLD or REVISE (Broaden Search). |

### EL-03 — Minimum Provenance Coverage

| Field | Value |
|-------|-------|
| **Name** | Minimum provenance coverage |
| **Default value** | 100% |
| **Unit** | percentage of material claims with traceable provenance |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Quality Gate Evaluator — QG-03 (Provenance) |
| **Enforcement layer** | Quality gate evaluation |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Per 06 QG-03: "Pass when every material claim links to a source and extraction history." Provenance is binary: a claim either has traceable provenance or it does not. 100% is the minimum for gate compliance. Any claim without provenance fails QG-03 → PROVENANCE_MISSING → REVISE. |

### EL-04 — Minimum Reproducibility Score

| Field | Value |
|-------|-------|
| **Name** | Minimum reproducibility score |
| **Default value** | 0.70 |
| **Unit** | score (0.0 to 1.0) |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Quality Gate Evaluator — QG-09 (Reproducibility) |
| **Enforcement layer** | Quality gate evaluation |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Per 06 QG-09: "Pass when the result can be recreated from stored inputs, versions, settings, and seeds where applicable." Score of 0.70 requires that at minimum 7 of 10 reproducibility fields (provenance, input snapshot, engine version, model version, configuration, timestamp, random seed, transformation history, confidence, uncertainty — per 00 §"Reproducibility") are present and valid. Below 0.70 → REPRODUCIBILITY_FAILURE → REVISE or KILL. |

### EL-05 — Minimum Confidence Threshold for Promotion

| Field | Value |
|-------|-------|
| **Name** | Minimum confidence threshold for stage promotion |
| **Default value** | 0.60 |
| **Unit** | confidence score (0.0 to 1.0) |
| **Enforcement class** | 🔵 Escalation threshold |
| **Enforcement owner** | Quality Gate Evaluator — QG-06 (Biological Plausibility) |
| **Enforcement layer** | Quality gate evaluation |
| **Override allowed** | Yes — Human Scientific Authority |
| **Tenant configurable** | Yes |
| **Justification** | Per 00 §"Output Philosophy": "Confidence scores" are published with every candidate. Below 0.60: MODEL_LOW_CONFIDENCE → routes to Human Review per 09 §3 "Low confidence" trigger. Between 0.60-0.80: candidate promotes with confidence flag. Above 0.80: standard promotion. This threshold prevents overconfident model outputs from driving decisions per 09 §"Scientific Governance": "Model confidence must not be presented as clinical certainty." |

---

## 5. Artifact Limits

### AL-01 — Maximum Artifact Size

| Field | Value |
|-------|-------|
| **Name** | Maximum artifact size |
| **Default value** | 10 |
| **Unit** | megabytes (MB) |
| **Enforcement class** | 🟡 Soft limit |
| **Enforcement owner** | Contract Validator |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | Yes — Planning Manager |
| **Tenant configurable** | Yes |
| **Justification** | Artifacts (JSON evidence packages, dossiers, profiles) must remain transferable and validatable. 10 MB accommodates comprehensive evidence packages with embedded references. Exceeding this limit triggers a warning and compression recommendation. |

### AL-02 — Maximum State Size

| Field | Value |
|-------|-------|
| **Name** | Maximum persistent workflow state size |
| **Default value** | 50 |
| **Unit** | megabytes (MB) |
| **Enforcement class** | 🟡 Soft limit |
| **Enforcement owner** | Checkpoint Manager |
| **Enforcement layer** | LangGraph state store |
| **Override allowed** | Yes — Planning Manager |
| **Tenant configurable** | Yes |
| **Justification** | The 5-section state object (Scientific, Control, Audit, Portfolio, Registry) accumulates evidence across 15 lifecycle stages. 50 MB provides headroom for comprehensive evidence while maintaining checkpoint performance. Exceeding triggers archival of older evidence blocks to the Evidence Store. |

### AL-03 — Maximum Checkpoint Count

| Field | Value |
|-------|-------|
| **Name** | Maximum checkpoint count per workflow |
| **Default value** | 5 |
| **Unit** | checkpoints |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Checkpoint Manager |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Per 02 §9: "checkpoint recovery" and "resumable workflows." Five checkpoints aligned to critical lifecycle transitions: (1) post-INTAKE, (2) post-DISCOVERY, (3) post-MECHANISM_VALIDATION, (4) post-RANKING, (5) pre-SCIENTIFIC_REVIEW. Checkpoints beyond 5 offer diminishing recovery value while increasing storage cost. Oldest checkpoint is rotated out on each new write. |

### AL-04 — Maximum Audit Event Size

| Field | Value |
|-------|-------|
| **Name** | Maximum audit event size |
| **Default value** | 10 |
| **Unit** | kilobytes (KB) |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Audit Service |
| **Enforcement layer** | Application layer — Audit Service |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | Per 00 §"Auditability": every decision records 10 fields (decision type, authority, evidence used, policy applied, reason, previous state, new state, timestamp, human intervention). 10 KB is sufficient for structured JSON with embedded evidence references. Keeps the append-only audit log performant and queryable. |

---

## 6. Human Governance Limits

### HL-01 — Human Review SLA

| Field | Value |
|-------|-------|
| **Name** | Human review service level agreement |
| **Default value** | 72 |
| **Unit** | hours |
| **Enforcement class** | 🔵 Escalation threshold |
| **Enforcement owner** | Human Review Router |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | Yes — Program Director |
| **Tenant configurable** | Yes |
| **Justification** | Per 09 §"Human-in-the-Loop Triggers": human review is mandatory for GO, publication, and high-impact conclusions. 72 hours (3 business days) balances scientific rigor with workflow progress. If SLA is breached, the Human Review Router escalates to the Program Director. Does not auto-terminate — human judgment cannot be automated. |

### HL-02 — Escalation Timeout

| Field | Value |
|-------|-------|
| **Name** | Escalation timeout |
| **Default value** | 24 |
| **Unit** | hours |
| **Enforcement class** | 🔵 Escalation threshold |
| **Enforcement owner** | Control Plane — Human Review Router |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | No |
| **Tenant configurable** | No |
| **Justification** | When a workflow escalates to human review (low confidence, engine disagreement, safety concern, etc.), the escalation must be acknowledged within 24 hours. If unacknowledged, the Program Director is notified. Prevents orphaned escalations. |

### HL-03 — Publication Approval Timeout

| Field | Value |
|-------|-------|
| **Name** | Publication approval timeout |
| **Default value** | 120 |
| **Unit** | hours |
| **Enforcement class** | 🟡 Soft limit |
| **Enforcement owner** | Publication Authority Node |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | Yes — Human Scientific Authority |
| **Tenant configurable** | Yes |
| **Justification** | Publication (COMPLETE state, final_evidence_package.json) requires Human Scientific Authority approval per QG-11. 120 hours (5 business days) for final review. Exceeding triggers a reminder to the Human Scientific Authority but does not auto-publish. Per 09 §1: "Human review is mandatory for publication." |

---

## 7. Resource Limits

### RS-01 — CPU Limit

| Field | Value |
|-------|-------|
| **Name** | Maximum CPU allocation per workflow |
| **Default value** | 8 |
| **Unit** | vCPUs |
| **Enforcement class** | 🟡 Soft limit |
| **Enforcement owner** | Workflow Orchestrator |
| **Enforcement layer** | Container orchestration |
| **Override allowed** | Yes — enterprise tenants |
| **Tenant configurable** | Yes |
| **Justification** | Scientific engines (DeepChem molecular featurization, TxGNN graph inference) benefit from parallelism. 8 vCPUs allows parallel engine execution in DISCOVERY stage. Exceeding triggers container throttling, not termination. |

### RS-02 — Memory Limit

| Field | Value |
|-------|-------|
| **Name** | Maximum memory allocation per workflow |
| **Default value** | 32 |
| **Unit** | gigabytes (GB) |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Workflow Orchestrator |
| **Enforcement layer** | Container orchestration |
| **Override allowed** | Yes — enterprise tenants |
| **Tenant configurable** | Yes |
| **Justification** | Graph databases (TxGNN), molecular representations (DeepChem), and state store require significant memory. 32 GB accommodates these workloads. Exceeding triggers OOM kill of the offending subgraph — the workflow resumes from last checkpoint. |

### RS-03 — Queue Limit

| Field | Value |
|-------|-------|
| **Name** | Maximum pending workflow queue depth |
| **Default value** | 20 |
| **Unit** | queued workflows per tenant |
| **Enforcement class** | 🟡 Soft limit |
| **Enforcement owner** | Workflow Orchestrator |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | Yes — enterprise tenants |
| **Tenant configurable** | Yes |
| **Justification** | Prevents request flooding. 20 queued workflows allows batch candidate screening while ensuring fair scheduling across tenants. New submissions beyond the limit receive HTTP 429 (Too Many Requests) with retry-after header. |

### RS-04 — Budget Limit Per Workflow

| Field | Value |
|-------|-------|
| **Name** | Budget limit per workflow |
| **Default value** | 500.00 |
| **Unit** | USD |
| **Enforcement class** | 🔴 Hard limit |
| **Enforcement owner** | Control Plane — Budget and Cost Guard |
| **Enforcement layer** | LangGraph control plane |
| **Override allowed** | Yes — Program Director approval required |
| **Tenant configurable** | No |
| **Justification** | Mirrors WL-05 (Maximum Workflow Execution Cost) but defined here as the budget allocation signal. COST_LIMIT_EXCEEDED failure (10) → HOLD or terminate. Per 05 §"Kill Conditions": "Cost exceeds value → KILL." |

### RS-05 — Budget Limit Per Tenant (Monthly)

| Field | Value |
|-------|-------|
| **Name** | Monthly budget limit per tenant |
| **Default value** | 5000.00 |
| **Unit** | USD per calendar month |
| **Enforcement class** | 🟡 Soft limit |
| **Enforcement owner** | Cost and Usage Service |
| **Enforcement layer** | Application layer |
| **Override allowed** | Yes — Billing Admin |
| **Tenant configurable** | Yes |
| **Justification** | Enterprise cost control. 5,000 USD/month = approximately 10 candidate evaluations at the per-workflow cap. Exceeding triggers notification to Billing Admin and Program Director. Does not auto-terminate running workflows — only blocks new submissions. |

### RS-06 — Tenant-Specific Override Policy

| Field | Value |
|-------|-------|
| **Name** | Tenant-specific governance limit override policy |
| **Default value** | See override matrix below |
| **Unit** | policy |
| **Enforcement class** | 🔴 Hard limit (on override capability itself) |
| **Enforcement owner** | Tenant and Workspace Service |
| **Enforcement layer** | Application layer + LangGraph control plane |
| **Override allowed** | N/A — this is the override policy |
| **Tenant configurable** | No — this policy governs tenant configurability |

**Override Matrix:**

| Limit | Hard/Soft | Tenant Configurable? | Override Approval Required |
|-------|-----------|---------------------|---------------------------|
| WL-01 Max loops | 🔴 Hard | No | Architecture change |
| WL-02 Max retries per node | 🔴 Hard | No | Architecture change |
| WL-03 Max retries per workflow | 🔴 Hard | No | Architecture change |
| WL-04 Max runtime | 🔴 Hard | No | Architecture change |
| WL-05 Max cost per workflow | 🔴 Hard | No | Program Director |
| WL-06 Max concurrent | 🟡 Soft | Yes — enterprise | None (configurable) |
| RL-01 Max revisions/strategy | 🔴 Hard | No | Architecture change |
| RL-02 Max revisions/candidate | 🔴 Hard | No | Architecture change |
| RL-03 Max HOLD duration | 🔵 Escalation | Yes — 14-90 day range | None (configurable) |
| RL-04 Max contradictions | 🔵 Escalation | No | Architecture change |
| EL-01 Evidence age | 🟡 Soft | Yes — per class | Documented justification |
| EL-02 Evidence diversity | 🔴 Hard | No | Architecture change |
| EL-03 Provenance coverage | 🔴 Hard | No | Architecture change |
| EL-04 Reproducibility score | 🔴 Hard | No | Architecture change |
| EL-05 Confidence threshold | 🔵 Escalation | Yes | None (configurable) |
| AL-01 Max artifact size | 🟡 Soft | Yes | None (configurable) |
| AL-02 Max state size | 🟡 Soft | Yes | None (configurable) |
| AL-03 Max checkpoints | 🔴 Hard | No | Architecture change |
| AL-04 Max audit event size | 🔴 Hard | No | Architecture change |
| HL-01 Review SLA | 🔵 Escalation | Yes | None (configurable) |
| HL-02 Escalation timeout | 🔵 Escalation | No | Architecture change |
| HL-03 Publication timeout | 🟡 Soft | Yes | None (configurable) |
| RS-01 CPU | 🟡 Soft | Yes — enterprise | None (configurable) |
| RS-02 Memory | 🔴 Hard | Yes — enterprise | None (configurable) |
| RS-03 Queue depth | 🟡 Soft | Yes — enterprise | None (configurable) |
| RS-04 Budget/workflow | 🔴 Hard | No | Program Director |
| RS-05 Budget/month | 🟡 Soft | Yes | None (configurable) |

---

## 8. Enforcement Architecture

### 8.1 Enforcement Layers

```
┌─────────────────────────────────────────────────────┐
│  APPLICATION LAYER                                   │
│  (Tenant Service, Cost Service, Audit Service)       │
│  Enforces: RS-05, AL-04                              │
├─────────────────────────────────────────────────────┤
│  LANGGRAPH CONTROL PLANE                             │
│  ┌───────────────┐ ┌──────────────┐ ┌─────────────┐ │
│  │ Stage Router  │ │ Budget Guard │ │Revision Plnr│ │
│  │ WL-02, WL-03  │ │ WL-05, RS-04 │ │ WL-01,RL-01 │ │
│  │               │ │              │ │ RL-02       │ │
│  └───────────────┘ └──────────────┘ └─────────────┘ │
│  ┌───────────────┐ ┌──────────────┐ ┌─────────────┐ │
│  │Gate Evaluator │ │ Human Router │ │Checkpoint Mgr│ │
│  │ EL-01→EL-05   │ │ HL-01, HL-02 │ │ AL-02, AL-03│ │
│  │ RL-04         │ │ HL-03        │ │             │ │
│  └───────────────┘ └──────────────┘ └─────────────┘ │
├─────────────────────────────────────────────────────┤
│  CONTAINER ORCHESTRATION                             │
│  Enforces: RS-01, RS-02                              │
├─────────────────────────────────────────────────────┤
│  API GATEWAY                                         │
│  Enforces: RS-03, WL-06                              │
└─────────────────────────────────────────────────────┘
```

### 8.2 Enforcement Flow

```
Node Execution
    │
    ▼
┌──────────────────┐
│ Pre-execution    │── WL-01, WL-02, WL-03, WL-05, WL-06, RS-03, RS-04
│ Limit Check      │
└──────┬───────────┘
       │ PASS
       ▼
┌──────────────────┐
│ Node Execution   │── RS-01, RS-02 (resource limits)
│                  │── WL-04 (runtime timer starts)
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ Post-execution   │── AL-01, AL-02, AL-04
│ Artifact Check   │
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ Gate Evaluation  │── EL-01 through EL-05, RL-04
│                  │
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ Transition       │── RL-01, RL-02, RL-03
│ Decision         │── HL-01, HL-02, HL-03
└──────────────────┘
```

---

## 9. Violation Response Matrix

| Limit Class | Violation Action | Audit Event | Recovery Path |
|-------------|-----------------|-------------|---------------|
| 🔴 Hard limit | Immediate node/workflow termination | Policy violation logged with violation details | Checkpoint recovery + strategy review before resume |
| 🟡 Soft limit | Warning event + flag on workflow | Warning logged with current value vs. limit | Workflow continues; Planning Manager notified |
| 🟢 Warning threshold | Logged to audit trail only | Informational event logged | No action required |
| 🔵 Escalation threshold | Route to Human Review Router | Escalation event with context | Human decision: approve exception, modify limit, or terminate |

---

## 10. Justification Summary

Every limit in this document derives from or supports an existing architectural requirement:

| Limit | Derived From | Supports |
|-------|-------------|----------|
| WL-01 Max loops | 10 §"Anti-Loop Rules" | Prevents infinite revision |
| WL-02 Max retries/node | 09 §"Execution Governance" | Bounded failure handling |
| WL-03 Max retries/workflow | 09 §"Execution Governance" | Fair resource allocation |
| WL-04 Max runtime | 10 EXECUTION_TIMEOUT | Stuck node detection |
| WL-05 Max cost | 05 §"Kill Conditions", 10 COST_LIMIT_EXCEEDED | Budget enforcement |
| WL-06 Max concurrent | 02 §8 "Tenant isolation" | Multi-tenant fairness |
| RL-01 Max revisions/strategy | 10 §"Anti-Loop Rules" | Strategy effectiveness |
| RL-02 Max revisions/candidate | 05 §"Kill Conditions" | Sunk-cost prevention |
| RL-03 Max HOLD | 09 §3 escalation triggers | Orphan prevention |
| RL-04 Max contradictions | 06 QG-07, 09 §3 | Conflict resolution |
| EL-01 Evidence age | 00 §"Governance Limits" | Evidence quality |
| EL-02 Evidence diversity | 06 QG-04 | Triangulation |
| EL-03 Provenance coverage | 06 QG-03 | Traceability |
| EL-04 Reproducibility score | 06 QG-09 | Scientific rigor |
| EL-05 Confidence threshold | 09 §"Scientific Governance", QG-06 | Model humility |
| AL-01—AL-04 | 02 §7 "Storage", 04 §8 | Operational stability |
| HL-01—HL-03 | 09 §3, 06 QG-11 | Human governance |
| RS-01—RS-06 | 02 §7, §9, §10 | Resource management |

---

## 11. Certification Status

| Criterion | Status |
|-----------|--------|
| Every governance rule has a quantified value | ✅ 28 limits defined with default values |
| Every limit has an owner | ✅ Enforcement owner specified for all 28 limits |
| Every limit has an enforcement mechanism | ✅ Enforcement layer and flow specified |
| Every limit has a justification | ✅ Architectural derivation documented |
| Control plane can enforce all policies deterministically | ✅ Binary/quantified enforcement with explicit violation responses |
| Override policy documented | ✅ RS-06 override matrix covers all limits |
| No architecture redesign | ✅ Zero modifications to 00–14 artifacts |
| No contradictions introduced | ✅ See contradiction report below |

---

## 12. Contradiction Report

**No contradictions found.** All limits are consistent with existing artifacts:

- WL-01 (5 loops) is consistent with 10 §"Anti-Loop Rules" which requires a configured limit
- WL-04 (24 hours) maps to 10 EXECUTION_TIMEOUT failure class
- WL-05 / RS-04 ($500) maps to 10 COST_LIMIT_EXCEEDED and 05 §"Kill Conditions"
- EL-01 (evidence age by class) implements 00 §"Governance Limits" requirement
- EL-03 (100% provenance) is consistent with 06 QG-03 binary PASS/FAIL design
- HL-01 (72 hours) respects 09 §1: "Human review is mandatory" — SLA is a prompt, not an auto-decision

**Potential tension noted (not a contradiction):** EL-01 exempts Traditional Medicine and Ethnopharmacology from age limits. This is intentional — per 09 §"Cultural and Ethical Governance": "Cultural knowledge must be represented with context." Traditional knowledge is validated through provenance and cultural context, not recency. If this exemption is contested, it should be resolved by the Human Scientific Authority, not by modifying this artifact unilaterally.

---

## 13. Dependency Map

```
15_GOVERNANCE_LIMITS.md
    ├── derives authority from ── 00 §"Governance Limits" (names 12 limits)
    ├── enforces ───────────────── 05 §"Revision Conditions", §"Kill Conditions"
    ├── quantifies ─────────────── 06 QG-01 through QG-12 (binary gates)
    ├── implements ─────────────── 09 §"Execution Governance"
    ├── maps to failure classes ── 10 (14 failure classes → quantified thresholds)
    ├── constrains ─────────────── 02 §7 "Storage" (artifact/state/checkpoint limits)
    ├── governs ────────────────── 02 §9 "Availability and Recovery"
    └── supports ───────────────── 13 §Phase 1 (control plane construction)
```

---

## 14. Implementation Notes

This document serves as the **runtime configuration source** for the LangGraph control plane. Implementation should:

1. Load all limits from a structured configuration file (YAML/JSON) derived from this document.
2. Enforce hard limits (🔴) at the control plane with no bypass path.
3. Emit warning events for soft limits (🟡) with Planning Manager notification.
4. Route escalation thresholds (🔵) to the Human Review Router.
5. Log all limit violations to the Audit Service with the violating value, limit value, node ID, workflow ID, and timestamp.
6. Expose current limit values and usage via the Admin API (08 — to be extended per GAP-03).

**No implementation is authorized during this certification phase.** This note is provided for Phase 1 planning only.

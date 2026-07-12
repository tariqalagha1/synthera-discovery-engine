# Architecture Documentation

## Overview

Synthera uses a **three-layer governed architecture** with strict separation of duties.

```
┌─────────────────────────────────────────────────────────┐
│                   CONTROL PLANE                          │
│  StageRouter │ GateEvaluator │ PolicyEngine │ Review    │
│  Routes work, evaluates gates, enforces limits           │
│  Never performs scientific computation                   │
└──────────────────────┬──────────────────────────────────┘
                       │ routes, evaluates, enforces
┌──────────────────────▼──────────────────────────────────┐
│                    DATA PLANE                             │
│  Literature │ Ethnomedicine │ RWE │ Serendipity │        │
│  Mechanism │ Omics │ Translational │ Portfolio │        │
│  Computes evidence, never routes or escalates            │
└──────────────────────┬──────────────────────────────────┘
                       │ populates evidence
┌──────────────────────▼──────────────────────────────────┐
│                 ENTERPRISE LAYER                          │
│  Tenant │ RBAC │ SSO │ Billing │ Admin │ Onboarding │   │
│  Multi-tenant SaaS infrastructure                        │
└─────────────────────────────────────────────────────────┘
```

## Constitutional Rules

1. **Separation of Duties** — Control plane routes; data plane computes. Never the reverse.
2. **Human Review Mandatory** — High-impact, low-confidence, or conflicting outputs require human approval before publication.
3. **Audit Trail Immutable** — Every decision recorded, append-only, SHA-256 chained.
4. **Evidence Discipline** — Traditional use, off-label use, model predictions = hypothesis-generating signals, not proof of efficacy.
5. **Negative Evidence Preserved** — Failed hypotheses, contradictions, and null results are never suppressed.

## Component Architecture

### State Layer (`state/`)

| Component | Purpose |
|-----------|---------|
| `schema.py` | WorkflowState with 5 sections: ScientificState, ControlState, AuditState, PortfolioState, RegistryState |
| `state_machine.py` | 15 lifecycle stages, 11 forward-flow transitions, 2 terminal states, 3 decision states |
| `governance_limits.py` | Quantified limits for retries, loops, costs, stages per workflow |

### Control Plane (`control_plane/`)

| Component | Purpose |
|-----------|---------|
| `StageRouter` | Determines next lifecycle stage from current state + gate results + policy |
| `GateEvaluator` | Evaluates 12 quality gates (QG-01 through QG-12) at stage boundaries |
| `PolicyEngine` | Enforces governance limits — triggers KILL on violations |
| `HumanReviewRouter` | Routes to human review for SCIENTIFIC_REVIEW stage |

### Data Plane (`data_plane/`)

| Domain | Module | Pattern |
|--------|--------|:---:|
| Core Nodes | `nodes.py` | Intake, Normalization, TDC, TxGNN, DeepChem, Aggregation |
| Literature | `literature.py` | Pattern A — record-ingesting domain |
| Ethnomedicine | `ethnomedicine.py` | Pattern A |
| RWE | `rwe.py` | Pattern A |
| Serendipity | `serendipity.py` | Pattern A |
| Mechanism | `mechanism.py` | Pattern A |
| Omics | `omics.py` | Pattern A |
| Translational | `translational.py` | Pattern B — cross-domain fusion |
| Portfolio | `portfolio.py` | Pattern B |
| Post-Market | `post_market.py` | Pattern B |

### Enterprise Layer (`enterprise/`)

| Service | Package | Purpose |
|---------|---------|---------|
| Tenant | `tenant.py` | Multi-tenant isolation, tier management |
| RBAC | `rbac.py` | 4-layer role-based access control |
| Auth | `auth.py` | API key management, session handling |
| Secrets | `secrets.py` | Tenant-isolated secret storage |
| Metering | `metering.py` | Usage tracking, billing events |
| Upload | `upload/` | Self-service data upload with validation |
| Review Queue | `review_queue/` | SLA-enforced human review workflow |
| Reports | `reports/` | PDF/DOCX/JSON dossier generation |
| Admin | `admin/` | Tenant health, dashboards, support toolkit |
| Billing | `billing/` | Stripe integration, subscription management |
| Onboarding | `onboarding/` | Self-service tenant provisioning |
| Identity | `identity/` | SSO federation (OIDC/SAML/LDAP) |
| SSO Wizard | `sso_wizard.py` | Self-service IdP configuration |
| Operations | `operations/` | Watchdog, circuit breakers, recovery |
| Registries | `registries/` | Cross-candidate knowledge registries |
| Data Retention | `data_retention.py` | Per-tenant retention policies |
| Scoring | `scoring_policies.py` | Configurable domain weighting |

### Workflow Graph (`workflow.py`)

27-node LangGraph StateGraph. Full lifecycle:

```
INTAKE → gate → NORMALIZATION → gate →
  tdc → txgnn → deepchem → literature → ethnomedicine →
  rwe → serendipity → omics → mechanism → translational →
  gate → gate → gate → gate → gate →
  aggregation → portfolio → gate →
  scientific_review → gate → gate →
  publication → post_market → END
```

## Design Patterns

See individual domain documentation for pattern details:

- **Pattern A** — Data-ingestion domain with test dataset
- **Pattern B** — Cross-domain fusion domain (reads from WorkflowState)
- **Pattern I** — Enterprise operational service (wraps existing services)
- **Pattern E** — Interactive/wrapper domain (standalone pipeline)

## Dependency Rules

- Data plane modules NEVER import from control plane
- Control plane NEVER imports from data plane
- Enterprise layer wraps both without modifying either
- Scientific state fields are NEVER added for new domains — existing fields only
- All new domains integrate via existing schema fields + workflow graph edges

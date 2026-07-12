# Synthera Discovery OS

**AI-assisted, multi-agent scientific decision-intelligence platform for drug repurposing, therapeutic signal discovery, and evidence-governed candidate prioritization.**

[![Tests](https://img.shields.io/badge/tests-863%20passed-brightgreen)]()
[![Architecture](https://img.shields.io/badge/architecture-certified-blue)]()
[![Scope](https://img.shields.io/badge/original%20scope-100%25-brightgreen)]()
[![License](https://img.shields.io/badge/license-proprietary-red)]()

---

## What Synthera Does

Synthera discovers and prioritizes new therapeutic uses for existing drugs by ingesting evidence from 10+ scientific domains, normalizing identifiers to standard ontologies, generating scored hypotheses with explicit provenance, and routing every output through mandatory human review before publication.

**It finds opportunities humans miss** — serendipity signals, ethnomedicine leads, cross-domain patterns, and hidden mechanisms — then presents them as board-ready, scientist-ready, and regulator-ready dossiers.

---

## Quick Start

```bash
# 1. Install
pip install -e .

# 2. Run the demo workflow
python -c "
from synthera.workflow import build_workflow, create_checkpointer
from langgraph.checkpoint.memory import MemorySaver

wf = build_workflow()
app = wf.compile(checkpointer=MemorySaver())

result = app.invoke({
    'scientific_state': {
        'normalized_entities': {
            'drug_name': 'aspirin',
            'disease_name': 'colorectal cancer',
            'drug_id': 'DB00945',
            'disease_id': 'DOID:9256',
        },
        'literature_evidence': [],
        'traditional_evidence': [],
        'rwe_evidence': [],
        'serendipity_signals': [],
        'candidate_pool': [],
        'graph_predictions': [],
        'mechanism_dossiers': [],
        'molecular_safety_profiles': [],
        'translational_assessments': [],
        'negative_evidence': [],
        'contradictions': [],
        'rankings': [],
        'reports': [],
        'input_context': {},
    },
    'control_state': {'workflow_id': 'DEMO-001'},
    'audit_state': {},
    'portfolio_state': {},
    'registry_state': {'repurposing_entries': []},
}, {'configurable': {'thread_id': 'demo-1'}})

sci = result['scientific_state']
print(f'Candidates: {len(sci.candidate_pool)}')
print(f'Rankings: {len(sci.rankings)}')
print(f'Reports: {len(sci.reports)}')
print(f'Mechanisms: {len(sci.mechanism_dossiers)}')
print('Demo complete.')
"
```

Expected output: 1 candidate, 1 ranking, 3+ reports, 1+ mechanism dossier.

---

## Platform at a Glance

| Dimension | Status |
|-----------|:---:|
| Scientific domains | 12 (literature, ethnomedicine, RWE, serendipity, mechanism, omics, translational, portfolio, regulatory, safety, graph, post-market) |
| Enterprise capabilities | 8 (tenant isolation, RBAC, SSO federation, billing, admin console, self-service onboarding, observability, disaster recovery) |
| Lifecycle | INTAKE → POST_MARKET_MONITORING (full 15-stage governed workflow) |
| Quality gates | 12 binary gates at stage boundaries |
| Audit trail | Append-only, SHA-256 chained, workflow-scoped |
| Tests | 863 passing, 0 failures, 24 test suites |
| Architecture | CERTIFIED — 0 violations across all domains |
| Scientific validation | ρ=0.914 blind external validation |

---

## Architecture

Synthera has a **three-layer governed architecture:**

1. **Control Plane** — Routes work, evaluates quality gates, enforces governance limits, routes human review. Never performs scientific computation.

2. **Data Plane** — Scientific domains that compute evidence. Never route, retry, loop, or escalate. Computation only.

3. **Enterprise Layer** — Multi-tenant SaaS infrastructure. Tenant isolation, RBAC, SSO, billing, admin operations. Wraps the scientific platform without modifying it.

See [Architecture Documentation](docs/architecture/README.md) for details.

---

## Documentation

| Guide | Audience |
|-------|----------|
| [Installation Guide](docs/deployment/installation.md) | Engineers, operators |
| [Deployment Guide](docs/deployment/deployment.md) | DevOps, SRE |
| [Configuration Reference](docs/configuration/README.md) | Operators, admins |
| [API Reference](docs/api/README.md) | Developers, integrators |
| [Architecture Guide](docs/architecture/README.md) | Engineers, architects |
| [Scientific Workflows](docs/workflows/README.md) | Scientists, pilot customers |
| [Onboarding Tutorials](docs/onboarding/README.md) | New customers, tenant admins |
| [Operational Runbooks](docs/operations/README.md) | Operators, SRE |
| [Troubleshooting Guide](docs/operations/troubleshooting.md) | Support, operators |
| [Governance Documentation](docs/governance/README.md) | Auditors, compliance |
| [Support Playbooks](docs/support/README.md) | Support teams |
| [Versioning & Upgrades](docs/deployment/versioning.md) | Engineers, operators |

---

## Key Capabilities

### Scientific Discovery
- **Literature Intelligence** — Mines biomedical literature for therapeutic signals
- **Ethnomedicine Intelligence** — Surfaces traditional medicine knowledge with cultural provenance
- **Real-World Evidence** — Detects off-label, population, and adverse-event inversion signals
- **Serendipity Discovery** — Finds unexpected signals from failed trials, secondary endpoints
- **Mechanism Discovery** — Maps drug-target-disease mechanisms with competing explanations
- **Omics Intelligence** — Genomics, transcriptomics, proteomics biomarker fusion
- **Translational Evidence** — 9-dimensional readiness assessment (biomarker, endpoint, feasibility)
- **Portfolio Intelligence** — Multi-candidate prioritization with commercial, scientific, and safety dimensions

### Enterprise Platform
- **Tenant Isolation** — Complete data and operational separation per customer
- **RBAC** — 4-layer role-based access control with permission enforcement
- **SSO Federation** — Self-service wizard for Okta, Azure AD, Ping, Google Workspace, OneLogin, JumpCloud
- **Billing Integration** — Stripe-backed subscription management with usage-based invoicing
- **Self-Service Onboarding** — Zero-touch tenant provisioning from contract to active
- **Exportable Reports** — PDF, DOCX, JSON dossiers with full provenance

### Operations
- **Observability** — Platform watchdog, dependency monitoring, anomaly detection
- **Resilience** — Circuit breakers, recovery plans, automated failover
- **Disaster Recovery** — Backup automation, recovery runbooks

---

## Governance

Synthera is a **governed scientific platform.** Every output includes:

| Element | Requirement |
|---------|-------------|
| Provenance | Source, version, timestamp, pipeline hash for every claim |
| Uncertainty | Explicit uncertainty statements on every assessment |
| Contradictions | Competing evidence preserved, never suppressed |
| Negative evidence | Failed hypotheses and null results preserved |
| Human review | Mandatory before publication for high-impact decisions |
| Audit trail | Every decision recorded, append-only, SHA-256 chained |

**The platform never claims efficacy, predicts regulatory outcomes, or provides medical advice.**

---

## Testing

```bash
# Run all tests
python -m pytest tests/ -q

# Run a specific suite
python -m pytest tests/test_vs0002_literature.py -v

# Run the E2E workflow test
python -m pytest tests/test_e2e_workflow.py -v
```

Current status: **863 tests, 0 failures, 24 suites.**

---

## Project Structure

```
Discovery-Engine/
├── src/synthera/
│   ├── state/           # WorkflowState, state machine, governance limits
│   ├── control_plane/   # StageRouter, GateEvaluator, PolicyEngine
│   ├── data_plane/      # Scientific domains (literature, mechanism, etc.)
│   ├── enterprise/      # SaaS infrastructure (tenant, RBAC, billing, etc.)
│   ├── audit/           # Append-only audit service
│   ├── artifacts/       # Artifact validation
│   └── workflow.py      # LangGraph orchestration (27 nodes)
├── tests/               # 863 tests across 24 suites
├── docs/                # Documentation
│   ├── governance/      # Certified governance artifacts (39 artifacts)
│   ├── api/             # API reference
│   ├── architecture/    # Architecture documentation
│   ├── deployment/      # Installation and deployment guides
│   ├── configuration/   # Configuration reference
│   ├── onboarding/      # Customer onboarding tutorials
│   ├── workflows/       # Scientific workflow documentation
│   ├── operations/      # Runbooks and troubleshooting
│   └── support/         # Support playbooks
├── benchmarks/          # Validation artifacts
├── commercial/          # Commercial playbooks
└── pyproject.toml       # Package configuration
```

---

## Quick Links

- [Getting Started](docs/deployment/installation.md)
- [Running Your First Workflow](docs/workflows/quickstart.md)
- [Onboarding as a Customer](docs/onboarding/tenant-setup.md)
- [API Authentication](docs/api/authentication.md)
- [Governance Rules](docs/governance/rules.md)
- [Support](docs/support/README.md)

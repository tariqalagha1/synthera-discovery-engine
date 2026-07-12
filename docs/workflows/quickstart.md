# Scientific Workflow Documentation

## Quickstart: Running Your First Workflow

```python
from synthera.workflow import build_workflow, create_checkpointer
from langgraph.checkpoint.memory import MemorySaver

wf = build_workflow()
app = wf.compile(checkpointer=MemorySaver())

result = app.invoke({
    "scientific_state": {
        "normalized_entities": {
            "drug_name": "aspirin",
            "disease_name": "colorectal cancer",
            "drug_id": "DB00945",
            "disease_id": "DOID:9256",
        },
        "literature_evidence": [],
        "traditional_evidence": [],
        "rwe_evidence": [],
        "serendipity_signals": [],
        "candidate_pool": [],
        "graph_predictions": [],
        "mechanism_dossiers": [],
        "molecular_safety_profiles": [],
        "translational_assessments": [],
        "negative_evidence": [],
        "contradictions": [],
        "rankings": [],
        "reports": [],
        "input_context": {},
    },
    "control_state": {"workflow_id": "MY-FIRST-WF"},
    "audit_state": {},
    "portfolio_state": {},
    "registry_state": {"repurposing_entries": []},
}, {"configurable": {"thread_id": "my-first-thread"}})

sci = result["scientific_state"]
print(f"Candidates discovered: {len(sci.candidate_pool)}")
print(f"Rankings: {len(sci.rankings)}")
print(f"Mechanisms found: {len(sci.mechanism_dossiers)}")
print(f"Reports generated: {len(sci.reports)}")

# Access the top-ranked candidate
if sci.rankings:
    top = sci.rankings[0]
    print(f"Top candidate: {top.get('drug', 'unknown')} for {top.get('disease', 'unknown')}")
```

## Workflow Lifecycle

Synthera executes a governed 15-stage workflow:

1. **INTAKE** — Drug and disease identifiers submitted
2. **NORMALIZATION** — Identifiers normalized to standard ontologies (DrugBank, DOID)
3. **DISCOVERY** — 9 evidence domains run in sequence:
   - TDC (Therapeutic Data Commons) — candidate generation
   - TxGNN (Graph Neural Network) — drug-disease predictions
   - DeepChem — molecular safety profiling
   - Literature Intelligence — biomedical literature mining
   - Ethnomedicine — traditional medicine knowledge
   - Real-World Evidence — off-label, population signals
   - Serendipity — unexpected signal detection
   - Omics — genomics, transcriptomics, proteomics
   - Mechanism Discovery — target, pathway, biomarker mapping
4. **EVIDENCE_REVIEW** — All evidence aggregated and scored
5. **MECHANISM_VALIDATION** — Competing mechanisms evaluated
6. **EXPERIMENTAL_READINESS** — Feasibility assessed
7. **TRANSLATIONAL_REVIEW** — 9-dimensional readiness assessment
8. **RANKING** — Candidates aggregated and ranked
9. **PORTFOLIO** — Multi-candidate prioritization
10. **SCIENTIFIC_REVIEW** — Human review (mandatory for publication)
11. **GO / REVISE / HOLD / KILL** — Decision routing
12. **COMPLETE** — Publication of final evidence package
13. **POST_MARKET_MONITORING** — Continuous signal surveillance

## Quality Gates

12 quality gates are evaluated at stage boundaries:

| Gate | Stage | Checks |
|------|-------|--------|
| QG-01 | After INTAKE | Valid drug/disease identifiers |
| QG-02 | After NORMALIZATION | Ontology mapping successful |
| QG-03/04/05 | After DISCOVERY | Evidence domains produced output, confidence thresholds met |
| QG-06 | After MECHANISM_VALIDATION | Mechanism confidence sufficient |
| QG-07 | After EVIDENCE_REVIEW | All evidence domains reviewed |
| QG-08/09 | After EXPERIMENTAL_READINESS | Feasibility thresholds met |
| QG-10 | After TRANSLATIONAL_REVIEW | Translational readiness assessed |
| QG-11 | After SCIENTIFIC_REVIEW | Human review completed |
| QG-12 | Before COMPLETE | Publication requirements met |

## Understanding Results

Every workflow produces:

- **Candidates** — Drug-disease pairs with supporting evidence
- **Rankings** — Composite scores with domain contributions
- **Mechanism Dossiers** — Target, pathway, biomarker maps
- **Safety Profiles** — Molecular safety assessments
- **Reports** — Final evidence package, review report, post-market monitoring
- **Audit Trail** — Every decision recorded with provenance

## Governance

All outputs include:

- **Governance statements** — "This is hypothesis-generating, not proof of efficacy"
- **Uncertainty** — Explicit confidence intervals
- **Contradictions** — Competing evidence preserved
- **Negative evidence** — Null results and failures preserved
- **Provenance** — Source, version, pipeline hash

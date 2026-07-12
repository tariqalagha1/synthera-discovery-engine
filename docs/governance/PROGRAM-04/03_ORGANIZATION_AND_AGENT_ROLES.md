# ORGANIZATION AND AGENT ROLES

## 1. Executive Layer

### Program Director Agent

Accountable for mission, scope, budget, and program authorization.

### Planning Manager Agent

Builds and maintains the execution plan, reviews conflicts, and proposes revision strategies.

### Human Scientific Authority

Approves high-impact scientific transitions and publication.

### Intake Control Node (Control Plane)

Validates and accepts workflow intake hypotheses.

Artifact: `intake_hypothesis.json`.

### Publishing Node (Control Plane)

Assembles and publishes final evidence packages upon GO + COMPLETE.

Artifact: `final_evidence_package.json`.

## 2. Discovery Division

### Literature Intelligence Team

Worker roles:

- Search Strategist.
- Evidence Extractor.
- Systematic Review Analyst.
- Contradiction Analyst.
- Citation and Provenance Analyst.

Team Admin validates `evidence_map.json`.

### Ethnomedicine and Natural Medicine Team

Worker roles:

- Ethnomedicine Researcher.
- Medical Anthropology Analyst.
- Pharmacognosy Analyst.
- Natural Product Mapper.
- Cultural Context Reviewer.

Team Admin validates `traditional_evidence.json`.

### TDC Data Team

Worker roles:

- Disease Normalization Agent.
- Dataset Retrieval Agent.
- Harmonization Agent.
- Candidate Generation Agent.
- Data Quality Agent.

Team Admin validates `candidate_pool.json`.

## 3. Intelligence Division

### TxGNN Team

Worker roles:

- Graph Data Preparation Agent.
- Drug-Disease Inference Agent.
- Contraindication Detection Agent.
- Explanation Agent.
- Graph Confidence Agent.

Team Admin validates `graph_predictions.json`.

### Real-World Evidence Team

Worker roles:

- Cohort Definition Agent.
- Confounding Review Agent.
- Signal Detection Agent.
- Population Stratification Agent.
- RWE Evidence Grader.

Team Admin validates `rwe_signals.json`.

### Serendipity Signal Team

Worker roles:

- Adverse Effect Miner.
- Secondary Endpoint Miner.
- Failed Trial Miner.
- Unexpected Outcome Analyst.
- Repurposing Opportunity Analyst.

Team Admin validates `serendipity_signals.json`.

## 4. Validation Division

### Mechanism Discovery Team

Worker roles:

- Target Mapping Agent.
- Pathway Analysis Agent.
- Systems Biology Agent.
- Multi-omics Integration Agent.
- Biomarker Discovery Agent.

Team Admin validates `mechanism_dossier.json`.

### DeepChem Molecular Safety Team

Worker roles:

- Molecular Representation Agent.
- Property Prediction Agent.
- ADMET Agent.
- Toxicity Agent.
- Risk Flagging Agent.

Team Admin validates `molecular_safety_profile.json`.

### Translational Evidence Team

Worker roles:

- Clinical Pharmacology Agent.
- Human Relevance Agent.
- Exposure Feasibility Agent.
- Biomarker Translation Agent.
- Study Readiness Agent.

Team Admin validates `translational_readiness.json`.

## 5. Governance Division

### Aggregation Team

Produces unified ranking and evidence composition.

Artifact: `ranked_candidates.json`.

### Quality and Contract Team

Validates schema, contract, and quality gates.

Artifact: `quality_gate_report.json`.

### Audit and Registry Team

Writes append-only audit records and updates registries.

Artifacts:

- `audit_event.json`
- `registry_update.json`

### Portfolio Governance Team

Assesses value, feasibility, risk, and allocation.

Artifact: `portfolio_decision.json`.

## 6. Communication Rules

- Worker agents report only to their Team Admin.
- Team Admins report only to Division Directors.
- Division Directors report only to the Planning Manager.
- Planning Manager reports to the Program Director and Human Scientific Authority.
- No direct cross-team chat is permitted.
- Cross-team data exchange occurs through validated artifacts and state updates.
- Agents may not modify artifacts owned by another team.

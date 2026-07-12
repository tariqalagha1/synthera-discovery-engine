# SYSTEM ARCHITECTURE

## 1. Architecture Style

The platform uses:

- Hermes Agent CLI for organizational execution.
- LangGraph for stateful orchestration.
- Domain-isolated scientific engines.
- Typed artifact contracts.
- Event-driven control-plane transitions.
- Persistent checkpointing.
- Human-in-the-loop review.
- Registry-backed institutional memory.

## 2. Planes

### Control Plane

Owns:

- Routing.
- Policy.
- retries.
- loops.
- quality gates.
- costs.
- human escalation.
- publication.
- termination.

### Data Plane

Owns scientific computation only.

## 3. Major Services

- API Gateway.
- Authentication and Authorization.
- Tenant and Workspace Service.
- Workflow Orchestrator.
- Hermes Program Executor.
- State Store.
- Artifact Store.
- Evidence Store.
- Scientific Engine Adapters.
- Quality Gate Service.
- Audit Service.
- Registry Service.
- Report Service.
- Cost and Usage Service.
- Notification Service.
- Admin Console.

## 4. Scientific Subgraphs

- Literature Subgraph.
- Ethnomedicine Subgraph.
- RWE Subgraph.
- Serendipity Subgraph.
- TDC Subgraph.
- TxGNN Subgraph.
- Mechanism Subgraph.
- DeepChem Subgraph.
- Translational Subgraph.
- Aggregation Subgraph.

## 5. Ownership Boundaries

- Scientific engines do not own workflow state.
- The control plane does not alter scientific results.
- Team agents produce artifacts but do not promote candidates.
- Aggregation composes evidence but does not approve publication.
- Portfolio Governance prioritizes but does not rewrite scientific evidence.
- Human Scientific Authority may approve, reject, revise, or hold.
- Audit services are append-only.
- Registry services preserve historical state.

## 6. Runtime Flow

1. Intake accepted.
2. Contract validation.
3. Disease and drug normalization.
4. Parallel discovery execution.
5. Evidence composition.
6. Mechanism and safety validation.
7. Translational review.
8. Candidate ranking.
9. quality gate evaluation.
10. human scientific review.
11. GO, REVISE, HOLD, KILL, or COMPLETE.
12. registry update.
13. report publication.

## 7. Storage

### Transactional Store

- tenants.
- users.
- projects.
- workflows.
- approvals.
- billing metadata.

### Scientific State Store

- versioned workflow state.
- checkpoints.
- engine outputs.
- confidence and uncertainty.

### Artifact Store

- JSON artifacts.
- reports.
- evidence packages.
- model cards.
- reproducibility bundles.

### Graph Store

- drug-disease-target-pathway relationships.
- evidence links.
- mechanism atlas.

### Audit Store

Append-only event log.

## 8. Security Architecture

- Tenant isolation.
- RBAC.
- least privilege.
- encrypted secrets.
- encrypted data at rest and in transit.
- immutable audit records.
- signed artifacts.
- sensitive dataset controls.
- environment separation.
- dependency scanning.
- model and dataset version controls.

## 9. Availability and Recovery

- Idempotent nodes.
- checkpoint recovery.
- bounded retries.
- dead-letter handling.
- resumable workflows.
- deterministic failure classification.
- state migration versioning.
- backup and restore.

## 10. Deployment

Recommended initial deployment:

- Containerized services.
- PostgreSQL for transactional data.
- Object storage for artifacts.
- Graph database for knowledge relationships.
- Redis for short-lived coordination where needed.
- LangGraph runtime service.
- Hermes CLI execution workers.
- isolated scientific engine workers.
- observability stack.

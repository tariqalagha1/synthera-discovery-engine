# 15B — ENFORCEMENT OWNERSHIP TABLE

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 15B_ENFORCEMENT_OWNERSHIP  
**Version:** 1.0  
**Companion to:** 15_GOVERNANCE_LIMITS.md  

---

## Enforcement Owner → Limits

| Enforcement Owner | Limits Enforced | Enforcement Layer |
|-------------------|----------------|-------------------|
| **Stage Router** | WL-02, WL-03 | LangGraph control plane |
| **Revision Strategy Planner** | WL-01, RL-01, RL-02 | LangGraph control plane |
| **Budget and Cost Guard** | WL-04, WL-05, RS-04 | LangGraph control plane |
| **Quality Gate Evaluator** | EL-01, EL-02, EL-03, EL-04, EL-05, RL-04 | LangGraph control plane |
| **Human Review Router** | RL-03, HL-01, HL-02 | LangGraph control plane |
| **Publication Authority Node** | HL-03 | LangGraph control plane |
| **Contract Validator** | AL-01 | LangGraph control plane |
| **Checkpoint Manager** | AL-02, AL-03 | LangGraph control plane |
| **Workflow Orchestrator** | WL-06, RS-01, RS-02, RS-03 | Container orchestration |
| **Cost and Usage Service** | RS-05 | Application layer |
| **Audit Service** | AL-04 | Application layer |
| **Tenant and Workspace Service** | RS-06 | Application layer |

## Limit Class Distribution by Owner

| Enforcement Owner | 🔴 Hard | 🟡 Soft | 🔵 Escalation |
|-------------------|---------|---------|---------------|
| Stage Router | 2 | 0 | 0 |
| Revision Strategy Planner | 3 | 0 | 0 |
| Budget and Cost Guard | 2 | 0 | 0 |
| Quality Gate Evaluator | 3 | 1 | 2 |
| Human Review Router | 0 | 0 | 3 |
| Publication Authority Node | 0 | 1 | 0 |
| Contract Validator | 0 | 1 | 0 |
| Checkpoint Manager | 1 | 1 | 0 |
| Workflow Orchestrator | 1 | 3 | 0 |
| Cost and Usage Service | 0 | 1 | 0 |
| Audit Service | 1 | 0 | 0 |
| Tenant and Workspace Service | 1 | 0 | 0 |
| **TOTAL** | **14** | **8** | **5** |

## Owner Hierarchy

```
Control Plane (LangGraph)
├── Stage Router ───────────── WL-02, WL-03
├── Revision Strategy Planner ─ WL-01, RL-01, RL-02
├── Budget and Cost Guard ──── WL-04, WL-05, RS-04
├── Quality Gate Evaluator ─── EL-01, EL-02, EL-03, EL-04, EL-05, RL-04
├── Human Review Router ────── RL-03, HL-01, HL-02
├── Publication Authority ──── HL-03
├── Contract Validator ─────── AL-01
└── Checkpoint Manager ─────── AL-02, AL-03

Application Layer
├── Cost and Usage Service ─── RS-05
├── Audit Service ──────────── AL-04
└── Tenant Service ─────────── RS-06

Container Orchestration
└── Workflow Orchestrator ──── WL-06, RS-01, RS-02, RS-03
```

## No Single Point of Enforcement Failure

If any enforcement owner fails:
- Stage Router failure → workflows cannot proceed (fail-closed, safe)
- Budget Guard failure → cost tracking continues at application layer (RS-05)
- Gate Evaluator failure → all gates fail → human review required (fail-safe)
- Human Review Router failure → escalations queue (HL-02 timeout still active)
- Checkpoint Manager failure → workflow resumes from last persisted checkpoint

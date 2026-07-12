# Synthera Organizational Skill Registry

**Generated:** 2026-07-11
**Version:** 1.0.0
**Status:** CERTIFIED
**Total Skills:** 10

## Registry

| Skill ID | Name | Category | Origin | Version |
|----------|------|----------|--------|---------|
| SKILL-SAFETY-0001 | Signal Detection ≠ Causality | Safety | REAL-STUDY-002 | 1.0.0 |
| SKILL-SAFETY-0002 | Safety Decision Taxonomy | Safety | REAL-STUDY-002 | 1.0.0 |
| SKILL-TRANSLATIONAL-0001 | Historical Negative Trial Protection | Translational | REAL-STUDY-001 | 1.0.0 |
| SKILL-COMMITTEE-0001 | Preserve Productive Disagreement | Committee | RS-001, RS-002 | 1.0.0 |
| SKILL-GOVERNANCE-0001 | Confidence Inflation Detection | Governance | REAL-STUDY-002 | 1.0.0 |
| SKILL-MEMORY-0001 | Precedents Inform But Do Not Control | Memory | RS-001, RS-002 | 1.0.0 |
| SKILL-FEDERATION-0001 | External Failure Isolation | Federation | RS-001, RS-002 | 1.0.0 |
| SKILL-ORCHESTRATION-0001 | Graceful Specialist Degradation | Orchestration | Phase-1 RT | 1.0.0 |
| SKILL-CONSTITUTION-0001 | Uncertainty Preservation | Constitution | REAL-STUDY-002 | 1.0.0 |
| SKILL-SCIENTIFIC-0001 | Contradiction Preservation | Scientific | RS-001, RS-002 | 1.0.0 |

## Skill Dependency Graph

```
synthera-constitution-uncertainty-preservation
├── synthera-governance-confidence-inflation
└── synthera-committee-disagreement

synthera-committee-disagreement
├── synthera-scientific-contradiction-preservation
└── synthera-constitution-uncertainty-preservation

synthera-memory-precedent-advisory
└── synthera-translational-trial-protection

synthera-federation-failure-isolation
└── synthera-orchestration-graceful-degradation

synthera-safety-signal-detection
├── synthera-safety-decision-taxonomy
└── synthera-constitution-uncertainty-preservation
```

## Coverage by Organizational Layer

| Layer | Skills | Coverage |
|-------|--------|:--------:|
| Constitution | SKILL-CONSTITUTION-0001 | ✓ |
| Safety | SKILL-SAFETY-0001, SKILL-SAFETY-0002 | ✓ |
| Translational | SKILL-TRANSLATIONAL-0001 | ✓ |
| Committee | SKILL-COMMITTEE-0001 | ✓ |
| Governance | SKILL-GOVERNANCE-0001 | ✓ |
| Memory | SKILL-MEMORY-0001 | ✓ |
| Federation | SKILL-FEDERATION-0001 | ✓ |
| Orchestration | SKILL-ORCHESTRATION-0001 | ✓ |
| Scientific | SKILL-SCIENTIFIC-0001 | ✓ |

## Upgradeability

All skills are additive. No skill requires modification to planner, orchestrator, supervisors, committee, executive, workforce, memory, federation, or constitution. Skills operate as advisory guardrails loaded at mission execution time.

## Certification Status

All 10 skills: **CERTIFIED**

Each skill has been validated against:
- Constitutional principle alignment
- Originating mission traceability
- Cross-skill compatibility (no conflicts)
- Additive-only design (no existing component modification required)

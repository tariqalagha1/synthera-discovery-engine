# Synthera Revised Execution Roadmap

**Document ID:** RECON-0008
**Generated:** 2026-07-10
**Status:** AUTHORITATIVE BASELINE — Supersedes 13_IMPLEMENTATION_ROADMAP.md as the single source of truth for remaining work

---

## 1. Roadmap Philosophy

The original roadmap (13_IMPLEMENTATION_ROADMAP.md) described 4 phases of implementation with sequential build order. Approximately 82% of the original plan is complete. The remaining 18% must be prioritized against commercial reality:

- Synthera needs a first paying customer within 12 months
- A governed pilot can run today with manual operational overhead
- Production readiness requires 5 specific items before scale

This revised roadmap reflects: what was done, what remains, and in what order.

---

## 2. What Was Done (Phases 0-2 + Partial 3-4)

```
Phase 0 — Governance Baseline          ✅ COMPLETE
  └─ 39 certified artifacts, architecture PASS

Phase 1 — Core Runtime MVP             ✅ COMPLETE
  └─ VS-0001 through VS-0006
  └─ 209 tests, full governed workflow

Phase 2 — Discovery Expansion          ✅ COMPLETE
  └─ VS-0002 through VS-0006, VS-0010, VS-0012
  └─ Literature, Ethnomedicine, RWE, Serendipity, Mechanism, Omics
  └─ External Integration (18 sources)
  └─ NOTE: Translational Evidence (CAP-032) deferred to P3 backlog

Phase 3 — Enterprise SaaS              ⚠️ 80% COMPLETE
  └─ VS-0008 (Tenant, RBAC, Auth, Secrets, Metering, Organization)
  └─ MISSING: Admin Console, Billing Integration, Observability, DR

Phase 4 — Scientific Scale             ⚠️ 60% COMPLETE
  └─ VS-0007 (Portfolio), VS-0009 (Collaboration), VS-0011 (Regulatory)
  └─ MISSING: Configurable Scoring, Advanced Graph, Federated Integrations

Phase 2 Validation                     ✅ COMPLETE
  └─ MISSION-0100 through 0104
  └─ ρ=0.914 blind validation

Commercial Validation (PROGRAM-06)     ✅ COMPLETE
  └─ MISSION-0200 through 0204
  └─ Customer discovery, pricing, pilot design, workflow, ROI

Go-To-Market (PROGRAM-07)              🟢 IN PROGRESS
  └─ MISSION-0300: Target Account Selection ✅
```

---

## 3. Revised Execution Phases

### Phase 5: First Customer Readiness (Weeks 1-9)

**Goal:** Synthera is deployable to first pilot customer with minimal operational overhead.

| Week | Deliverable | Backlog ID |
|:----:|-------------|:----------:|
| 1-3 | Data Upload Portal with validation-on-upload | BL-001 |
| 4-5 | Human Review Queue with SLA escalation | BL-002 |
| 6-9 | Exportable Report Generation (auto-generated PDF) | BL-003 |

**Exit condition:** Customer can upload data independently, dossiers are reviewed within SLA, and professional reports are auto-generated. Pilot Manager overhead reduced by 50%.

### Phase 6: First Revenue (Weeks 10-20)

**Goal:** First paying customer converts from pilot to annual subscription.

| Week | Deliverable | Backlog ID |
|:----:|-------------|:----------:|
| 10-11 | Billing Integration (Stripe) | BL-005 |
| 12-15 | Admin Console MVP (CLI-based) | BL-004 |
| 16-18 | SSO Self-Service Wizard | BL-006 |
| 19-20 | Self-Service Tenant Provisioning | BL-007 |

**Exit condition:** Customer can be billed automatically. Admin operations (tenant, RBAC, workspace) are self-service via CLI. Customer IT team provisions SSO without Synthera engineer.

### Phase 7: Production Scale (Weeks 21-30)

**Goal:** Platform is production-grade. Enterprise SLAs can be offered.

| Week | Deliverable | Backlog ID |
|:----:|-------------|:----------:|
| 21-24 | Observability Stack (Prometheus + Grafana + alerting) | BL-008 |
| 25-27 | Disaster Recovery Plan + Backup Automation | BL-009 |
| 28 | Automated Source Health Monitoring | BL-010 |
| 29-30 | Compound Name Fuzzy Matching | BL-011 |

**Exit condition:** 99.9% SLA can be offered. Platform degradation detected before customer reports. Data durability guaranteed. Source failures alerted within 15 minutes.

### Phase 8: Scope Completion (Weeks 31-54)

**Goal:** Close remaining gaps from original scope. No new capabilities — only what was planned.

| Priority | Deliverable | Backlog ID | Effort |
|:--------:|-------------|:----------:|:------:|
| P3 | Translational Evidence Domain | BL-012 | 3-4 weeks |
| P3 | Knowledge Registries | BL-013 | 4-6 weeks |
| P3 | Tenant-Specific Data Retention | BL-014 | 1-2 weeks |
| P3 | Configurable Scoring Policies | BL-015 | 3-4 weeks |
| P3 | POST_MARKET_MONITORING Loop | BL-016 | 2-3 weeks |

**Exit condition:** Original PRD scope is 100% complete. All 12 scientific domains operational. All SaaS requirements met. Platform is feature-complete per v1 specification.

---

## 4. What Stops Here

The following items from the original roadmap are formally deferred beyond v1:

| Item | Reason |
|------|--------|
| Advanced Graph Intelligence (CAP-039) | TxGNN basic adapter sufficient. Advanced graph analytics is a v2 feature. |
| Federated Integrations (CAP-040) | 18 sources already integrated. Federated model is ecosystem play for v2+. |
| Full Admin Console Web UI | CLI-based admin sufficient for customers 1-10. Web UI is v1.5. |
| On-Premise Deployment | Explicitly excluded in original architecture. Cloud-native only. |
| CI/CD Pipeline | Manual testing acceptable for team of 1-3 engineers. Add when hiring scales. |

**These are NOT scope gaps. They are deliberate deferrals with documented rationale.**

---

## 5. Build Order Principles (Unchanged from Original)

1. Contracts before code.
2. State model before nodes.
3. Control plane before scientific adapters.
4. Quality gates before publication.
5. Audit before scale.
6. One certified vertical slice before parallel expansion.

---

## 6. What Must Never Change (Constitutional)

- Control plane / data plane separation
- Human review mandatory before publication
- Audit trail append-only, immutable
- Evidence provenance required for every claim
- Negative evidence always preserved
- Traditional use = hypothesis only, not proof
- No medical advice, diagnosis, or prescribing
- Scientific nodes never route, retry, loop, or escalate

---

## 7. First Customer Timeline

```
Week 1-3:    P0 Optimizations (Data Upload + Review Queue)
Week 4:      Begin outreach to Tier 1 accounts (Apellis, Intra-Cellular, Pliant)
Week 5-6:    First pilot contract signed
Week 7-9:    Exportable reports complete
Week 10-13:  First pilot onboarding + first dossiers
Week 14-20:  Billing + Admin + SSO ready for conversion
Week 21-22:  First pilot conversion → first $200K ARR
```

**Target: First $200K ARR within 22 weeks (5.5 months).**

---

## 8. Summary

| Metric | Value |
|--------|:-----:|
| Original planned capabilities | 33 |
| Complete | 24 (73%) |
| Partial | 3 (9%) |
| Missing | 6 (18%) |
| Added outside scope | 7 (commercial + validation) |
| Backlog items remaining | 16 |
| Estimated weeks to 100% original scope | 36-54 |
| Weeks to first customer ready | 9 |
| Weeks to first revenue | 22 |
| Current regression tests | 209 (all passing) |
| Architecture certification | PASS (0 unresolved blockers) |
| Scientific validation | ρ=0.914 blind validation |

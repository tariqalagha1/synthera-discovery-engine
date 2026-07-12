# 18B — ENGINE COMPATIBILITY MATRIX

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 18B_ENGINE_COMPATIBILITY_MATRIX  
**Version:** 1.0  
**Status:** CERTIFICATION ARTIFACT  
**Purpose:** Engine-to-adapter compatibility, feature support, and upgrade rules  
**Depends on:** 18_ENGINE_ADAPTER_SPEC, 18A_ADAPTER_INTERFACE_SPEC  

---

## 1. Engine ↔ Adapter Compatibility

| # | Engine | Adapter Name | Protocol | Isolation | Artifact (07) | Team Owner (03) |
|---|--------|-------------|----------|-----------|---------------|-----------------|
| 1 | Literature Intelligence | `LiteratureAdapter` | HTTP REST | Container | `evidence_map.json` | Literature Intelligence Team |
| 2 | Ethnomedicine Engine | `EthnomedicineAdapter` | HTTP REST | Container | `traditional_evidence.json` | Ethnomedicine and Natural Medicine Team |
| 3 | Real-World Evidence Engine | `RWEAdapter` | HTTP REST / gRPC | Container | `rwe_signals.json` | Real-World Evidence Team |
| 4 | Serendipity Signal Engine | `SerendipityAdapter` | HTTP REST | Container | `serendipity_signals.json` | Serendipity Signal Team |
| 5 | TDC (Therapeutics Data Commons) | `TDCAdapter` | Python library | Container | `normalized_context.json`, `candidate_pool.json` | TDC Data Team |
| 6 | TxGNN Graph Reasoner | `TxGNNAdapter` | Python library / HTTP | Container | `graph_predictions.json` | TxGNN Team |
| 7 | Mechanism Discovery Engine | `MechanismAdapter` | HTTP REST | Container | `mechanism_dossier.json` | Mechanism Discovery Team |
| 8 | DeepChem Molecular Safety | `DeepChemAdapter` | Python library | Container | `molecular_safety_profile.json` | DeepChem Molecular Safety Team |
| 9 | Translational Evidence Engine | `TranslationalAdapter` | HTTP REST | Container | `translational_readiness.json` | Translational Evidence Team |
| 10 | Aggregation Engine | `AggregationAdapter` | Python library | Container | `ranked_candidates.json` | Aggregation Team |

---

## 2. Feature Support Matrix

| Engine | init | validate | execute | pause | resume | cancel | rollback | health | metrics | shutdown |
|--------|:----:|:--------:|:-------:|:-----:|:------:|:------:|:--------:|:------:|:-------:|:--------:|
| Literature | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Ethnomedicine | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ |
| RWE | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Serendipity | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ |
| TDC | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| TxGNN | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Mechanism | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ |
| DeepChem | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Translational | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Aggregation | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ |

**Legend:** ✅ = Supported. ❌ = Not supported (engine is stateless; pause/resume/rollback not applicable).

**Notes:**
- `pause`/`resume`/`rollback` supported only for stateful/long-running engines (TDC, TxGNN, DeepChem)
- `cancel` supported universally — control plane may kill any execution
- `health` and `metrics` supported universally

---

## 3. Version Compatibility

### 3.1 Adapter Version ↔ Engine Version

| Engine | Adapter v1.0 | Engine Version(s) Supported | Notes |
|--------|-------------|---------------------------|-------|
| Literature | 1.0.0 | PubMed API (current), Semantic Scholar API v1 | REST APIs versioned by provider |
| Ethnomedicine | 1.0.0 | Custom ethnomedicine KB v1 | Internal knowledge base |
| RWE | 1.0.0 | OMOP CDM v5.3+, FHIR R4 | Standard data models |
| Serendipity | 1.0.0 | FAERS (current quarter), ClinicalTrials.gov API v2 | Quarterly data refresh |
| TDC | 1.0.0 | TDC >= 0.4.0 | Python package version |
| TxGNN | 1.0.0 | TxGNN >= 0.1.0 | Python package + pretrained models |
| Mechanism | 1.0.0 | Custom pathway KB v1 | Internal knowledge base |
| DeepChem | 1.0.0 | DeepChem >= 2.7.0 | Python package version |
| Translational | 1.0.0 | Custom translational KB v1 | Internal knowledge base |
| Aggregation | 1.0.0 | N/A (pure logic) | No external dependency |

### 3.2 Adapter Version ↔ Control Plane Version

| Adapter Version | Minimum Control Plane Version | Maximum Control Plane Version |
|----------------|------------------------------|------------------------------|
| 1.0.x | 1.0.0 | 1.x.x |
| 2.0.x (future) | 2.0.0 | 2.x.x |

**Rule:** Adapter MAJOR version SHALL match control plane MAJOR version. MINOR and PATCH updates are backward-compatible within the same MAJOR.

---

## 4. Security Support

| Engine | Auth Required | Network Access | Secrets | Data Classification | Notes |
|--------|:------------:|:-------------:|:-------:|:-------------------:|-------|
| Literature | API key | Outbound: PubMed, Semantic Scholar | API key in vault | INTERNAL | Public APIs; no PHI |
| Ethnomedicine | None | None (local KB) | None | INTERNAL | Local knowledge base |
| RWE | API key | Outbound: OMOP/FHIR endpoints | API key, DB creds in vault | CONFIDENTIAL | May contain patient-level data (de-identified) |
| Serendipity | API key | Outbound: FAERS, ClinicalTrials.gov | API key in vault | INTERNAL | Public datasets |
| TDC | None | None (local library) | None | INTERNAL | Local computation |
| TxGNN | None | None (local library) | None | INTERNAL | Local computation; pretrained models |
| Mechanism | None | None (local KB) | None | INTERNAL | Local knowledge base |
| DeepChem | None | None (local library) | None | INTERNAL | Local computation |
| Translational | None | None (local KB) | None | CONFIDENTIAL | May reference unpublished data |
| Aggregation | None | None (local logic) | None | INTERNAL | Pure computation |

---

## 5. Failure Handling

| Engine | Common Failure Modes | Dominant Failure Class | Recovery Strategy |
|--------|---------------------|----------------------|-------------------|
| Literature | API rate limit, network timeout, malformed query | EXECUTION_TIMEOUT | Retry with backoff (WL-02) |
| Ethnomedicine | KB unavailable, cultural context mismatch | DATA_INSUFFICIENT | HOLD (await KB) or REVISE |
| RWE | Cohort too small, confounded data, privacy filter | DATA_QUALITY_FAILURE | REVISE (Population Restratification) |
| Serendipity | No signals found, false positive pattern | DATA_INSUFFICIENT | HOLD or KILL (no signal) |
| TDC | Dataset unavailable, normalization failure | DATA_QUALITY_FAILURE | REVISE (retry normalization) |
| TxGNN | Graph too large, no edges found, OOM | EXECUTION_TIMEOUT | Retry or REVISE (narrow scope) |
| Mechanism | No pathway found, contradictory targets | BIOLOGICAL_PLAUSIBILITY_FAILURE | REVISE (Mechanism Reframing) |
| DeepChem | Invalid SMILES, ADMET prediction failure, toxicity flag | SAFETY_REJECTION | KILL (non-mitigable) or Human Review |
| Translational | No human data, poor translatability score | DATA_INSUFFICIENT | HOLD |
| Aggregation | Division by zero, NaN scores | DATA_QUALITY_FAILURE | REVISE (retry with validated inputs) |

---

## 6. Performance Expectations

| Engine | Typical Latency | P95 Latency | Input Size | Output Size | Memory |
|--------|:--------------:|:----------:|:----------:|:-----------:|:------:|
| Literature | 5–30s | 60s | <1 KB | 100 KB–5 MB | 256 MB |
| Ethnomedicine | 1–10s | 20s | <1 KB | 10–500 KB | 128 MB |
| RWE | 30–120s | 180s | 1–10 KB | 500 KB–10 MB | 1 GB |
| Serendipity | 10–60s | 90s | <1 KB | 100 KB–2 MB | 512 MB |
| TDC | 10–60s | 90s | 1–10 KB | 50 KB–5 MB | 2 GB |
| TxGNN | 30–300s | 240s | 1–50 KB | 100 KB–50 MB | 8 GB |
| Mechanism | 5–30s | 45s | <1 KB | 10–500 KB | 512 MB |
| DeepChem | 60–600s | 480s | 1–10 KB | 10 KB–1 MB | 4 GB |
| Translational | 5–20s | 30s | <1 KB | 10–500 KB | 256 MB |
| Aggregation | 1–10s | 15s | 1–10 MB | 50–500 KB | 512 MB |

---

## 7. Upgrade Rules

### 7.1 Adapter Upgrade

| Change Type | Impact | Action Required |
|------------|--------|----------------|
| PATCH (bug fix) | No schema change | Deploy without workflow interruption. In-flight workflows complete with old version. New workflows use new version. |
| MINOR (new feature) | Backward-compatible schema addition | Deploy with canary. Validate against existing workflow inputs. No migration needed. |
| MAJOR (breaking change) | Schema incompatibility | All workflows must complete or be terminated before upgrade. New adapter registered under new version. Old adapter deprecated per §8. State migration may be required. |

### 7.2 Engine Upgrade

| Change Type | Impact | Action Required |
|------------|--------|----------------|
| Engine version change | Output may differ for same input | Adapter version bumped (MINOR). Reproducibility record captures version delta. Previous results preserved in registry. |
| Model version change | Predictions may differ | Adapter version bumped (MINOR). Model version recorded in audit. Reproducibility score may decrease. |
| Data version change | Input corpus changes | Adapter version bumped (MINOR). Data version recorded. Workflow provenance updated. |

### 7.3 Rollback

- Adapter rollback to previous PATCH version is safe (no migration).
- Adapter rollback to previous MINOR version requires workflow restart.
- Adapter rollback across MAJOR versions is not supported.

---

## 8. Deprecation Policy

| Phase | Timeline | Action |
|-------|----------|--------|
| **Announcement** | Day 0 | New adapter version registered. Old version marked DEPRECATED in capability manifest. All new workflows use new adapter. |
| **Grace Period** | 30 days | Old adapter continues to serve in-flight workflows. No new workflows may bind to deprecated adapter. Warning logged on each use. |
| **Sunset** | Day 30+ | Deprecated adapter shutdown. Any remaining in-flight workflows migrated or terminated. Adapter deregistered. |
| **Removal** | Day 60+ | Deprecated adapter code removed. Audit records retained. |

---

## 9. Certification Status

| Engine | Adapter Spec | Interface Compliance | Security Review | Performance Validated |
|--------|:-----------:|:-------------------:|:-------------:|:--------------------:|
| Literature | PENDING | PENDING | PENDING | PENDING |
| Ethnomedicine | PENDING | PENDING | PENDING | PENDING |
| RWE | PENDING | PENDING | PENDING | PENDING |
| Serendipity | PENDING | PENDING | PENDING | PENDING |
| TDC | PENDING | PENDING | PENDING | PENDING |
| TxGNN | PENDING | PENDING | PENDING | PENDING |
| Mechanism | PENDING | PENDING | PENDING | PENDING |
| DeepChem | PENDING | PENDING | PENDING | PENDING |
| Translational | PENDING | PENDING | PENDING | PENDING |
| Aggregation | PENDING | PENDING | PENDING | PENDING |

**Certification status:** All engines are PENDING adapter implementation. This artifact (18/18A/18B) defines the specification against which each engine adapter SHALL be certified during Phase 1 implementation. Engine-specific adapter certification is outside the scope of architecture certification.

---

## 10. Cross-References

| This Matrix (§) | References | 
|-----------------|-----------|
| §1 Engine inventory | 00 Core Scientific Domains, 18 §2.3 |
| §2 Feature support | 18A §3 (methods) |
| §3 Version compatibility | 18 §12 (versioning) |
| §4 Security | 12 Security and SaaS Model, 02 §8 |
| §5 Failure handling | 10 Failure and Revision Policy, 18 §5.1 |
| §6 Performance | 15 RS-01 (CPU), RS-02 (Memory), WL-04 (timeout) |
| §7 Upgrade rules | 18 §12 (versioning) |
| §8 Deprecation | 18 §3 (lifecycle — SHUTDOWN state) |

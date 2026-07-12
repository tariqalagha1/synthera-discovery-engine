# Customer Journey Report — MISSION-0203

**Document ID:** CJRN-0203-001
**Version:** 1.0
**Platform:** Synthera Discovery OS v2

---

## 1. Journey Philosophy

A great customer journey is not measured by feature count or uptime. It's measured by one thing:

> *How long between "I have a problem" and "I have an answer"?*

Every hour between those two moments is a design debt. Every hour we remove is a competitive moat.

The ideal journey: customer experiences value before they experience friction. By the time they encounter their first platform limitation, they already have a novel hypothesis on screen and they don't care about the limitation — they care about the hypothesis.

---

## 2. Journey Map — Ideal State (Post-Optimization)

### PHASE 0: First Contact to Contract (Days 1-7)

```
Day 1 — 09:00: CSO of mid-size biotech reads Synthera benchmark paper.
                   "Blind-validated at ρ=0.914 against expert panels."
         09:15: Visits synthera.io. Clicks "Qualify for Pilot."

         09:16: Intake form loads. 7 questions. 3 minutes.
                 Q1: Annual R&D budget? [>$50M ✓]
                 Q2: Active pipeline programs? [8 ✓]
                 Q3: Repurposing-interest compounds? [5 ✓]
                 ...
                 Score: 92/100. Status: QUALIFIED.

         09:20: "Your organization qualifies for the Synthera Pilot Program.
                 $50,000. 90 days. 15 seats. All evidence domains.
                 Expected first results: Day 10.
                 Schedule a 30-minute call with our scientific team."

         09:21: 30-minute call booked for Day 3.

Day 3 — 14:00: Discovery call. 30 minutes.
                 Synthera Scientific Analyst (not sales) walks through:
                 - How Synthara would evaluate 3 of their pipeline compounds
                 - What evidence domains would contribute
                 - What a GO/NO-GO recommendation looks like
                 - Pilot scope: which compounds, which decisions
                 CSO: "This is exactly what we need. Send the contract."

         14:30: Contract sent. Standard pilot agreement. Pre-approved template.

Day 5 — 10:00: Contract signed. $50K payment processed.

         10:01: Automated provisioning triggered.
                 Tenant created. RBAC roles configured. Workspaces built.
                 Welcome email sent: SSO setup link, getting started guide.

         10:15: CSO forwards SSO setup link to IT.

Day 5 — 11:00: IT admin completes SSO wizard.
                 Selects: Okta. Enters metadata URL. Clicks "Test."
                 Connection verified. Maps groups: "scientists" → Scientist role.
                 Clicks "Deploy." Done.

         11:15: CSO logs in via SSO. First login. Synthera workspace appears.
                 Empty — ready for data.

         11:30: CSO assigns internal champion. Champion receives platform access.

Day 5 — 14:00: Champion logs in. Sees data upload portal.
                 "Upload your pipeline data. Required: compound name, SMILES,
                  indication, development stage. Optional: mechanism, ADME, trials."

         14:30: Champion uploads pipeline CSV (12 compounds).

         14:31: Platform validates on upload.
                 "12 compounds detected. Completeness: 83%.
                  Missing: 2 SMILES strings (compounds 7, 11).
                  1 invalid SMILES (compound 4).
                  Fix and re-upload, or proceed with 83%?"

         14:35: Champion fixes 3 issues. Re-uploads.
                 "12 compounds. Completeness: 100%. All SMILES valid.
                  Proceeding to normalization."

         14:36: Automated normalization begins.
                 12 compounds → DrugBank/ChEMBL/PubChem mapping.
                 10 mapped at >90% confidence (auto-accepted).
                 2 flagged at 75% confidence (analyst queue).

Day 6 — 09:00: Synthera Scientific Analyst reviews 2 ambiguous mappings.
                 "Compound research code XYZ-123 → likely Sitagliptin (87%).
                  Confirm?" → Approved.
                 "Compound research code ABC-789 → ambiguous. 2 candidates."
                  → Analyst resolves with one customer email.

         10:00: All 12 compounds mapped. Data quality audit generated.
                 "12 compounds, 7 evidence domains enabled. Ready for discovery."

Day 7 — 11:00: Mid-onboarding gate review (30 min call).
                 Data quality: PASS. Normalization: PASS. Sources: all green.
                 Gate: GO. Phase 2 begins.
```

**Phase 0 duration: 7 days.** (Current: 14-30 days)

---

### PHASE 1: First Value (Days 8-14)

```
Day 8 — 06:00: Automated workflow begins.
                 12 compounds submitted to governed pipeline.
                 INTAKE → NORMALIZATION → EVIDENCE (parallel domains).

         12:00: First 5 dossiers complete.
                 Literature evidence: 847 papers extracted.
                 RWE signals: 3 off-label trends detected.
                 Mechanism analysis: 5 compounds have known targets.
                 Serendipity: 1 compound flagged — secondary endpoint signal
                 from failed 2019 trial.
                 Ethnomedicine: 2 compounds have traditional use records.

         12:01: Dossiers enter human review queue.
                 Customer science team notified: "5 dossiers ready for review.
                 SLA: 5 business days. Oldest: 0 days."

Day 8 — 14:00: Science team lead opens first dossier.
                 Compound: Metformin analog MTF-202.
                 Current indication: Type 2 diabetes.
                 Synthera confidence for repurposing to NAFLD: 0.74.
                 Evidence: Mechanism (strong), Literature (moderate), RWE (weak).
                 Contradiction: One study shows hepatotoxicity at high dose.
                 Reviews in 20 minutes. Annotates: "Check dose range for tox."
                 Verdict: WORTH INVESTIGATING.

Day 9-10: Science team reviews remaining dossiers. 3 of 5 rated "worth investigating."

Day 11 — 10:00: First review meeting (45 min, auto-agenda generated).
                   Agenda:
                   1. MTF-202 → NAFLD (score 0.74, 6 domains) — TOP CANDIDATE
                   2. Compound K-44 → Fibrosis (score 0.68, serendipity signal)
                   3. Compound B-12 → Inflammation (controversial — 2 competing mechanisms)
                   4. Compound R-7 → Oncology (score 0.52, sparse evidence warning)

                   Meeting outcome:
                   - MTF-202 → advance to deep dive
                   - K-44 → advance to deep dive
                   - B-12 → more evidence needed, re-run with updated lit search
                   - R-7 → deprioritize

Day 12-14: Deep dive on MTF-202 and K-44.
            Regulatory pathway analysis. Competitive landscape. Portfolio scoring.
            Novel hypothesis emerges: K-44's serendipity signal is stronger than
            initially scored. Re-evaluation: confidence 0.71 (up from 0.68).
```

**Phase 1 duration: 7 days. First dossier: Day 8. First value signal: Day 11.**

---

### PHASE 2: Decision Impact (Days 15-21)

```
Day 15 — 09:00: GO/NO-GO recommendation packages auto-generated.
                   MTF-202 → NAFLD: GO for further investigation. Confidence: 0.74.
                   K-44 → Fibrosis: GO for further investigation. Confidence: 0.71.
                   Compound J-3 → Current indication: RECOMMEND NO-GO.
                   Evidence: competing mechanisms, sparse RWE, regulatory gaps.
                   Estimated cost avoidance: $8M-$15M (Phase II).

         09:30: Synthera Analyst reviews auto-generated reports.
                 Adds Analyst Commentary: market context, competitor intelligence,
                 expert judgment on mechanism plausibility. 1 day total.

Day 16 — 10:00: Decision review meeting (60 min, CSO attends).
                   CSO reviews 3 recommendations. Focuses on NO-GO for J-3:
                   "We were about to commit $12M to Phase II for J-3.
                    The competing mechanism evidence is compelling.
                    I want our internal team to verify Synthera's analysis,
                    but if it holds — we just saved $12M."

Day 17-19: Customer internal review.
            Science team verifies Synthera's J-3 mechanism analysis.
            Finds additional internal data supporting Synthera's conclusion.
            CSO decides: NO-GO on J-3. Reallocate team to MTF-202.

Day 20 — 14:00: ROI report draft.
                   Customer provides cost estimates:
                   J-3 Phase II avoided: $12M.
                   MTF-202 repurposing opportunity value: $25M-$50M pipeline.
                   K-44 novel opportunity value: $15M-$30M.
                   Total pilot value: $52M-$92M.
                   Pilot cost: $50K.
                   ROI: 1,040x-1,840x.

Day 21 — 11:00: Final presentation (60 min, CSO + leadership).
                   Champion presents: "We found 2 novel opportunities and
                    avoided 1 $12M mistake. Synthera paid for itself 1,000x over."
                   CSO: "We're converting. Send the contract."
```

**Phase 2 duration: 7 days. Decision impact: Day 16. ROI: Day 20. Conversion: Day 21.**

---

### PHASE 3: Conversion & Expansion (Days 22-90)

```
Day 22: Professional contract signed. $200K year 1 (pilot conversion discount).
         Pilot fee credited. 50 seats provisioned. Full compound library ingested.

Week 4: Post-conversion onboarding. API access enabled. Custom evidence domain
         for customer's proprietary assay data. CSM assigned.

Month 2: First quarterly business review. 12 pipeline compounds now running.
          3 novel hypotheses generated. 2 decisions supported.
          Customer requests: VPC deployment, additional 25 seats.
          Upsell to Enterprise at $500K/year. Signed.

Month 3: Enterprise deployment complete. VPC provisioned. Dedicated CSM.
          On-site training for expanded science team.
          Customer becomes reference account.

Month 6: Case study published. "How [Biotech] avoided a $12M mistake and
          discovered a $50M repurposing opportunity with Synthera."

Month 12: Renewal. Enterprise at $500K. No discount — value is proven.
           Customer expanding to 3 therapeutic areas. Additional custom domain.
           Annual contract value: $600K.
```

---

## 3. Journey Metrics — Ideal vs. Current

| Metric | Current (Pre-Optimization) | Ideal (Post-Optimization) | Target |
|--------|:--------------------------:|:-------------------------:|:------:|
| First contact → contract | 14-30 days | 5-7 days | ≤ 7 days |
| Contract → first login | 2-5 days | < 1 day | Same day |
| First login → data uploaded | 3-10 days | 1-2 days | ≤ 2 days |
| Data uploaded → first dossier | 3-5 days | 1-2 days | ≤ 2 days |
| Total: first contact → first dossier | 22-50 days | 8-12 days | ≤ 14 days |
| First dossier → first decision | 20-40 days | 7-14 days | ≤ 14 days |
| First decision → conversion | 14-30 days | 1-7 days | ≤ 7 days |
| Total: first contact → conversion | 56-120 days | 16-33 days | ≤ 30 days |

---

## 4. Emotional Journey Map

| Moment | Emotion (Current) | Emotion (Ideal) |
|--------|:-----------------:|:---------------:|
| First contact | Curious | Curious |
| Intake form | "Another sales call..." | "3 minutes and I know if I qualify." |
| Discovery call | "What's the catch?" | "They understand my problem." |
| Contract | "Is $50K worth it?" | "Cheaper than one wrong decision." |
| SSO setup | "Why is this complicated?" | "My IT person did it in 20 minutes." |
| Data upload | "This will take weeks..." | "I uploaded and it worked. 83% → 100% in 5 minutes." |
| First dossier | "Interesting..." | "We hadn't thought of that." |
| First decision | "Let's verify internally." | "Synthera's analysis confirmed what we suspected but couldn't prove." |
| NO-GO recommendation | "We were about to spend $12M on that." | "We just saved $12M." |
| Conversion | "Can we afford this?" | "Can we afford not to?" |
| 90 days in | "We should have done this earlier." | "We're expanding." |

---

## 5. Journey Principles

1. **The first dossier must contain a surprise.** If the customer doesn't say "we hadn't thought of that" within 14 days, the journey has failed regardless of uptime or feature count.

2. **Every handoff is a leak.** Each time the customer moves from one system/person/process to another, we lose time and trust. The ideal journey has 3 handoffs: contact → contract → platform → decision.

3. **The customer should never chase us.** Automated reminders, status dashboards, and SLA tracking mean the customer always knows where things stand. They never email "any updates?"

4. **Value delivery precedes friction discovery.** By the time the customer encounters a platform limitation (can't do X, missing feature Y), they've already received enough value that the limitation is a feature request, not a dealbreaker.

5. **The journey is the product.** How a customer experiences Synthera in the first 30 days is as important as the science it produces. A great platform with a terrible onboarding experience is a terrible platform.

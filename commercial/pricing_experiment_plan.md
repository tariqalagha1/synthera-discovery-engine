# Pricing Experiment Plan — MISSION-0202

**Document ID:** EXPT-0202-001
**Version:** 1.0
**Platform:** Synthera Discovery OS v2

---

## 1. Purpose

Pricing is a hypothesis until it meets a customer who writes a check.

This document defines how we test pricing hypotheses in market, what signals confirm or refute them, and when we adjust.

---

## 2. Pricing Hypotheses Under Test

| ID | Hypothesis | Current Model | Test Method | Success Signal | Failure Signal |
|:--:|------------|:------------:|-------------|:--------------:|:--------------:|
| H1 | Mid-size biotech will pay $500K/year for Enterprise | $500K list | Real deals | ≥ 2/3 first prospects accept price without negotiation | ≥ 2/3 prospects cite price as primary objection |
| H2 | $50K pilot converts at ≥80% | $50K pilot → $200K year 1 | Pilot conversion rate | ≥ 4/5 pilots convert within 30 days of completion | < 3/5 pilots convert |
| H3 | VCs will pay $250K Professional without a pilot | $250K list | Direct sale (no pilot) | ≥ 1/3 VC prospects buy without pilot | All 3 demand pilot before purchase |
| H4 | The success fee option increases close rate | $200K base + success fees | A/B test on Enterprise deals | Success fee deals close at higher rate than flat $500K | No difference in close rate |
| H5 | Academic tier doesn't cannibalize Professional | Academic $150K, Professional $250K | Segment monitoring | Zero for-profit companies attempt Academic purchase | Any for-profit attempts Academic |
| H6 | Price is never the primary objection | Value-first positioning | Deal loss analysis | < 20% of lost deals cite price as #1 reason | > 40% of lost deals cite price as #1 reason |

---

## 3. Experiment Phases

### Phase 1: Validation (First 5 Deals)

**Goal:** Confirm that someone, anyone, will pay the prices we've set.

**Method:** Sell at list price. No discounts. No custom packages. No success fees yet.

**Target:** 3 mid-size biotech pilots ($50K each) + 2 VC conversations.

**What we're testing:**
- Does the price anchor survive first contact?
- Do prospects raise price before value?
- Does the pilot qualification gate (Q1-Q7) filter correctly?

**Success:** 3 pilots sold at $50K within 90 days. At least 1 VC at $250K.
**Partial success:** Pilots sold but with price objections. Adjust positioning, not price.
**Failure:** Cannot sell a single pilot at $50K. Root cause analysis required — is it price, positioning, or product?

**DO NOT discount in Phase 1.** If $50K is too much for a pilot, the problem is either:
- Wrong prospect (qualification failure — they don't have a $2M+ decision to make)
- Wrong positioning (they don't understand what the pilot delivers)
- Wrong product (the pilot value prop doesn't resonate)

None of these are fixed by a lower price.

### Phase 2: Calibration (Deals 6-15)

**Goal:** Tune pricing within validated ranges.

**Method:** Test tier variants, success fee option, and multi-year pricing.

**Experiments:**

| Experiment | What We Change | Control | Metric |
|------------|---------------|---------|--------|
| E1: Success fee vs. flat | Offer success fee option to 50% of Enterprise prospects | Flat $500K to other 50% | Close rate, average contract value |
| E2: Multi-year discount | Offer 15% 2-year, 25% 3-year to 50% | Annual-only to other 50% | Contract length, NPV |
| E3: Enterprise price point | Test $400K, $500K, $600K across prospects (same tier, different quotes) | Randomized assignment | Close rate at each price point |
| E4: Pilot duration | Test 60-day vs. 90-day pilot at same $50K | Randomized | Conversion rate, customer satisfaction |

**Success:** Identified optimal Enterprise price point within $100K. Validated whether success fee increases close rate.
**Go/No-Go on success fee:** If it increases close rate by ≥15%, make it a standard offering. If no difference, keep as optional.

### Phase 3: Scaling (Deals 16+)

**Goal:** Standardize pricing. No more experiments. Playbook is set.

**Method:** Fixed pricing with standard discount policy. Annual price increases per policy.

**What changes:** No more A/B testing on price. Pricing is now a known quantity. Experiments shift to packaging (what's in each tier) and expansion (how to grow accounts).

---

## 4. Pricing Signals Dashboard

Tracked per deal, reviewed monthly:

| Signal | Expected | Concerning | Critical |
|--------|:--------:|:----------:|:--------:|
| Time from first meeting to contract | < 60 days | 60-90 days | > 90 days |
| Number of pricing conversations before close | 1-2 | 3-4 | 5+ |
| Price mentioned as objection? | No or secondary | Mentioned alongside other objections | Primary objection |
| Discount requested? | No, or pilot conversion only | Asked about "flexibility" | Demanded before discussing value |
| Competitor price comparison raised? | No | Mentioned in passing | Detailed competitor price analysis presented |
| Procurement involvement timeline | After verbal yes | During evaluation | Before first meeting |

### Dashboard Interpretation

**Green Zone** — Continue. Pricing is working.
- Most deals: < 60 days to close, 1-2 pricing conversations, price is secondary or not mentioned.

**Yellow Zone** — Adjust positioning, not pricing.
- Some deals: 60-90 days, price mentioned alongside other concerns. The problem is likely value communication, not the number.

**Red Zone** — Pricing problem. Investigate.
- Multiple deals: > 90 days, price is primary objection, discounts demanded early. Either the price is wrong or the customer segment is wrong.

---

## 5. Pricing Pivot Triggers

A "pivot" means changing list prices, not discounting individual deals.

| Trigger | Action | Who Decides |
|---------|--------|:-----------:|
| 0 pilots sold in first 120 days | Reduce pilot to $35K and re-test. If still 0, root cause is product or positioning — not price. | CEO |
| < 50% pilot conversion rate after 10 pilots | Reduce Professional year 1 to $180K (from $200K pilot conversion). Investigate conversion playbook before changing price. | CEO |
| > 60% of lost deals cite price as #1 reason (after 15 deals) | Reduce Enterprise by $100K. Re-test for 5 deals. If price still #1, reduce another $100K. Below $300K, product-market fit problem — not pricing. | CEO |
| Academic tier purchased by 3+ for-profit companies | Raise Academic price to $200K or add industry-exclusion clause. | CEO + Board |
| Success fee deals close at < 50% rate of flat deals | Retire success fee option. | CEO |
| 0 VC deals closed in 180 days | Investigate segment fit. VCs may need a different product (Synthera DD) rather than different pricing. | CEO |

---

## 6. Price Increase Experiment (Year 2+)

Once base pricing is validated, test annual increases.

**Experiment:** Notify 50% of year 1 customers of 7% increase. Notify other 50% of CPI+3% (likely 5-6%).

**Metric:** Churn rate at each increase level.

**Hypothesis:** Churn will be 0% at both levels — $17.5K-$35K increase on a $250K-$500K subscription that delivers $5M-$50M in value is noise.

**Go/No-Go:** If churn > 5% at any increase level, cap increases at 3% and investigate value delivery.

---

## 7. What We Never Experiment On

These are constitutional, not commercial:

- **Never reduce price below cost.** Gross margin floor: 75%. Below this, the business model is broken.
- **Never offer free pilots.** Free attracts people who don't have real problems. $50K filters for real problems.
- **Never price-match competitors.** Synthera has no direct competitors. If a customer compares us to a single-domain tool, they don't understand what we do. Educate, don't discount.
- **Never discount because of budget cycle timing.** Structure the contract to align with their cycle. Don't reduce the price.
- **Never let discounting exceed 20% without CEO approval.** This is the "we're desperate for this deal" signal. If we're doing that, something is wrong at the pipeline level, not the deal level.

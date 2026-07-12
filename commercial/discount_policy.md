# Discount Policy — MISSION-0202

**Document ID:** DISC-0202-001
**Version:** 1.0
**Platform:** Synthera Discovery OS v2

---

## 1. Discount Philosophy

Discounts are a tax on pricing discipline.

Every dollar discounted is a dollar of margin that could have funded engineering, support, or growth. Worse, it signals that the list price was never real.

Our default position is: **no discounts.**

Discounts exist for exactly three reasons:
1. **Time commitment** — customer commits to multiple years, reducing our renewal cost and revenue risk
2. **Volume commitment** — customer buys at scale, reducing our per-seat support cost
3. **Pilot conversion** — customer already paid $50K and demonstrated engagement; conversion discount rewards commitment

Discounts never exist for:
- End-of-quarter pressure
- Competitive threats
- "They asked nicely"
- "It's a big name that will attract others" (if it doesn't pay, it's not a customer — it's a cost center)
- "We really need this deal" (pipeline problem, not pricing problem)

---

## 2. Authorized Discounts

### Pilot Conversion Discount

| Discount | Eligibility | Duration |
|:--------:|-------------|:--------:|
| 20% off year 1 Professional | Converting from completed pilot within 30 days | Year 1 only |
| 25% off year 1 Enterprise | Converting from completed Enterprise pilot within 30 days | Year 1 only |
| Pilot fee credited toward year 1 | All converting pilots | Applied at conversion |

**Rationale:** Customer has already paid $50K and proven engagement. The discount acknowledges their commitment and accelerates the conversion decision. Year 2 returns to list price — the discount is a bridge, not a permanent reduction.

**Rules:**
- Only available at conversion. Cannot be applied to a new customer who "heard about the pilot discount."
- Cannot be combined with any other discount.
- Customer must have completed full 90-day pilot with all deliverables.
- Customer must have met pilot PASS criteria (M001-M005).

### Multi-Year Commitment Discount

| Commitment | Discount | Applies To |
|:----------:|:--------:|------------|
| 2-year | 15% | All tiers |
| 3-year | 25% | All tiers |

**Rationale:** Multi-year commitments reduce renewal cost to near-zero, eliminate churn risk, and provide revenue predictability. The discount is justified by the cost of sale avoided in years 2 and 3.

**Rules:**
- Paid annually. Not all upfront (cash flow friendly for customer).
- Discount applies to each year's invoice.
- Early termination: customer pays 50% of remaining contract value. No refunds on years already delivered.
- Cannot be combined with pilot conversion discount. Customer chooses one.
- Available to new customers and renewals.

### Volume Seat Discount

| Seats | Discount | Applies To |
|:-----:|:--------:|------------|
| 50-99 | 10% | Per-seat price on seats above tier allocation |
| 100-199 | 20% | Per-seat price on seats above tier allocation |
| 200+ | Custom | Per-seat price on seats above tier allocation |

**Rationale:** Per-seat support cost decreases with scale. Volume discounts pass cost savings to customer.

**Rules:**
- Discount applies only to additional seats, not to the base tier price.
- Example: Enterprise at $500K (50 seats) + 50 additional seats. Additional seats at $4,000/seat = $200K. 10% discount = $180K. Total: $680K. Discount is $20K (2.9% of total).
- Customer must be on appropriate tier for their seat count (Professional max 50, Enterprise 50+).
- Cannot be combined with multi-year discount. Customer chooses one.

### Founding Customer Discount

| Discount | Eligibility | Duration |
|:--------:|-------------|:--------:|
| 30% off year 1, 15% off year 2 | First 3 Enterprise customers only | First 2 years |

**Rationale:** First customers take a risk on an unproven platform. They provide feedback, references, and case studies. The discount acknowledges this. It also accelerates the deal when we most need revenue proof points.

**Rules:**
- Limited to first 3 Enterprise customers (not Professional, not Academic).
- Customer must agree to: be a reference within 6 months, participate in 1 case study, provide quarterly product feedback.
- Year 3: full list price. No grandfathering.
- CEO approval required.
- Expires after 3 customers. Never extended. "Sorry, we've already allocated our founding customer slots."

---

## 3. Unauthorized Discounts (Never)

| Request | Response |
|---------|----------|
| "Can you match competitor X's price?" | "Competitor X does one domain. We do seven, with governance, provenance, and blind validation at ρ=0.914. If you only need one domain, X might be right for you. If you need a discovery OS, we're the only option. The price reflects the value difference." |
| "We're a non-profit / academic / public interest" | "We offer Academic tier at $150K, which is already discounted 40% from Professional. If that doesn't fit, we're not the right platform for your budget today." |
| "It's end of quarter — can you help us out?" | "Our pricing is based on the value we deliver, not the calendar. If we discount for you now, it means the list price isn't real. We won't do that to you or to our other customers." |
| "We'll be a great reference / logo" | "We'd love you to be a reference. That happens after you experience the value. Let's get you on the platform first. If the value is there, you'll want to talk about us. If it's not, we shouldn't be doing this deal at any price." |
| "Can we pay less for fewer features?" | "The science is universal. All evidence domains, all governance, all confidence scoring at every tier. What varies is the operating model: deployment, support, integration. If you need fewer capabilities, our Academic tier might fit." |
| "Startup discount?" | "Our Professional tier at $250K is priced for companies like yours. A pilot at $50K lets you validate the value before committing." |
| "Bundled with other tools?" | "Synthera is a platform, not a point tool. We don't bundle because we're not one component in a suite — we're the discovery OS that integrates everything else." |

---

## 4. Discount Approval Matrix

| Discount Type | Maximum | Approval Required |
|---------------|:-------:|:-----------------:|
| Pilot conversion | 20-25% (fixed) | CEO (policy-level; deal-level is automatic) |
| Multi-year | 15-25% (fixed) | CEO (policy-level; deal-level is automatic) |
| Volume seats | 10-20% (fixed) | CEO (policy-level; deal-level is automatic) |
| Founding customer | 30% year 1, 15% year 2 | CEO (per deal) |
| Any discount outside policy | Any | CEO (per deal) |
| Total cumulative discount | 35% cap | Any deal exceeding 35% total discount requires Board approval |

---

## 5. Discount Tracking

Every discount is logged:

```json
{
  "deal_id": "DEAL-XXXX",
  "customer": "Customer Name",
  "tier": "Enterprise",
  "list_price": 500000,
  "discounts": [
    {"type": "founding_customer", "amount": 150000, "authorized_by": "CEO"}
  ],
  "final_price": 350000,
  "total_discount_pct": 30.0,
  "date": "2026-XX-XX"
}
```

**Monthly review:**
- Total discount as % of ARR (target: < 10%)
- Average discount per deal (target: < 15%)
- Deals with discount vs. deals at list (target: < 40% of deals use any discount)
- Discounts outside policy (target: 0)

**Escalation triggers:**
- Any deal with > 35% total discount → Board notification
- Average discount > 20% for a quarter → CEO reviews pricing model
- > 50% of deals requiring discounts → list prices may be too high
- Any unauthorized discount granted → process violation, not pricing problem

---

## 6. The Discount Conversation Script

When a customer asks for a discount:

**Step 1: Pause.** Do not react. Do not say "let me see what I can do." The silence is uncomfortable — let it be.

**Step 2: Diagnose.** *"Help me understand — is the price the issue, or is the value not clear yet?"*

This separates two very different problems:
- Price issue: "We see the value but $500K is more than we budgeted." → Explore multi-year, payment timing, success fee option.
- Value issue: "We're not sure it's worth $500K." → **Discount won't fix this.** If they don't see $500K of value, they won't see $400K of value either. Go back to value discovery.

**Step 3: If price issue, don't discount — restructure.**
- "Would a 2-year commitment at 15% off work with your budget cycle?"
- "Would the success fee model ($200K base) give you more confidence?"
- "If timing is the issue, we can align billing with your fiscal year."

**Step 4: If they insist on a discount outside policy:**
- "Our pricing is based on the value we deliver, not our willingness to negotiate. Every customer at your tier pays the same price. I wouldn't be able to look them in the eye if I gave you a better deal. Let's find a structure that works instead."

**Step 5: If they walk over price:**
- "I understand. Our pricing reflects that Synthera is an enterprise discovery operating system, not a point tool. If your needs grow or your budget changes, we'd love to talk again. In the meantime, I hope you find what you're looking for."

**Never:** counter-offer with a lower price. If they walk, let them walk. A customer who walks over price was never going to be a good customer — they'd churn at the first renewal, demand perpetual discounts, and generate negative references ("we got it for less, why didn't you?").

---

## 7. Discount Policy Exceptions

Exceptions exist only for existential opportunities:

| Scenario | Process |
|----------|---------|
| Strategic partner (distribution, co-development, major pharma JV) | CEO designs custom commercial terms. Not a "discount" — a different business model. |
| National health system / government procurement | Fixed pricing by regulation. May require custom tier with different economics. CEO approval. |
| Academic consortium (10+ institutions) | Volume aggregation. Each institution pays Academic tier with 10% consortium discount. CEO approval for consortium structure. |

---

## 8. Policy Review

This policy is reviewed quarterly alongside deal metrics. Adjustments require CEO approval and are communicated to the entire commercial team within 48 hours.

**No one may verbally offer a discount not authorized in this policy.** If a customer extracts a verbal discount, the deal goes on hold until the discount is either (a) retroactively approved by CEO, or (b) walked back with the customer.

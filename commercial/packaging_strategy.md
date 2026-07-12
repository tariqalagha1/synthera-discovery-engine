# Packaging Strategy — MISSION-0202

**Document ID:** PACK-0202-001
**Version:** 1.0
**Platform:** Synthera Discovery OS v2

---

## 1. Packaging Philosophy

Synthera is not a feature list sold by SKU.

Synthera is a governed discovery operating system.

The packaging strategy must reflect this: every tier unlocks a qualitatively different *operating model*, not just more features. A customer who buys Academic is running a different scientific operation than a customer who buys Enterprise.

**Rule:** If you can describe the difference between two tiers as "X has more Y," the packaging is wrong. The difference should be "X operates in mode A. Y operates in mode B."

---

## 2. Tier Architecture

### Operating Model Differences

| Dimension | Academic | Professional | Enterprise | Strategic |
|-----------|:--------:|:------------:|:----------:|:---------:|
| **Who operates it** | Individual PI or lab | Department head / small company CSO | VP R&D / CSO with IT team | Enterprise R&D organization |
| **How decisions are made** | PI reviews evidence, decides | Science team reviews, CSO decides | Governance committee with platform-augmented workflow | Institutionalized discovery process |
| **Deployment model** | Shared cloud, multi-tenant | Shared cloud, multi-tenant | Dedicated VPC, single-tenant | Isolated infrastructure |
| **Integration depth** | Standalone platform | API access for internal tools | Custom domains, custom RBAC | Custom nodes, internal system integration |
| **Support model** | Self-service + email | Onboarding + priority support | Dedicated CSM + on-site | Executive relationship |
| **Risk profile** | Best-effort SLA | 99.5% implied | 99.9% contractual | 99.99% contractual |

### Why Not a Single Tier?

**Academic:** Price-sensitive, grant-funded. Need the science but can't pay enterprise prices. Important for: ecosystem, publications, reference generation, talent pipeline. Price: $150K. Not profitable enough to justify dedicated support — self-service model.

**Professional:** The volume tier. Small biotech and VC firms who need the platform but don't need VPC or dedicated CSM. Price: $250K. Highest gross margin tier (87%). Target: 50% of customer count, 30% of revenue.

**Enterprise:** The value tier. Mid-size biotech and pharma innovation groups. They pay for: VPC deployment (security requirement), dedicated CSM (they need help), on-site onboarding (they have complex data), SLAs (their decisions depend on it). Price: $500K+. Target: 30% of customer count, 50% of revenue.

**Strategic:** Large pharma, year 3+. Revenue anchor. Price: $1M-$3M. Target: 10% of customer count, 20% of revenue.

---

## 3. Feature Packaging Rules

### Rule 1: Security is not a feature — it's a deployment model

SSO, VPC, audit export, custom RBAC are not "premium features." They are *how the platform is deployed*. A 500-person biotech with an IT security team cannot operate on shared cloud with email support. That's not a pricing decision — it's a qualification decision.

**Enforcement:** Enterprise tier is required for VPC deployment. No exceptions. If a customer says "we need VPC but can only pay Professional," the answer is "we can't serve you yet" — not "here's a discount."

### Rule 2: Science is universal

All evidence domains, all governance, all confidence scoring, all audit trails are available at every tier. Synthera does not cripple the science to create pricing tiers.

**What's the same at every tier:**
- All 7 evidence domains (Literature, RWE, Mechanism, Serendipity, Ethnomedicine, Omics, Portfolio)
- Governed pipeline (INTAKE → RANKING → HUMAN REVIEW)
- Confidence scoring with full component traceability
- Append-only SHA-256 audit trail
- External source integration (18 sources)
- Evidence provenance and immutability

**What varies by tier:**
- Deployment model (shared cloud vs. VPC vs. isolated)
- Support model (self-service vs. dedicated CSM)
- Integration depth (API only vs. custom domains vs. custom nodes)
- Compliance (standard vs. advanced RBAC vs. custom RBAC)
- SLAs (best-effort vs. 99.9% vs. 99.99%)
- Onboarding (self-service vs. remote vs. on-site)

### Rule 3: Tiers are walls, not ladders

A customer should not "grow into" the next tier by buying add-ons. If they need VPC, they buy Enterprise. If they need 100 seats, they buy Enterprise (Professional max is 50). The tiers are deliberately gapped so that the decision is structural, not incremental.

**Gap enforcement:**
- Professional → Enterprise: VPC, dedicated CSM, on-site onboarding, 99.9% SLA. No add-on bridges available.
- Enterprise → Strategic: Unlimited seats, custom nodes, dedicated infrastructure. No add-on bridges available.
- Academic → Professional: SSO included, audit export API, priority support. Add-ons available but seat cap enforced (Academic max 25, Professional min for 30+ seats).

---

## 4. The Success Fee Option

### When to Offer It

Success fees are available ONLY at Enterprise tier and above. Rationale: success fees require a customer with active pipeline decisions, a CSO willing to attest to value, and sufficient trust for outcome-based alignment.

### When NOT to Offer It

- Academic tier: grant-funded institutions can't commit to revenue-sharing
- Professional tier: small biotech revenue events are too infrequent and lumpy for reliable fee collection
- Any customer using Synthera purely for exploration / landscape analysis (no active pipeline)

### The Pitch

> "The subscription is $500K/year. You believe the value is $5M-$50M/year. We believe it too. If you'd prefer, pay $200K base and we'll share in the upside. If Synthera doesn't deliver value, your cost is $200K. If it delivers what we both expect, we earn up to $950K total — aligned with your success."

### Why This Works

1. **Reduces purchase risk.** Customer pays $200K to start instead of $500K. If the platform doesn't deliver, they're not overexposed.
2. **Aligns incentives.** Synthera is paid more when the customer succeeds. CSM prioritization follows revenue impact.
3. **Creates expansion pressure.** Customer wants to apply Synthera to more pipeline programs to justify the success fee structure.
4. **Defensible margins.** Base fee covers infrastructure + support. Success fees are pure margin on outcomes Synthera would have delivered anyway.

### Why This Is Dangerous (and How We Mitigate)

| Risk | Mitigation |
|------|------------|
| Customer under-reports value | Annual audit right. CSO attestation per trigger. Contractual clawback for material misrepresentation. |
| Success fee becomes the norm, margins compress | Capped at 25% of Enterprise customers. Enterprise flat subscription remains the default. |
| Customer argues "you didn't cause this, we would have found it" | Triggers are narrow: only repurposing opportunities Synthera identified first, only decisions where Synthera's analysis was the deciding factor. Customer must attest. |
| Complex accounting, slow collections | Success fees billed annually, not per-event. Annual reconciliation. No quarterly true-up — keeps it simple. |

---

## 5. The Pilot-to-Subscription Bridge

The pilot is not a separate product tier. The pilot is Professional-tier features at a time-bound, discounted price ($50K for 90 days) with the explicit understanding that it converts to annual.

### Pilot Packaging

| Element | Value |
|---------|-------|
| Tier equivalent | Professional (all features) |
| Duration | 90 days |
| Price | $50,000 |
| Seats | 15 |
| Applied to annual | $50K credited toward first year if converted within 30 days |
| Conversion discount | 20% off year 1 ($250K → $200K) |
| Net year 1 cost | $200K (after credit) |
| What happens at day 91 | Platform access stops unless converted |

### Why the Pilot Is Expensive Enough

$50K is not cheap. It's 20% of the annual Professional price for 25% of the year. This is deliberate:

- **Filters tire-kickers.** Free pilots attract curiosity-seekers. $50K pilots attract people with real problems.
- **Creates conversion pressure.** The customer has $50K of sunk cost. They want to convert to avoid losing access.
- **Covers costs.** Pilot delivery costs Synthera ~$120K in staff time + infrastructure. The $50K isn't profit — it's skin in the game.

### The One Pilot Anti-Pattern

Never offer a second pilot to the same customer. If they didn't convert after 90 days with real data and real decisions, the problem is not "we need more time." The problem is one of:
- Qualification failure (wrong customer)
- Execution failure (wrong scope)
- Value delivery failure (platform didn't deliver)

A second pilot doesn't fix any of these. It just delays the inevitable.

---

## 6. Competitive Positioning in Pricing Conversations

### The Anchor

Every pricing conversation starts with: *"The cost of one missed repurposing opportunity is $5M-$10M. The cost of one wrong GO/NO-GO decision is $3M-$15M. Synthera costs $250K-$500K/year. The question isn't whether you can afford Synthera. The question is whether you can afford to operate without it."*

### Competitor Price Anchoring

| Competitor | Price | Synthera Response |
|------------|-------|-------------------|
| Clarivate Cortellis | $50K-$200K | "Cortellis tells you what exists. Synthera tells you what it means. One is a database. One is a discovery OS." |
| Hiring 2 data scientists | $300K-$400K | "Two data scientists can review 2-3 compounds per quarter in one domain. Synthera reviews your entire pipeline across 7 domains simultaneously." |
| Consultant engagement | $200K-$400K | "A consultant gives you a report. Synthera gives you a platform that gets smarter with every compound you run through it." |
| Building in-house | $500K-$1M+ (year 1) | "You'd spend 18 months building a single-domain system with no governance, no validation, no blind external benchmark. Synthera is operating today at ρ=0.914." |

### What Never to Say

- "We're cheaper than X" — Synthera is not competing on price
- "We can do a discount if..." — before the customer has articulated value
- "Our burn rate is..." — irrelevant to customer. They pay for value, not our costs.
- "We're raising a round so we need revenue..." — signals desperation, destroys pricing power

---

## 7. Expansion Path

### Per-Customer Revenue Growth

```
Year 1: $200K-$250K (Professional, pilot conversion)
Year 2: $250K-$500K (Full Professional or Enterprise upgrade)
Year 3: $500K-$750K (Enterprise with expanded seats, custom domains)
Year 4+: $750K-$1M+ (Enterprise entrenched, Strategic possible)
```

### Expansion Triggers

| Trigger | Action | Revenue Impact |
|---------|--------|:--------------:|
| Customer hits 80% of seat cap | Proactive expansion conversation. "You're at 40/50 seats. Let's talk about what 100 seats looks like." | $80K-$100K |
| Customer requests VPC deployment | Enterprise upgrade mandatory. "VPC is an Enterprise feature. Here's what else you get..." | $250K+ incremental |
| Customer starts 2+ new programs | Custom domain conversation. "Your new immunology program needs different evidence sources. Let's build that." | $25K per domain |
| Customer asks about API for internal tools | Already included in Professional+. If on Academic, Professional upgrade. | $100K+ incremental |
| Customer mentions "our investors want to see..." | Portfolio intelligence + audit export. Enterprise upsell if on Professional. | $250K+ incremental |

### The Enterprise Expansion Moment

The moment to sell Enterprise is when the customer says:

> "Our IT security team needs to review..."

This means they're treating Synthera as enterprise infrastructure, not a point tool. The conversation shifts from "do you need more features?" to "how does your organization need to operate?"

**Script:** 
> "Your IT team's involvement means Synthera is becoming part of your infrastructure. That's great — it means we're delivering real value. Enterprise tier gives you VPC deployment, dedicated support, and the SLAs your IT team needs. Let me walk you through the operating model difference."

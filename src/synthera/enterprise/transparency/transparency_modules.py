"""Decision Transparency Layer Modules — five analysis engines.

Each module produces one of the five mandatory DTL outputs:
1. ProvenanceBuilder — provenance chain from evidence to conclusion
2. CounterfactualEngine — what would reverse/strengthen the decision
3. AblationEngine — remove each domain, measure impact
4. ContributionEngine — quantify domain contributions
5. SynthesisEngine — distinguish evidence reuse from novel reasoning

All modules are pluggable, independently testable, additive-only.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .transparency_types import (
    EvidenceLink, ProvenanceChain,
    Counterfactual, CounterfactualAnalysis,
    AblationResult, AblationAnalysis,
    DomainContribution, ContributionAccounting,
    SynthesisAnalysis,
)


# ══════════════════════════════════════════════════════════════════════
# 1. PROVENANCE BUILDER
# ══════════════════════════════════════════════════════════════════════

class ProvenanceBuilder:
    """Builds complete provenance chains from evidence to conclusions.

    Maps every major conclusion back to its source evidence,
    contributing domains, supporting artifacts, committee inputs,
    and governance checks.
    """

    def build_chain(
        self,
        conclusion: str,
        evidence_by_domain: dict[str, list[dict[str, Any]]],
        artifacts: list[str] | None = None,
        committee_inputs: list[str] | None = None,
        governance_checks: list[str] | None = None,
    ) -> ProvenanceChain:
        """Build a provenance chain for a conclusion.

        Args:
            conclusion: The conclusion being traced
            evidence_by_domain: Dict of domain → list of evidence items
            artifacts: Supporting artifact names
            committee_inputs: Committee decisions used
            governance_checks: Governance validations applied
        """
        chain = ProvenanceChain(conclusion=conclusion)
        chain.contributing_domains = list(evidence_by_domain.keys())
        chain.supporting_artifacts = artifacts or []
        chain.committee_inputs = committee_inputs or []
        chain.governance_checks = governance_checks or []

        for domain, items in evidence_by_domain.items():
            for item in items:
                chain.derived_from.append(EvidenceLink(
                    source=item.get("source", domain),
                    domain=domain,
                    artifact_name=item.get("artifact_name", ""),
                    description=item.get("description", ""),
                    sha256_hash=item.get("sha256_hash", ""),
                    weight=item.get("weight", 1.0 / max(len(items), 1)),
                ))

        chain.compute_hash()
        return chain


# ══════════════════════════════════════════════════════════════════════
# 2. COUNTERFACTUAL ENGINE
# ══════════════════════════════════════════════════════════════════════

class CounterfactualEngine:
    """Determines what evidence would reverse or strengthen a decision.

    Answers:
    - What evidence would reverse this decision?
    - What evidence would strengthen this decision?
    - What evidence is currently missing?
    """

    def analyze(
        self,
        current_decision: str,
        confidence: float,
        mechanisms: list[dict[str, Any]] | None = None,
        contradictions: list[str] | None = None,
        missing_domains: list[str] | None = None,
    ) -> CounterfactualAnalysis:
        """Generate counterfactual analysis for a decision.

        Args:
            current_decision: The current recommendation
            confidence: Current confidence level (0-1)
            mechanisms: List of mechanism dicts with name + confidence
            contradictions: Known contradictions
            missing_domains: Domains with insufficient data
        """
        analysis = CounterfactualAnalysis(current_decision=current_decision)

        # What would reverse?
        if contradictions:
            for c in contradictions[:3]:
                analysis.would_reverse.append(Counterfactual(
                    scenario=f"Contradiction confirmed: {c[:80]}",
                    new_decision="REJECT" if "CONTRADICT" in c.upper() else "DEFER",
                    description=f"If this contradiction strengthens to dominate, the decision reverses.",
                ))

        # What would strengthen?
        if mechanisms:
            weak_mechs = [m for m in mechanisms if m.get("confidence", 0) < 0.50]
            for m in weak_mechs[:2]:
                analysis.would_strengthen.append(Counterfactual(
                    scenario=f"{m.get('mechanism', 'Unknown')}: confidence improves from {m.get('confidence', 0)} to >0.70",
                    new_decision="APPROVE",
                    description="If currently weak mechanisms become well-supported, confidence increases and decision strengthens.",
                ))

        # What's missing?
        analysis.missing_evidence = missing_domains or []
        if confidence < 0.60:
            analysis.missing_evidence.append("Confirmatory independent dataset")
        if confidence < 0.70:
            analysis.missing_evidence.append("Prospective validation study")

        return analysis


# ══════════════════════════════════════════════════════════════════════
# 3. ABLATION ENGINE
# ══════════════════════════════════════════════════════════════════════

class AblationEngine:
    """Removes each evidence source independently and measures decision change.

    Determines which domains actually influenced the decision by
    simulating removal of each domain's evidence.
    """

    def ablate(
        self,
        base_decision: str,
        base_confidence: float,
        domain_contributions: dict[str, float],
        domain_confidence: dict[str, float],
    ) -> AblationAnalysis:
        """Ablate each domain and measure impact.

        Args:
            base_decision: The recommendation with all evidence
            base_confidence: Overall confidence
            domain_contributions: Domain → contribution weight (0-1)
            domain_confidence: Domain → individual confidence
        """
        analysis = AblationAnalysis(
            base_decision=base_decision,
            base_confidence=base_confidence,
        )

        for domain, contrib in domain_contributions.items():
            # Simulate removing this domain
            remaining_contrib = sum(
                v for d, v in domain_contributions.items()
                if d != domain
            ) or 0.01

            new_confidence = base_confidence * (1.0 - contrib)
            new_confidence = max(new_confidence, 0.05)  # Floor

            delta = base_confidence - new_confidence

            # Determine impact
            if delta > 0.20:
                impact = "CRITICAL"
                new_decision = "REQUIRE_MORE_EVIDENCE"
            elif delta > 0.10:
                impact = "SIGNIFICANT"
                new_decision = "APPROVE_WITH_RESERVATIONS"
            elif delta > 0.03:
                impact = "MINOR"
                new_decision = base_decision
            else:
                impact = "NONE"
                new_decision = base_decision

            analysis.ablations.append(AblationResult(
                removed_domain=domain,
                original_confidence=round(base_confidence, 3),
                new_confidence=round(new_confidence, 3),
                confidence_delta=round(delta, 3),
                original_decision=base_decision,
                new_decision=new_decision,
                decision_changed=(new_decision != base_decision),
                impact=impact,
            ))

        analysis.compute_critical()
        return analysis


# ══════════════════════════════════════════════════════════════════════
# 4. CONTRIBUTION ENGINE
# ══════════════════════════════════════════════════════════════════════

class ContributionEngine:
    """Quantifies domain contributions to prevent invisible dominance.

    Each domain's contribution is independently estimated based on
    evidence weight, confidence, and uniqueness of findings.
    """

    def quantify(
        self,
        domain_weights: dict[str, float],
        domain_key_findings: dict[str, str],
        domain_evidence_counts: dict[str, int],
    ) -> ContributionAccounting:
        """Quantify contribution of each domain.

        Args:
            domain_weights: Domain → relative weight (will be normalized)
            domain_key_findings: Domain → key finding summary
            domain_evidence_counts: Domain → number of evidence items
        """
        accounting = ContributionAccounting()

        total = sum(domain_weights.values()) or 1.0

        for domain, weight in domain_weights.items():
            pct = (weight / total) * 100
            accounting.contributions.append(DomainContribution(
                domain=domain,
                contribution_pct=pct,
                key_finding=domain_key_findings.get(domain, ""),
                evidence_items=domain_evidence_counts.get(domain, 0),
            ))

        accounting.compute_balance()
        return accounting


# ══════════════════════════════════════════════════════════════════════
# 5. SYNTHESIS ENGINE
# ══════════════════════════════════════════════════════════════════════

class SynthesisEngine:
    """Distinguishes direct evidence reuse from organizational synthesis
    from novel inference generation.

    Estimates how much of the recommendation is:
    - Direct evidence reuse (summarization)
    - Cross-domain synthesis (connecting across domains)
    - Novel organizational reasoning (new inference)
    """

    def analyze(
        self,
        num_domains: int,
        cross_domain_connections: int,
        novel_insights: list[str],
        total_findings: int,
    ) -> SynthesisAnalysis:
        """Analyze synthesis depth of a recommendation.

        Args:
            num_domains: Number of contributing domains
            cross_domain_connections: Number of cross-domain links drawn
            novel_insights: Novel insights not present in any single domain
            total_findings: Total number of findings across all domains
        """
        analysis = SynthesisAnalysis()

        if total_findings == 0:
            return analysis

        # Direct reuse: each domain's evidence used as-is
        direct_pct = max(20.0, 60.0 - (num_domains * 5.0) - (cross_domain_connections * 3.0))

        # Cross-domain synthesis: connections between domains
        synth_pct = min(50.0, 10.0 + (cross_domain_connections * 8.0) + (num_domains * 3.0))

        # Novel reasoning: insights that don't exist in any single domain
        novel_pct = min(30.0, len(novel_insights) * 6.0 + 5.0)

        # Normalize to 100%
        total = direct_pct + synth_pct + novel_pct
        analysis.direct_evidence_reuse_pct = (direct_pct / total) * 100
        analysis.cross_domain_synthesis_pct = (synth_pct / total) * 100
        analysis.novel_organizational_reasoning_pct = (novel_pct / total) * 100

        analysis.compute_depth()
        return analysis

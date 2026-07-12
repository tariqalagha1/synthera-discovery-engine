"""Decision Transparency Layer Types — DTL provenance and analysis structures.

Every Synthera recommendation must pass through the DTL and receive
a complete transparency package before emission.

Five mandatory outputs:
1. Provenance Chain
2. Counterfactual Analysis
3. Ablation Analysis
4. Contribution Accounting
5. Synthesis Analysis

Quality Gate QG-DTL-01: all five must be present or recommendation is HELD.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


# ── Evidence Reference ──

@dataclass
class EvidenceLink:
    """A single evidence item linked to a conclusion."""
    evidence_id: str = field(default_factory=lambda: str(uuid4()))
    source: str = ""
    domain: str = ""
    artifact_name: str = ""
    description: str = ""
    sha256_hash: str = ""
    weight: float = 0.0  # Relative contribution weight

    def to_dict(self) -> dict:
        return {
            "evidence_id": self.evidence_id,
            "source": self.source,
            "domain": self.domain,
            "artifact_name": self.artifact_name,
            "description": self.description,
            "sha256_hash": self.sha256_hash,
            "weight": self.weight,
        }


# ── 1. PROVENANCE CHAIN ──

@dataclass
class ProvenanceChain:
    """Complete provenance for a conclusion: all evidence, domains, artifacts, inputs.

    Maps every major conclusion back to its source evidence,
    contributing domains, supporting artifacts, committee inputs,
    and governance checks.
    """
    chain_id: str = field(default_factory=lambda: str(uuid4()))
    conclusion: str = ""
    derived_from: list[EvidenceLink] = field(default_factory=list)
    contributing_domains: list[str] = field(default_factory=list)
    supporting_artifacts: list[str] = field(default_factory=list)
    committee_inputs: list[str] = field(default_factory=list)
    governance_checks: list[str] = field(default_factory=list)
    provenance_hash: str = ""
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute_hash(self) -> str:
        content = f"{self.chain_id}{self.conclusion}{len(self.derived_from)}{self.generated_at}"
        self.provenance_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.provenance_hash

    def is_complete(self) -> bool:
        return bool(self.conclusion and self.derived_from)

    def to_dict(self) -> dict:
        return {
            "chain_id": self.chain_id,
            "conclusion": self.conclusion,
            "derived_from": [e.to_dict() for e in self.derived_from],
            "contributing_domains": self.contributing_domains,
            "supporting_artifacts": self.supporting_artifacts,
            "committee_inputs": self.committee_inputs,
            "governance_checks": self.governance_checks,
            "provenance_hash": self.provenance_hash,
            "generated_at": self.generated_at,
        }


# ── 2. COUNTERFACTUAL ANALYSIS ──

@dataclass
class Counterfactual:
    """A counterfactual scenario: what would change the decision."""
    scenario: str = ""
    new_decision: str = ""
    description: str = ""


@dataclass
class CounterfactualAnalysis:
    """What evidence would reverse, strengthen, or what is currently missing.

    Answers:
    - What evidence would reverse this decision?
    - What evidence would strengthen this decision?
    - What evidence is currently missing?
    """
    analysis_id: str = field(default_factory=lambda: str(uuid4()))
    current_decision: str = ""
    would_reverse: list[Counterfactual] = field(default_factory=list)
    would_strengthen: list[Counterfactual] = field(default_factory=list)
    missing_evidence: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def is_complete(self) -> bool:
        return bool(self.current_decision)

    def to_dict(self) -> dict:
        return {
            "analysis_id": self.analysis_id,
            "current_decision": self.current_decision,
            "would_reverse": [{"scenario": c.scenario, "new_decision": c.new_decision, "description": c.description} for c in self.would_reverse],
            "would_strengthen": [{"scenario": c.scenario, "new_decision": c.new_decision, "description": c.description} for c in self.would_strengthen],
            "missing_evidence": self.missing_evidence,
            "generated_at": self.generated_at,
        }


# ── 3. ABLATION ANALYSIS ──

@dataclass
class AblationResult:
    """Result of removing one evidence source."""
    removed_domain: str = ""
    original_confidence: float = 0.0
    new_confidence: float = 0.0
    confidence_delta: float = 0.0
    original_decision: str = ""
    new_decision: str = ""
    decision_changed: bool = False
    impact: str = ""  # "CRITICAL", "SIGNIFICANT", "MINOR", "NONE"

    def to_dict(self) -> dict:
        return {
            "removed_domain": self.removed_domain,
            "original_confidence": self.original_confidence,
            "new_confidence": self.new_confidence,
            "confidence_delta": round(self.confidence_delta, 3),
            "original_decision": self.original_decision,
            "new_decision": self.new_decision,
            "decision_changed": self.decision_changed,
            "impact": self.impact,
        }


@dataclass
class AblationAnalysis:
    """Remove each major evidence source independently and measure change.

    Purpose: determine which domains actually influenced the decision.
    """
    analysis_id: str = field(default_factory=lambda: str(uuid4()))
    base_decision: str = ""
    base_confidence: float = 0.0
    ablations: list[AblationResult] = field(default_factory=list)
    critical_domains: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute_critical(self) -> None:
        self.critical_domains = [
            a.removed_domain for a in self.ablations
            if a.impact == "CRITICAL"
        ]

    def is_complete(self) -> bool:
        return bool(self.base_decision and self.ablations)

    def to_dict(self) -> dict:
        return {
            "analysis_id": self.analysis_id,
            "base_decision": self.base_decision,
            "base_confidence": self.base_confidence,
            "ablations": [a.to_dict() for a in self.ablations],
            "critical_domains": self.critical_domains,
            "generated_at": self.generated_at,
        }


# ── 4. CONTRIBUTION ACCOUNTING ──

@dataclass
class DomainContribution:
    """Contribution from a single domain."""
    domain: str = ""
    contribution_pct: float = 0.0
    key_finding: str = ""
    evidence_items: int = 0

    def to_dict(self) -> dict:
        return {
            "domain": self.domain,
            "contribution_pct": round(self.contribution_pct, 1),
            "key_finding": self.key_finding,
            "evidence_items": self.evidence_items,
        }


@dataclass
class ContributionAccounting:
    """Quantified organizational contribution by domain.

    Prevents invisible dominance by a single domain.
    Each domain's contribution is independently quantified.
    """
    analysis_id: str = field(default_factory=lambda: str(uuid4()))
    contributions: list[DomainContribution] = field(default_factory=list)
    dominant_domain: str = ""
    dominant_pct: float = 0.0
    balance_assessment: str = ""  # "BALANCED", "MODERATELY_BALANCED", "DOMINATED"
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute_balance(self) -> None:
        if not self.contributions:
            return
        self.dominant_domain = max(self.contributions, key=lambda c: c.contribution_pct).domain
        self.dominant_pct = max(c.contribution_pct for c in self.contributions)
        if self.dominant_pct > 50:
            self.balance_assessment = "DOMINATED"
        elif self.dominant_pct > 35:
            self.balance_assessment = "MODERATELY_BALANCED"
        else:
            self.balance_assessment = "BALANCED"

    def is_complete(self) -> bool:
        return bool(self.contributions and sum(c.contribution_pct for c in self.contributions) >= 99.0)

    def to_dict(self) -> dict:
        return {
            "analysis_id": self.analysis_id,
            "contributions": [c.to_dict() for c in self.contributions],
            "dominant_domain": self.dominant_domain,
            "dominant_pct": round(self.dominant_pct, 1),
            "balance_assessment": self.balance_assessment,
            "generated_at": self.generated_at,
        }


# ── 5. SYNTHESIS ANALYSIS ──

@dataclass
class SynthesisAnalysis:
    """Distinguish direct evidence reuse from organizational synthesis from novel inference.

    Estimates how much of the recommendation comes from:
    - Direct evidence reuse (summarization of existing findings)
    - Cross-domain synthesis (connecting evidence across domains)
    - Novel organizational reasoning (inference that did not exist in any single input)
    """
    analysis_id: str = field(default_factory=lambda: str(uuid4()))
    direct_evidence_reuse_pct: float = 0.0
    cross_domain_synthesis_pct: float = 0.0
    novel_organizational_reasoning_pct: float = 0.0
    reasoning_depth: str = ""  # "DEEP", "MODERATE", "SHALLOW"
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute_depth(self) -> None:
        if self.novel_organizational_reasoning_pct >= 20:
            self.reasoning_depth = "DEEP"
        elif self.novel_organizational_reasoning_pct >= 10:
            self.reasoning_depth = "MODERATE"
        else:
            self.reasoning_depth = "SHALLOW"

    def is_complete(self) -> bool:
        total = (self.direct_evidence_reuse_pct +
                 self.cross_domain_synthesis_pct +
                 self.novel_organizational_reasoning_pct)
        return 98.0 <= total <= 102.0  # Allow 2% rounding tolerance

    def to_dict(self) -> dict:
        return {
            "analysis_id": self.analysis_id,
            "direct_evidence_reuse_pct": round(self.direct_evidence_reuse_pct, 1),
            "cross_domain_synthesis_pct": round(self.cross_domain_synthesis_pct, 1),
            "novel_organizational_reasoning_pct": round(self.novel_organizational_reasoning_pct, 1),
            "reasoning_depth": self.reasoning_depth,
            "generated_at": self.generated_at,
        }


# ── TRANSPARENCY PACKAGE ──

class TransparencyGateResult(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    HOLD = "HOLD"


@dataclass
class TransparencyPackage:
    """The complete DTL transparency package — all five required outputs.

    No recommendation may be emitted without this package passing QG-DTL-01.
    """
    package_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""

    # Five required outputs
    provenance: ProvenanceChain | None = None
    counterfactual: CounterfactualAnalysis | None = None
    ablation: AblationAnalysis | None = None
    contributions: ContributionAccounting | None = None
    synthesis: SynthesisAnalysis | None = None

    # Quality Gate
    gate_result: TransparencyGateResult = TransparencyGateResult.FAIL
    gate_checks: dict[str, bool] = field(default_factory=dict)
    recommendation_held: bool = True
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def evaluate_gate(self) -> TransparencyGateResult:
        """QG-DTL-01: All five outputs must be present and complete."""
        self.gate_checks = {
            "provenance_complete": self.provenance is not None and self.provenance.is_complete(),
            "counterfactual_complete": self.counterfactual is not None and self.counterfactual.is_complete(),
            "ablation_complete": self.ablation is not None and self.ablation.is_complete(),
            "contributions_complete": self.contributions is not None and self.contributions.is_complete(),
            "synthesis_complete": self.synthesis is not None and self.synthesis.is_complete(),
        }
        self.gate_result = (
            TransparencyGateResult.PASS if all(self.gate_checks.values())
            else TransparencyGateResult.FAIL
        )
        self.recommendation_held = not all(self.gate_checks.values())
        return self.gate_result

    def to_dict(self) -> dict:
        return {
            "package_id": self.package_id,
            "mission_id": self.mission_id,
            "gate_result": self.gate_result.value,
            "gate_checks": self.gate_checks,
            "recommendation_held": self.recommendation_held,
            "provenance": self.provenance.to_dict() if self.provenance else None,
            "counterfactual": self.counterfactual.to_dict() if self.counterfactual else None,
            "ablation": self.ablation.to_dict() if self.ablation else None,
            "contributions": self.contributions.to_dict() if self.contributions else None,
            "synthesis": self.synthesis.to_dict() if self.synthesis else None,
            "generated_at": self.generated_at,
        }

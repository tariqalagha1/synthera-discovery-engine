"""Committee Types — members, votes, consensus, decisions, reports.

Scientific decision-making body of Synthera. Converts supervised
specialist outputs into governed organizational recommendations.

Pluggable voting mechanisms, versioned decision contracts,
preserve dissent by default, additive representation model.

Committees do NOT generate evidence, execute workflows, or enforce policy.
Committees evaluate organizational outputs and create decisions.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


# ── Committee Roles ──

class CommitteeRole(str, Enum):
    LITERATURE_REP = "LITERATURE_REP"
    RWE_REP = "RWE_REP"
    MECHANISM_REP = "MECHANISM_REP"
    REGULATORY_REP = "REGULATORY_REP"
    TRANSLATIONAL_REP = "TRANSLATIONAL_REP"
    GOVERNANCE_REP = "GOVERNANCE_REP"
    MISSION_SUPERVISOR_REP = "MISSION_SUPERVISOR_REP"


# ── Decision Types ──

class CommitteeDecision(str, Enum):
    APPROVE = "APPROVE"
    APPROVE_WITH_RESERVATIONS = "APPROVE_WITH_RESERVATIONS"
    REQUIRE_MORE_EVIDENCE = "REQUIRE_MORE_EVIDENCE"
    REJECT = "REJECT"
    ESCALATE = "ESCALATE"


class VoteOption(str, Enum):
    APPROVE = "APPROVE"
    APPROVE_WITH_RESERVATIONS = "APPROVE_WITH_RESERVATIONS"
    REQUIRE_MORE_EVIDENCE = "REQUIRE_MORE_EVIDENCE"
    REJECT = "REJECT"
    ABSTAIN = "ABSTAIN"


class ConfidenceLevel(str, Enum):
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"
    INSUFFICIENT = "INSUFFICIENT"


# ── Committee Member ──

@dataclass
class CommitteeMember:
    """A committee member representing a specialist domain or role."""
    member_id: str = field(default_factory=lambda: str(uuid4()))
    role: CommitteeRole = CommitteeRole.LITERATURE_REP
    name: str = ""
    domain_expertise: str = ""
    voting_weight: float = 1.0  # Weight in consensus (default: equal)

    def to_dict(self) -> dict:
        return {
            "member_id": self.member_id,
            "role": self.role.value,
            "name": self.name,
            "domain_expertise": self.domain_expertise,
            "voting_weight": self.voting_weight,
        }


# ── Individual Vote ──

@dataclass
class MemberVote:
    """A single committee member's vote."""
    vote_id: str = field(default_factory=lambda: str(uuid4()))
    member: CommitteeMember = field(default_factory=CommitteeMember)
    vote: VoteOption = VoteOption.ABSTAIN
    rationale: str = ""
    reservations: list[str] = field(default_factory=list)
    confidence: ConfidenceLevel = ConfidenceLevel.MODERATE
    evidence_references: list[str] = field(default_factory=list)
    cast_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "vote_id": self.vote_id,
            "member_role": self.member.role.value,
            "vote": self.vote.value,
            "rationale": self.rationale,
            "reservations": self.reservations,
            "confidence": self.confidence.value,
            "evidence_references": self.evidence_references,
            "cast_at": self.cast_at,
        }


# ── Minority Opinion ──

@dataclass
class MinorityOpinion:
    """A dissenting opinion preserved in the committee record."""
    opinion_id: str = field(default_factory=lambda: str(uuid4()))
    member_role: CommitteeRole = CommitteeRole.LITERATURE_REP
    position: str = ""
    rationale: str = ""
    supporting_evidence: list[str] = field(default_factory=list)
    recorded_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "opinion_id": self.opinion_id,
            "member_role": self.member_role.value,
            "position": self.position,
            "rationale": self.rationale,
            "supporting_evidence": self.supporting_evidence,
            "recorded_at": self.recorded_at,
        }


# ── Consensus Result ──

@dataclass
class ConsensusResult:
    """The result of a committee consensus process."""
    consensus_id: str = field(default_factory=lambda: str(uuid4()))
    decision: CommitteeDecision = CommitteeDecision.APPROVE
    votes: list[MemberVote] = field(default_factory=list)
    minority_opinions: list[MinorityOpinion] = field(default_factory=list)
    consensus_reached: bool = True
    agreement_pct: float = 100.0
    collective_confidence: ConfidenceLevel = ConfidenceLevel.HIGH
    vote_distribution: dict[str, int] = field(default_factory=dict)
    decision_rationale: str = ""
    contradictions_preserved: int = 0
    unresolved_contradictions: int = 0
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute_distribution(self) -> dict[str, int]:
        dist: dict[str, int] = {}
        for v in self.votes:
            key = v.vote.value
            dist[key] = dist.get(key, 0) + 1
        self.vote_distribution = dist
        return dist

    def compute_agreement(self) -> float:
        """Percentage of members voting with the majority."""
        if not self.votes:
            self.agreement_pct = 100.0
            return 100.0

        non_abstain = [v for v in self.votes if v.vote != VoteOption.ABSTAIN]
        if not non_abstain:
            self.agreement_pct = 0.0
            return 0.0

        dist = self.compute_distribution()
        max_votes = max(dist.get(opt.value, 0) for opt in VoteOption)
        total = len(non_abstain)
        self.agreement_pct = round(max_votes / total * 100, 1) if total > 0 else 0.0
        return self.agreement_pct

    def is_consensus(self, threshold_pct: float = 67.0) -> bool:
        """Check if consensus was reached (default: 2/3 majority)."""
        return self.compute_agreement() >= threshold_pct

    def to_dict(self) -> dict:
        return {
            "consensus_id": self.consensus_id,
            "decision": self.decision.value,
            "votes": [v.to_dict() for v in self.votes],
            "minority_opinions": [m.to_dict() for m in self.minority_opinions],
            "consensus_reached": self.consensus_reached,
            "agreement_pct": self.agreement_pct,
            "collective_confidence": self.collective_confidence.value,
            "vote_distribution": self.vote_distribution,
            "decision_rationale": self.decision_rationale,
            "contradictions_preserved": self.contradictions_preserved,
            "unresolved_contradictions": self.unresolved_contradictions,
            "generated_at": self.generated_at,
        }


# ── Evidence Summary ──

@dataclass
class EvidenceSummary:
    """Aggregated evidence across all specialist domains."""
    summary_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    target_molecule: str = ""
    domains_contributing: list[str] = field(default_factory=list)
    total_evidence_items: int = 0
    evidence_by_class: dict[str, int] = field(default_factory=dict)
    contradictions: list[str] = field(default_factory=list)
    key_findings: list[str] = field(default_factory=list)
    confidence_ranges: dict[str, tuple[float, float]] = field(default_factory=dict)
    data_gaps: list[str] = field(default_factory=list)
    aggregated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "summary_id": self.summary_id,
            "mission_id": self.mission_id,
            "target_molecule": self.target_molecule,
            "domains_contributing": self.domains_contributing,
            "total_evidence_items": self.total_evidence_items,
            "evidence_by_class": self.evidence_by_class,
            "contradictions": self.contradictions,
            "key_findings": self.key_findings,
            "confidence_ranges": {
                k: list(v) for k, v in self.confidence_ranges.items()
            },
            "data_gaps": self.data_gaps,
            "aggregated_at": self.aggregated_at,
        }


# ── Committee Recommendation ──

@dataclass
class CommitteeRecommendation:
    """Full organizational recommendation from a committee."""
    recommendation_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    decision: CommitteeDecision = CommitteeDecision.APPROVE
    consensus: ConsensusResult = field(default_factory=ConsensusResult)
    evidence_summary: EvidenceSummary = field(default_factory=EvidenceSummary)
    rationale: str = ""
    conditions: list[str] = field(default_factory=list)
    reservations: list[str] = field(default_factory=list)
    next_steps: list[str] = field(default_factory=list)
    escalation_target: str = ""
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    provenance_hash: str = ""

    def compute_provenance(self) -> str:
        content = (
            f"{self.recommendation_id}{self.mission_id}"
            f"{self.decision.value}{self.consensus.agreement_pct}"
            f"{self.generated_at}"
        )
        self.provenance_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.provenance_hash

    def to_dict(self) -> dict:
        return {
            "recommendation_id": self.recommendation_id,
            "mission_id": self.mission_id,
            "decision": self.decision.value,
            "consensus": self.consensus.to_dict(),
            "evidence_summary": self.evidence_summary.to_dict(),
            "rationale": self.rationale,
            "conditions": self.conditions,
            "reservations": self.reservations,
            "next_steps": self.next_steps,
            "escalation_target": self.escalation_target,
            "generated_at": self.generated_at,
            "provenance_hash": self.provenance_hash,
        }


# ── Consensus Strategy Interface (pluggable) ──

class ConsensusStrategy(ABC):
    """Abstract consensus strategy — pluggable voting algorithm.

    Implementations:
    - MajorityVote: simple majority wins
    - WeightedVote: domain-expertise weighted
    - SupermajorityVote: 2/3 required
    - DelphiMethod: iterative consensus (future)
    """

    @abstractmethod
    def compute_consensus(
        self, votes: list[MemberVote], members: list[CommitteeMember],
    ) -> ConsensusResult:
        """Compute consensus from member votes."""
        ...


# ── Committee Report ──

@dataclass
class CommitteeReport:
    """Complete committee deliberation report."""
    report_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    recommendation: CommitteeRecommendation | None = None
    members: list[CommitteeMember] = field(default_factory=list)
    votes: list[MemberVote] = field(default_factory=list)
    minority_opinions: list[MinorityOpinion] = field(default_factory=list)
    evidence_summary: EvidenceSummary | None = None
    contradictions_preserved: int = 0
    unresolved_contradictions: int = 0
    dissent_recorded: bool = False
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    provenance_hash: str = ""

    def compute_provenance(self) -> str:
        content = (
            f"{self.report_id}{self.mission_id}"
            f"{len(self.votes)}{len(self.minority_opinions)}"
            f"{self.generated_at}"
        )
        self.provenance_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.provenance_hash

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "mission_id": self.mission_id,
            "recommendation": self.recommendation.to_dict() if self.recommendation else None,
            "members": [m.to_dict() for m in self.members],
            "votes": [v.to_dict() for v in self.votes],
            "minority_opinions": [m.to_dict() for m in self.minority_opinions],
            "evidence_summary": self.evidence_summary.to_dict() if self.evidence_summary else None,
            "contradictions_preserved": self.contradictions_preserved,
            "unresolved_contradictions": self.unresolved_contradictions,
            "dissent_recorded": self.dissent_recorded,
            "generated_at": self.generated_at,
            "provenance_hash": self.provenance_hash,
        }

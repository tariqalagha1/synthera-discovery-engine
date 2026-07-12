"""Synthera Committee and Consensus Layer — MISSION-M7.

Scientific decision-making body: aggregates evidence, preserves
contradictions, computes consensus, records minority opinions,
and produces organizational recommendations.

Pluggable voting mechanisms, versioned decision contracts,
preserve dissent by default, additive representation model.

Principle: Committees create decisions.
"""

from .committee_types import (
    CommitteeRole, CommitteeDecision, VoteOption, ConfidenceLevel,
    CommitteeMember, MemberVote, MinorityOpinion,
    ConsensusResult, EvidenceSummary,
    CommitteeRecommendation, CommitteeReport,
    ConsensusStrategy,
)
from .committee_modules import (
    EvidenceAggregator, MajorityVote, WeightedVote, SupermajorityVote,
    CommitteeSession,
)
from .committee_service import CommitteeService

__all__ = [
    # Types
    "CommitteeRole", "CommitteeDecision", "VoteOption", "ConfidenceLevel",
    "CommitteeMember", "MemberVote", "MinorityOpinion",
    "ConsensusResult", "EvidenceSummary",
    "CommitteeRecommendation", "CommitteeReport",
    "ConsensusStrategy",
    # Components
    "EvidenceAggregator", "MajorityVote", "WeightedVote", "SupermajorityVote",
    "CommitteeSession",
    # Service
    "CommitteeService",
]

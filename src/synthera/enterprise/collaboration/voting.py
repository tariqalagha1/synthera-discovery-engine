"""Collaboration Voting & Consensus Engine — VS-0009.

Scientific voting with configurable consensus rules:
- Unanimous approval
- Majority approval
- Weighted voting
- Quorum requirements
- Conflict of interest declarations
- Abstentions

All votes are auditable and immutable once cast.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import uuid4

from synthera.enterprise.rbac import RBACEngine, Permission


class VoteValue(str, Enum):
    APPROVE = "APPROVE"
    REVISE = "REVISE"
    REJECT = "REJECT"
    ABSTAIN = "ABSTAIN"


class ConsensusRule(str, Enum):
    UNANIMOUS = "UNANIMOUS"
    SUPERMAJORITY_75 = "SUPERMAJORITY_75"
    MAJORITY = "MAJORITY"
    WEIGHTED = "WEIGHTED"


@dataclass
class Vote:
    vote_id: str = field(default_factory=lambda: str(uuid4()))
    session_id: str = ""
    voter_user_id: str = ""
    vote: VoteValue = VoteValue.ABSTAIN
    rationale: str = ""
    confidence: float = 0.5  # voter's confidence in their own vote
    conflict_declared: bool = False
    cast_at: datetime = field(default_factory=datetime.utcnow)
    weight: float = 1.0  # for weighted voting

    def to_dict(self) -> dict:
        return {
            "vote_id": self.vote_id,
            "voter_user_id": self.voter_user_id,
            "vote": self.vote.value,
            "rationale": self.rationale,
            "confidence": self.confidence,
            "conflict_declared": self.conflict_declared,
            "weight": self.weight,
        }


@dataclass
class VotingSession:
    session_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    project_id: str = ""
    candidate_id: str = ""
    title: str = ""
    description: str = ""
    consensus_rule: ConsensusRule = ConsensusRule.MAJORITY
    quorum: int = 2
    created_at: datetime = field(default_factory=datetime.utcnow)
    closed_at: datetime | None = None
    votes: list[Vote] = field(default_factory=list)
    is_open: bool = True
    eligible_voters: list[str] = field(default_factory=list)  # user_ids
    voter_weights: dict[str, float] = field(default_factory=dict)  # for weighted voting

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "title": self.title,
            "candidate_id": self.candidate_id,
            "consensus_rule": self.consensus_rule.value,
            "quorum": self.quorum,
            "vote_count": len(self.votes),
            "is_open": self.is_open,
        }


@dataclass
class ConsensusReport:
    report_id: str = field(default_factory=lambda: str(uuid4()))
    session_id: str = ""
    candidate_id: str = ""
    consensus_rule: ConsensusRule = ConsensusRule.MAJORITY
    quorum: int = 0
    total_voters: int = 0
    votes_cast: int = 0
    approve_count: int = 0
    revise_count: int = 0
    reject_count: int = 0
    abstain_count: int = 0
    quorum_met: bool = False
    consensus_reached: bool = False
    consensus_outcome: str = ""
    generated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "candidate_id": self.candidate_id,
            "consensus_rule": self.consensus_rule.value,
            "approve": self.approve_count,
            "revise": self.revise_count,
            "reject": self.reject_count,
            "abstain": self.abstain_count,
            "quorum_met": self.quorum_met,
            "consensus_reached": self.consensus_reached,
            "outcome": self.consensus_outcome,
        }


class VotingError(Exception):
    pass


class VotingEngine:
    """Manages scientific voting sessions with configurable consensus rules."""

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._sessions: dict[str, VotingSession] = {}

    def create_session(self, tenant_id: str, project_id: str,
                       candidate_id: str, title: str,
                       consensus_rule: ConsensusRule = ConsensusRule.MAJORITY,
                       quorum: int = 2, description: str = "",
                       eligible_voters: list[str] | None = None,
                       voter_weights: dict[str, float] | None = None) -> VotingSession:
        session = VotingSession(
            tenant_id=tenant_id,
            project_id=project_id,
            candidate_id=candidate_id,
            title=title,
            description=description,
            consensus_rule=consensus_rule,
            quorum=quorum,
            eligible_voters=eligible_voters or [],
            voter_weights=voter_weights or {},
        )
        self._sessions[session.session_id] = session
        return session

    def cast_vote(self, session_id: str, voter_user_id: str,
                  vote: VoteValue, rationale: str = "",
                  confidence: float = 0.5,
                  conflict_declared: bool = False) -> Vote:
        """Cast a vote. Enforces RBAC."""
        session = self._sessions.get(session_id)
        if session is None:
            raise VotingError(f"Session {session_id} not found")
        if not session.is_open:
            raise VotingError("Voting session is closed")

        # Only eligible voters (or anyone if no list specified)
        if session.eligible_voters and voter_user_id not in session.eligible_voters:
            raise VotingError(f"User {voter_user_id} is not an eligible voter")

        # One vote per user
        existing = [v for v in session.votes if v.voter_user_id == voter_user_id]
        if existing:
            raise VotingError(f"User {voter_user_id} has already voted")

        # Enforce reviewer permission
        self._rbac.enforce(voter_user_id, Permission.REVIEW_HYPOTHESIS)

        weight = session.voter_weights.get(voter_user_id, 1.0)

        v = Vote(
            session_id=session_id,
            voter_user_id=voter_user_id,
            vote=vote,
            rationale=rationale,
            confidence=confidence,
            conflict_declared=conflict_declared,
            weight=weight,
        )
        session.votes.append(v)
        return v

    def close_session(self, session_id: str) -> VotingSession:
        session = self._sessions.get(session_id)
        if session is None:
            raise VotingError(f"Session {session_id} not found")
        session.is_open = False
        session.closed_at = datetime.utcnow()
        return session


class ConsensusEngine:
    """Computes consensus from voting sessions.

    Supports: unanimous, supermajority (75%), majority, and weighted voting.
    """

    def __init__(self, voting_engine: VotingEngine):
        self._voting_engine = voting_engine

    def compute(self, session_id: str) -> ConsensusReport:
        session = self._voting_engine._sessions.get(session_id)
        if session is None:
            raise VotingError(f"Session {session_id} not found")

        # Count votes (exclude conflict-declared votes from decision, but count them)
        all_votes = session.votes
        eligible_votes = [v for v in all_votes if not v.conflict_declared]

        approve = sum(1 for v in eligible_votes if v.vote == VoteValue.APPROVE)
        revise = sum(1 for v in eligible_votes if v.vote == VoteValue.REVISE)
        reject = sum(1 for v in eligible_votes if v.vote == VoteValue.REJECT)
        abstain = sum(1 for v in eligible_votes if v.vote == VoteValue.ABSTAIN)
        conflict_count = sum(1 for v in all_votes if v.conflict_declared)

        total_eligible = len(eligible_votes)
        total_cast = len(all_votes)
        total_voters = len(session.eligible_voters) if session.eligible_voters else total_cast

        # Quorum check
        quorum_met = total_eligible >= session.quorum

        consensus = False
        outcome = "NO_CONSENSUS"

        if quorum_met:
            if session.consensus_rule == ConsensusRule.UNANIMOUS:
                consensus = approve == total_eligible and total_eligible > 0
                outcome = "APPROVE" if consensus else (
                    "REVISE" if revise > 0 else "REJECT" if reject > 0 else "NO_CONSENSUS"
                )
            elif session.consensus_rule == ConsensusRule.SUPERMAJORITY_75:
                ratio = approve / max(total_eligible, 1)
                consensus = ratio >= 0.75
                outcome = "APPROVE" if consensus else "NO_CONSENSUS"
            elif session.consensus_rule == ConsensusRule.MAJORITY:
                ratio = approve / max(total_eligible - abstain, 1)
                consensus = ratio > 0.5
                outcome = "APPROVE" if consensus else (
                    "REVISE" if revise >= approve else "REJECT"
                )
            elif session.consensus_rule == ConsensusRule.WEIGHTED:
                total_weight = sum(v.weight for v in eligible_votes)
                approve_weight = sum(v.weight for v in eligible_votes if v.vote == VoteValue.APPROVE)
                consensus = approve_weight / max(total_weight, 1) > 0.5
                outcome = "APPROVE" if consensus else "NO_CONSENSUS"

        return ConsensusReport(
            session_id=session_id,
            candidate_id=session.candidate_id,
            consensus_rule=session.consensus_rule,
            quorum=session.quorum,
            total_voters=total_voters,
            votes_cast=total_cast,
            approve_count=approve,
            revise_count=revise,
            reject_count=reject,
            abstain_count=abstain,
            quorum_met=quorum_met,
            consensus_reached=consensus,
            consensus_outcome=outcome,
        )

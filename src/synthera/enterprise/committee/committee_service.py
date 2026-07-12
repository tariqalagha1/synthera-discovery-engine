"""Committee Service — scientific decision-making orchestrator (Pattern I).

Orchestrates the complete committee deliberation lifecycle:
1. Convenes members from all specialist domains
2. Aggregates evidence across domains
3. Collects votes from each member
4. Computes consensus using pluggable strategies
5. Records minority opinions
6. Produces organizational recommendations
7. Generates full committee reports

Pluggable voting mechanisms, preserve dissent by default,
additive representation model.

Committees do NOT generate evidence, execute workflows, or enforce policy.
Committees evaluate organizational outputs and create decisions.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .committee_types import (
    CommitteeRole, CommitteeDecision, VoteOption, ConfidenceLevel,
    CommitteeMember, CommitteeRecommendation, CommitteeReport,
    ConsensusStrategy, EvidenceSummary,
)
from .committee_modules import (
    EvidenceAggregator, MajorityVote, WeightedVote, SupermajorityVote,
    CommitteeSession,
)


class CommitteeService:
    """Scientific decision-making body of Synthera.

    Convenes committees, aggregates evidence, computes consensus,
    records minority opinions, and produces organizational recommendations.

    Principle: Committees create decisions.
    """

    # Default committee composition
    DEFAULT_ROLES = [
        CommitteeRole.LITERATURE_REP,
        CommitteeRole.RWE_REP,
        CommitteeRole.MECHANISM_REP,
        CommitteeRole.REGULATORY_REP,
        CommitteeRole.TRANSLATIONAL_REP,
        CommitteeRole.GOVERNANCE_REP,
        CommitteeRole.MISSION_SUPERVISOR_REP,
    ]

    def __init__(self, strategy: ConsensusStrategy | None = None):
        self.aggregator = EvidenceAggregator()
        self.default_strategy = strategy or MajorityVote()
        self._sessions: dict[str, CommitteeSession] = {}
        self._recommendations: list[CommitteeRecommendation] = []
        self._reports: list[CommitteeReport] = []
        self._audit_log: list[dict] = []

    # ── Committee Deliberation ──

    def convene_committee(
        self,
        mission_id: str,
        roles: list[CommitteeRole] | None = None,
        strategy: ConsensusStrategy | None = None,
    ) -> CommitteeSession:
        """Convene a committee for a mission.

        Args:
            mission_id: Mission identifier
            roles: Committee roles to include (default: all 7)
            strategy: Consensus strategy (default: MajorityVote)

        Returns:
            Convened CommitteeSession ready for deliberation
        """
        session = CommitteeSession(strategy or self.default_strategy)
        session.convene(roles or self.DEFAULT_ROLES)
        self._sessions[mission_id] = session
        self._audit("committee_convened", {
            "mission_id": mission_id,
            "members": len(session.members),
        })
        return session

    def deliberate(
        self,
        mission_id: str,
        artifacts: dict[str, dict[str, Any]],
        votes: dict[str, tuple[VoteOption, str]] | None = None,
        target_molecule: str = "",
    ) -> CommitteeRecommendation:
        """Run a full committee deliberation.

        1. Convene the committee
        2. Aggregate evidence across domains
        3. Collect votes
        4. Compute consensus
        5. Produce recommendation

        Args:
            mission_id: Mission identifier
            artifacts: Dict of domain → {artifact_name: data}
            votes: Dict of role → (vote, rationale)
            target_molecule: Target molecule name

        Returns:
            CommitteeRecommendation with consensus and evidence
        """
        session = self.convene_committee(mission_id)

        # Aggregate evidence
        evidence = self.aggregator.aggregate(mission_id, artifacts, target_molecule)

        # Collect votes if provided
        if votes:
            session.collect_votes(votes)

        # Produce recommendation
        recommendation = session.produce_recommendation(mission_id, evidence)
        self._recommendations.append(recommendation)
        self._audit("deliberation_complete", {
            "mission_id": mission_id,
            "decision": recommendation.decision.value,
            "agreement": recommendation.consensus.agreement_pct,
        })
        return recommendation

    def deliberate_with_findings(
        self,
        mission_id: str,
        findings: dict[str, Any],
        target_molecule: str = "",
    ) -> CommitteeRecommendation:
        """Deliberate using pre-compiled findings from all domains.

        Args:
            mission_id: Mission identifier
            findings: Dict of domain → findings data
            target_molecule: Target molecule name

        Returns:
            CommitteeRecommendation
        """
        session = self.convene_committee(mission_id)

        # Build evidence from findings
        evidence = EvidenceSummary(
            mission_id=mission_id,
            target_molecule=target_molecule,
            domains_contributing=list(findings.keys()),
            total_evidence_items=sum(
                len(v.get("evidence_items", [])) if isinstance(v, dict) else 1
                for v in findings.values()
            ),
            key_findings=[
                f"{domain}: {data.get('summary', '')}"
                for domain, data in findings.items()
                if isinstance(data, dict)
            ],
            contradictions=[
                c for data in findings.values()
                if isinstance(data, dict)
                for c in data.get("contradictions", [])
            ],
        )

        return session.produce_recommendation(mission_id, evidence)

    # ── Voting Operations ──

    def cast_vote(
        self,
        mission_id: str,
        role: CommitteeRole,
        vote: VoteOption,
        rationale: str = "",
        confidence: ConfidenceLevel = ConfidenceLevel.MODERATE,
    ) -> CommitteeRecommendation | None:
        """A committee member casts their vote."""
        session = self._sessions.get(mission_id)
        if session is None:
            return None

        member = self._find_member_by_role(session, role)
        if member is None:
            return None

        session.cast_vote(member, vote, rationale, confidence=confidence)

        if len(session.votes) == len(session.members):
            evidence = EvidenceSummary(mission_id=mission_id)
            rec = session.produce_recommendation(mission_id, evidence)
            self._recommendations.append(rec)
            return rec

        return None

    # ── Recommendation Management ──

    def get_recommendation(self, mission_id: str) -> CommitteeRecommendation | None:
        for rec in reversed(self._recommendations):
            if rec.mission_id == mission_id:
                return rec
        return None

    def list_recommendations(self) -> list[dict]:
        return [r.to_dict() for r in self._recommendations]

    # ── Reports ──

    def generate_report(
        self,
        mission_id: str,
        artifacts: dict[str, dict[str, Any]] | None = None,
        target_molecule: str = "",
    ) -> CommitteeReport:
        """Generate a complete committee report."""
        session = self._sessions.get(mission_id)
        if session is None:
            session = self.convene_committee(mission_id)

        evidence = self.aggregator.aggregate(
            mission_id, artifacts or {}, target_molecule,
        )
        report = session.generate_report(mission_id, evidence)
        self._reports.append(report)
        return report

    def get_reports(self) -> list[dict]:
        return [r.to_dict() for r in self._reports]

    # ── Certification ──

    def generate_certification(self) -> dict:
        content = (
            f"COMMITTEE"
            f"{datetime.now(timezone.utc).isoformat()}"
            f"{len(self._recommendations)}"
            f"{len(self._reports)}"
        )
        return {
            "component": "COMMITTEE_LAYER",
            "status": "CERTIFIED",
            "recommendations_produced": len(self._recommendations),
            "reports_generated": len(self._reports),
            "committee_roles": 7,
            "consensus_strategies": ["MajorityVote", "WeightedVote", "SupermajorityVote"],
            "decision_types": len(CommitteeDecision),
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "Committees create decisions.",
        }

    # ── Internal ──

    @staticmethod
    def _find_member_by_role(session: CommitteeSession,
                             role: CommitteeRole) -> CommitteeMember | None:
        for m in session.members:
            if m.role == role:
                return m
        return None

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

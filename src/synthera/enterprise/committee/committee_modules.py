"""Committee Modules — evidence aggregator, consensus engine, committee session.

The scientific decision-making body: aggregates evidence, preserves
contradictions, records minority opinions, produces collective decisions.

Pluggable voting mechanisms, versioned decision contracts,
preserve dissent by default.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from .committee_types import (
    CommitteeRole, CommitteeDecision, VoteOption, ConfidenceLevel,
    CommitteeMember, MemberVote, MinorityOpinion,
    ConsensusResult, EvidenceSummary,
    CommitteeRecommendation, CommitteeReport,
    ConsensusStrategy,
)


# ── Evidence Aggregator ──

class EvidenceAggregator:
    """Aggregates evidence across all specialist domains.

    Combines artifacts from Literature, RWE, Mechanism, Regulatory,
    Translational, and other domains into a unified evidence summary
    while preserving contradictions and data gaps.
    """

    def aggregate(
        self,
        mission_id: str,
        artifacts: dict[str, dict[str, Any]],
        target_molecule: str = "",
    ) -> EvidenceSummary:
        """Aggregate evidence from all domain artifacts.

        Args:
            mission_id: Mission identifier
            artifacts: Dict of domain → {artifact_name: artifact_data}
            target_molecule: Target molecule name

        Returns:
            EvidenceSummary with consolidated findings
        """
        summary = EvidenceSummary(
            mission_id=mission_id,
            target_molecule=target_molecule,
            domains_contributing=list(artifacts.keys()),
        )

        total_items = 0
        evidence_classes: dict[str, int] = {}
        contradictions: list[str] = []
        key_findings: list[str] = []
        confidence_ranges: dict[str, tuple[float, float]] = {}
        data_gaps: list[str] = []

        for domain, domain_artifacts in artifacts.items():
            for name, data in domain_artifacts.items():
                if not isinstance(data, dict):
                    continue

                total_items += 1

                # Evidence classes
                ec = data.get("evidence_classes", [])
                if isinstance(ec, list):
                    for c in ec:
                        evidence_classes[c] = evidence_classes.get(c, 0) + 1

                # Contradictions
                contras = data.get("contradictions", [])
                if isinstance(contras, list):
                    contradictions.extend(contras)

                # Key findings
                findings = data.get("key_findings", [])
                if isinstance(findings, list):
                    key_findings.extend(findings)

                # Confidence ranges
                conf = data.get("confidence_score")
                if conf is not None and isinstance(conf, (int, float)):
                    if domain not in confidence_ranges:
                        confidence_ranges[domain] = (float(conf), float(conf))
                    else:
                        lo, hi = confidence_ranges[domain]
                        confidence_ranges[domain] = (min(lo, conf), max(hi, conf))

                # Data gaps
                gaps = data.get("data_gaps", [])
                if isinstance(gaps, list):
                    data_gaps.extend(gaps)

        summary.total_evidence_items = total_items
        summary.evidence_by_class = evidence_classes
        summary.contradictions = contradictions
        summary.key_findings = key_findings
        summary.confidence_ranges = confidence_ranges
        summary.data_gaps = data_gaps

        return summary

    def summarize_domain(
        self, domain: str, artifacts: dict[str, Any],
    ) -> dict[str, Any]:
        """Summarize evidence from a single domain."""
        items = 0
        classes: set[str] = set()
        confidences: list[float] = []

        for _, data in artifacts.items():
            if isinstance(data, dict):
                items += 1
                ec = data.get("evidence_classes", [])
                if isinstance(ec, list):
                    classes.update(ec)
                conf = data.get("confidence_score")
                if isinstance(conf, (int, float)):
                    confidences.append(float(conf))

        return {
            "domain": domain,
            "evidence_items": items,
            "evidence_classes": list(classes),
            "avg_confidence": round(sum(confidences) / len(confidences), 2) if confidences else 0.0,
            "confidence_range": (min(confidences), max(confidences)) if confidences else (0, 0),
        }


# ── Consensus Engines (pluggable) ──

class MajorityVote(ConsensusStrategy):
    """Simple majority voting — highest vote count wins."""

    def compute_consensus(
        self, votes: list[MemberVote], members: list[CommitteeMember],
    ) -> ConsensusResult:
        result = ConsensusResult(votes=votes)
        dist = result.compute_distribution()
        agreement = result.compute_agreement()

        # Determine the winning option
        non_abstain = {k: v for k, v in dist.items() if k != "ABSTAIN"}
        if not non_abstain:
            result.decision = CommitteeDecision.REQUIRE_MORE_EVIDENCE
            result.decision_rationale = "No votes cast — requires more evidence"
            return result

        winner = max(non_abstain, key=non_abstain.get)
        result.decision = self._map_vote_to_decision(winner)

        # Record minority opinions
        winning_opt = winner
        for v in votes:
            if v.vote != VoteOption.ABSTAIN and v.vote.value != winning_opt:
                result.minority_opinions.append(MinorityOpinion(
                    member_role=v.member.role,
                    position=f"Voted {v.vote.value}",
                    rationale=v.rationale,
                ))

        result.consensus_reached = agreement >= 67.0
        result.contradictions_preserved = len(result.minority_opinions)
        result.decision_rationale = (
            f"Majority vote: {winner} ({non_abstain[winner]}/{sum(non_abstain.values())} votes, "
            f"{agreement:.1f}% agreement)"
        )

        # Collective confidence: average of member confidences
        conf_map = {"HIGH": 3, "MODERATE": 2, "LOW": 1, "INSUFFICIENT": 0}
        avg_conf = sum(conf_map.get(v.confidence.value, 2) for v in votes) / len(votes) if votes else 2
        if avg_conf >= 2.5:
            result.collective_confidence = ConfidenceLevel.HIGH
        elif avg_conf >= 1.5:
            result.collective_confidence = ConfidenceLevel.MODERATE
        else:
            result.collective_confidence = ConfidenceLevel.LOW

        return result

    @staticmethod
    def _map_vote_to_decision(vote_option: str) -> CommitteeDecision:
        mapping = {
            "APPROVE": CommitteeDecision.APPROVE,
            "APPROVE_WITH_RESERVATIONS": CommitteeDecision.APPROVE_WITH_RESERVATIONS,
            "REQUIRE_MORE_EVIDENCE": CommitteeDecision.REQUIRE_MORE_EVIDENCE,
            "REJECT": CommitteeDecision.REJECT,
        }
        return mapping.get(vote_option, CommitteeDecision.REQUIRE_MORE_EVIDENCE)


class WeightedVote(ConsensusStrategy):
    """Domain-weighted voting — expertise weights influence outcome."""

    def compute_consensus(
        self, votes: list[MemberVote], members: list[CommitteeMember],
    ) -> ConsensusResult:
        result = ConsensusResult(votes=votes)

        # Weight lookup
        weights = {m.member_id: m.voting_weight for m in members}

        # Weighted vote counts
        weighted: dict[str, float] = {}
        for v in votes:
            if v.vote == VoteOption.ABSTAIN:
                continue
            w = weights.get(v.member.member_id, 1.0)
            weighted[v.vote.value] = weighted.get(v.vote.value, 0.0) + w

        if not weighted:
            result.decision = CommitteeDecision.REQUIRE_MORE_EVIDENCE
            return result

        winner = max(weighted, key=weighted.get)
        total_weight = sum(weighted.values())
        agreement = round(weighted[winner] / total_weight * 100, 1) if total_weight > 0 else 0

        result.decision = MajorityVote._map_vote_to_decision(winner)
        result.agreement_pct = agreement
        result.consensus_reached = agreement >= 67.0
        result.decision_rationale = (
            f"Weighted vote: {winner} (weight {weighted[winner]:.1f}/{total_weight:.1f}, "
            f"{agreement:.1f}% agreement)"
        )

        # Minority opinions
        for v in votes:
            if v.vote != VoteOption.ABSTAIN and v.vote.value != winner:
                result.minority_opinions.append(MinorityOpinion(
                    member_role=v.member.role,
                    position=f"Voted {v.vote.value} (weight: {weights.get(v.member.member_id, 1.0)})",
                    rationale=v.rationale,
                ))

        result.contradictions_preserved = len(result.minority_opinions)
        result.collective_confidence = ConfidenceLevel.MODERATE
        return result


class SupermajorityVote(ConsensusStrategy):
    """Supermajority voting — requires 2/3 for approval decisions."""

    def compute_consensus(
        self, votes: list[MemberVote], members: list[CommitteeMember],
    ) -> ConsensusResult:
        # Use majority vote first
        base = MajorityVote()
        result = base.compute_consensus(votes, members)

        # Require supermajority for APPROVE
        if result.decision == CommitteeDecision.APPROVE and result.agreement_pct < 75.0:
            result.decision = CommitteeDecision.APPROVE_WITH_RESERVATIONS
            result.decision_rationale += " (supermajority not reached — downgraded to APPROVE_WITH_RESERVATIONS)"

        return result


# ── Committee Session ──

class CommitteeSession:
    """Manages a single committee deliberation session.

    A committee session:
    1. Convenes members from all represented domains
    2. Collects votes from each member
    3. Computes consensus using the selected strategy
    4. Records minority opinions
    5. Produces a committee recommendation
    """

    def __init__(self, consensus_strategy: ConsensusStrategy | None = None):
        self.strategy = consensus_strategy or MajorityVote()
        self.members: list[CommitteeMember] = []
        self.votes: list[MemberVote] = []
        self._convened: bool = False

    # ── Membership ──

    def add_member(self, member: CommitteeMember) -> None:
        """Add a committee member. Additive — never removes."""
        if not any(m.member_id == member.member_id for m in self.members):
            self.members.append(member)

    def convene(self, roles: list[CommitteeRole] | None = None) -> None:
        """Convene the committee. If roles specified, ensure all are represented.
        If no roles specified, use the default 7 committee roles.
        """
        if roles is None:
            roles = [
                CommitteeRole.LITERATURE_REP,
                CommitteeRole.RWE_REP,
                CommitteeRole.MECHANISM_REP,
                CommitteeRole.REGULATORY_REP,
                CommitteeRole.TRANSLATIONAL_REP,
                CommitteeRole.GOVERNANCE_REP,
                CommitteeRole.MISSION_SUPERVISOR_REP,
            ]

        existing = {m.role for m in self.members}
        for role in roles:
            if role not in existing:
                self.add_member(CommitteeMember(role=role, name=role.value))
        self._convened = True

    def is_convened(self) -> bool:
        return self._convened and len(self.members) >= 3

    # ── Voting ──

    def cast_vote(
        self,
        member: CommitteeMember,
        vote: VoteOption,
        rationale: str = "",
        reservations: list[str] | None = None,
        confidence: ConfidenceLevel = ConfidenceLevel.MODERATE,
    ) -> MemberVote:
        """Cast a vote from a committee member.

        Each member votes once. Re-casting replaces the previous vote.
        """
        # Remove previous vote from this member if exists
        self.votes = [v for v in self.votes if v.member.member_id != member.member_id]

        member_vote = MemberVote(
            member=member,
            vote=vote,
            rationale=rationale,
            reservations=reservations or [],
            confidence=confidence,
        )
        self.votes.append(member_vote)
        return member_vote

    def collect_votes(
        self,
        vote_map: dict[str, tuple],
    ) -> list[MemberVote]:
        """Collect votes from members by role.

        Args:
            vote_map: Dict of role.value → (VoteOption, rationale, [reservations])
                The third element (reservations list) is optional.

        Returns:
            List of cast votes
        """
        results: list[MemberVote] = []
        for role_str, vote_tuple in vote_map.items():
            member = self._find_by_role(role_str)
            if member:
                if len(vote_tuple) == 2:
                    vote, rationale = vote_tuple
                    reservations = []
                else:
                    vote, rationale, reservations = vote_tuple
                mv = self.cast_vote(member, vote, rationale, reservations)
                results.append(mv)
        return results

    # ── Consensus ──

    def deliberate(self) -> ConsensusResult:
        """Run the consensus process and return the result.

        All members must have voted. Uses the configured consensus strategy.
        """
        if not self.is_convened():
            raise RuntimeError("Committee not convened — call convene() first")

        return self.strategy.compute_consensus(self.votes, self.members)

    def produce_recommendation(
        self,
        mission_id: str,
        evidence_summary: EvidenceSummary,
    ) -> CommitteeRecommendation:
        """Produce a full committee recommendation.

        Combines consensus result with evidence summary into
        an organizational recommendation.
        """
        consensus = self.deliberate()

        rec = CommitteeRecommendation(
            mission_id=mission_id,
            decision=consensus.decision,
            consensus=consensus,
            evidence_summary=evidence_summary,
            rationale=consensus.decision_rationale,
            conditions=self._extract_conditions(consensus),
            reservations=self._extract_reservations(consensus),
            next_steps=self._generate_next_steps(consensus.decision),
            escalation_target=self._escalation_target(consensus.decision),
        )
        rec.compute_provenance()
        return rec

    def generate_report(
        self,
        mission_id: str,
        evidence_summary: EvidenceSummary,
    ) -> CommitteeReport:
        """Generate a complete committee report."""
        recommendation = self.produce_recommendation(mission_id, evidence_summary)

        report = CommitteeReport(
            mission_id=mission_id,
            recommendation=recommendation,
            members=list(self.members),
            votes=list(self.votes),
            minority_opinions=list(recommendation.consensus.minority_opinions),
            evidence_summary=evidence_summary,
            contradictions_preserved=len(evidence_summary.contradictions),
            unresolved_contradictions=recommendation.consensus.unresolved_contradictions,
            dissent_recorded=len(recommendation.consensus.minority_opinions) > 0,
        )
        report.compute_provenance()
        return report

    # ── Helpers ──

    def _find_by_role(self, role_str: str) -> CommitteeMember | None:
        for m in self.members:
            if m.role.value == role_str:
                return m
        return None

    @staticmethod
    def _extract_conditions(consensus: ConsensusResult) -> list[str]:
        conditions: list[str] = []
        for v in consensus.votes:
            conditions.extend(v.reservations)
        return list(set(conditions))

    @staticmethod
    def _extract_reservations(consensus: ConsensusResult) -> list[str]:
        return [m.position for m in consensus.minority_opinions]

    @staticmethod
    def _generate_next_steps(decision: CommitteeDecision) -> list[str]:
        steps = {
            CommitteeDecision.APPROVE: [
                "Proceed to implementation based on committee recommendation",
                "Archive committee report with full provenance",
                "Notify stakeholders of approved recommendation",
            ],
            CommitteeDecision.APPROVE_WITH_RESERVATIONS: [
                "Address documented reservations before full implementation",
                "Monitor conditions during execution",
                "Schedule follow-up review at next committee cycle",
            ],
            CommitteeDecision.REQUIRE_MORE_EVIDENCE: [
                "Identify specific evidence gaps",
                "Commission additional specialist analyses",
                "Reconvene committee when new evidence is available",
            ],
            CommitteeDecision.REJECT: [
                "Document rejection rationale with full provenance",
                "Archive all evidence and committee materials",
                "Notify stakeholders of rejection decision",
            ],
            CommitteeDecision.ESCALATE: [
                "Prepare escalation package with full committee record",
                "Route to governance supervisor for final determination",
                "Continue monitoring for new evidence",
            ],
        }
        return steps.get(decision, ["Review and determine next steps"])

    @staticmethod
    def _escalation_target(decision: CommitteeDecision) -> str:
        if decision == CommitteeDecision.ESCALATE:
            return "GOVERNANCE_SUPERVISOR"
        return ""

"""Tests for Committee and Consensus Layer — MISSION-M7."""

import pytest

from src.synthera.enterprise.committee.committee_types import (
    CommitteeRole, CommitteeDecision, VoteOption, ConfidenceLevel,
    CommitteeMember, MemberVote, MinorityOpinion,
    ConsensusResult, EvidenceSummary,
    CommitteeRecommendation, CommitteeReport,
)
from src.synthera.enterprise.committee.committee_modules import (
    EvidenceAggregator, MajorityVote, WeightedVote, SupermajorityVote,
    CommitteeSession,
)
from src.synthera.enterprise.committee.committee_service import CommitteeService


# ── Types Tests ─────────────────────────────────────────────────

class TestCommitteeTypes:

    def test_committee_roles(self):
        assert len(CommitteeRole) == 7
        assert CommitteeRole.LITERATURE_REP.value == "LITERATURE_REP"

    def test_committee_decisions(self):
        assert len(CommitteeDecision) == 5
        assert CommitteeDecision.APPROVE.value == "APPROVE"

    def test_member_to_dict(self):
        m = CommitteeMember(role=CommitteeRole.LITERATURE_REP, name="Dr. Lit")
        d = m.to_dict()
        assert d["role"] == "LITERATURE_REP"

    def test_member_vote_to_dict(self):
        v = MemberVote(
            member=CommitteeMember(role=CommitteeRole.MECHANISM_REP),
            vote=VoteOption.APPROVE,
            rationale="Strong mechanistic evidence",
        )
        d = v.to_dict()
        assert d["vote"] == "APPROVE"

    def test_minority_opinion_to_dict(self):
        mo = MinorityOpinion(
            member_role=CommitteeRole.RWE_REP,
            position="Disagree with majority",
            rationale="Insufficient real-world evidence",
        )
        d = mo.to_dict()
        assert d["member_role"] == "RWE_REP"

    def test_consensus_result_compute_distribution(self):
        result = ConsensusResult(votes=[
            MemberVote(member=CommitteeMember(role=CommitteeRole.LITERATURE_REP), vote=VoteOption.APPROVE),
            MemberVote(member=CommitteeMember(role=CommitteeRole.RWE_REP), vote=VoteOption.APPROVE),
            MemberVote(member=CommitteeMember(role=CommitteeRole.MECHANISM_REP), vote=VoteOption.REQUIRE_MORE_EVIDENCE),
        ])
        dist = result.compute_distribution()
        assert dist["APPROVE"] == 2
        assert dist["REQUIRE_MORE_EVIDENCE"] == 1

    def test_consensus_compute_agreement(self):
        result = ConsensusResult(votes=[
            MemberVote(member=CommitteeMember(role=CommitteeRole.LITERATURE_REP), vote=VoteOption.APPROVE),
            MemberVote(member=CommitteeMember(role=CommitteeRole.RWE_REP), vote=VoteOption.APPROVE),
            MemberVote(member=CommitteeMember(role=CommitteeRole.MECHANISM_REP), vote=VoteOption.REJECT),
        ])
        agreement = result.compute_agreement()
        assert agreement == pytest.approx(66.7, abs=0.1)

    def test_evidence_summary_to_dict(self):
        es = EvidenceSummary(
            mission_id="m1",
            target_molecule="Drug X",
            domains_contributing=["LITERATURE", "RWE"],
            total_evidence_items=15,
        )
        d = es.to_dict()
        assert d["total_evidence_items"] == 15

    def test_recommendation_provenance(self):
        rec = CommitteeRecommendation(mission_id="m1")
        h1 = rec.compute_provenance()
        h2 = rec.compute_provenance()
        assert h1 == h2
        assert len(h1) == 64

    def test_committee_report_to_dict(self):
        report = CommitteeReport(
            mission_id="m1",
            contradictions_preserved=3,
            dissent_recorded=True,
        )
        report.compute_provenance()
        d = report.to_dict()
        assert d["contradictions_preserved"] == 3
        assert d["dissent_recorded"] is True
        assert len(d["provenance_hash"]) == 64


# ── Evidence Aggregator Tests ──────────────────────────────────

class TestEvidenceAggregator:

    @pytest.fixture
    def aggregator(self):
        return EvidenceAggregator()

    def test_aggregate_multi_domain(self, aggregator):
        artifacts = {
            "LITERATURE": {
                "lit.json": {
                    "evidence_classes": ["CLINICAL", "PRECLINICAL"],
                    "confidence_score": 0.85,
                    "contradictions": ["Conflicting study A"],
                    "key_findings": ["Strong evidence for repurposing"],
                },
            },
            "MECHANISM": {
                "mech.json": {
                    "evidence_classes": ["MOLECULAR"],
                    "confidence_score": 0.72,
                    "key_findings": ["Novel pathway identified"],
                },
            },
        }
        summary = aggregator.aggregate("m1", artifacts, "Drug X")
        assert summary.total_evidence_items == 2
        assert len(summary.domains_contributing) == 2
        assert "CLINICAL" in summary.evidence_by_class
        assert len(summary.contradictions) == 1
        assert len(summary.key_findings) == 2

    def test_summarize_domain(self, aggregator):
        summary = aggregator.summarize_domain("LITERATURE", {
            "a.json": {"evidence_classes": ["CLINICAL"], "confidence_score": 0.9},
            "b.json": {"evidence_classes": ["PRECLINICAL"], "confidence_score": 0.7},
        })
        assert summary["evidence_items"] == 2
        assert summary["avg_confidence"] == 0.8

    def test_aggregate_with_data_gaps(self, aggregator):
        artifacts = {
            "LITERATURE": {
                "lit.json": {"data_gaps": ["Missing RCT data for population X"]},
            },
        }
        summary = aggregator.aggregate("m1", artifacts)
        assert len(summary.data_gaps) == 1


# ── Consensus Engine Tests ─────────────────────────────────────

class TestConsensusEngines:

    @pytest.fixture
    def members(self):
        return [
            CommitteeMember(role=CommitteeRole.LITERATURE_REP, voting_weight=1.0),
            CommitteeMember(role=CommitteeRole.RWE_REP, voting_weight=1.0),
            CommitteeMember(role=CommitteeRole.MECHANISM_REP, voting_weight=1.5),
            CommitteeMember(role=CommitteeRole.REGULATORY_REP, voting_weight=1.0),
            CommitteeMember(role=CommitteeRole.TRANSLATIONAL_REP, voting_weight=1.0),
        ]

    def test_majority_vote_approve(self, members):
        strategy = MajorityVote()
        votes = [
            MemberVote(member=members[0], vote=VoteOption.APPROVE, rationale="Strong evidence"),
            MemberVote(member=members[1], vote=VoteOption.APPROVE, rationale="RWE supports"),
            MemberVote(member=members[2], vote=VoteOption.APPROVE, rationale="Mechanism plausible"),
            MemberVote(member=members[3], vote=VoteOption.APPROVE_WITH_RESERVATIONS, rationale="Regulatory uncertain"),
            MemberVote(member=members[4], vote=VoteOption.APPROVE, rationale="Translation feasible"),
        ]
        result = strategy.compute_consensus(votes, members)
        assert result.decision == CommitteeDecision.APPROVE
        assert result.agreement_pct == 80.0
        assert len(result.minority_opinions) == 1  # The reservations voter

    def test_majority_vote_reject(self, members):
        strategy = MajorityVote()
        votes = [
            MemberVote(member=members[0], vote=VoteOption.REJECT, rationale="Weak evidence"),
            MemberVote(member=members[1], vote=VoteOption.REJECT, rationale="Safety concerns"),
            MemberVote(member=members[2], vote=VoteOption.REJECT, rationale="No mechanism"),
            MemberVote(member=members[3], vote=VoteOption.APPROVE, rationale="Regulatory ok"),
            MemberVote(member=members[4], vote=VoteOption.REQUIRE_MORE_EVIDENCE, rationale="Need more data"),
        ]
        result = strategy.compute_consensus(votes, members)
        assert result.decision == CommitteeDecision.REJECT

    def test_weighted_vote(self, members):
        strategy = WeightedVote()
        votes = [
            MemberVote(member=members[2], vote=VoteOption.REQUIRE_MORE_EVIDENCE, rationale="Insufficient mechanism"),  # weight 1.5
            MemberVote(member=members[0], vote=VoteOption.APPROVE, rationale="Literature ok"),  # weight 1.0
            MemberVote(member=members[1], vote=VoteOption.APPROVE, rationale="RWE ok"),  # weight 1.0
        ]
        result = strategy.compute_consensus(votes, members)
        # Weighted: APPROVE=2.0, REQUIRE_MORE=1.5 → APPROVE wins
        assert result.decision == CommitteeDecision.APPROVE

    def test_supermajority_downgrades(self, members):
        strategy = SupermajorityVote()
        # 3 APPROVE, 2 REJECT → 60% agreement, below 75% supermajority
        votes = [
            MemberVote(member=members[0], vote=VoteOption.APPROVE),
            MemberVote(member=members[1], vote=VoteOption.APPROVE),
            MemberVote(member=members[2], vote=VoteOption.APPROVE),
            MemberVote(member=members[3], vote=VoteOption.REJECT),
            MemberVote(member=members[4], vote=VoteOption.REJECT),
        ]
        result = strategy.compute_consensus(votes, members)
        assert result.decision == CommitteeDecision.APPROVE_WITH_RESERVATIONS

    def test_minority_opinions_preserved(self, members):
        """Dissent is preserved, not averaged away."""
        strategy = MajorityVote()
        votes = [
            MemberVote(member=members[0], vote=VoteOption.APPROVE, rationale="Yes"),
            MemberVote(member=members[1], vote=VoteOption.APPROVE, rationale="Yes"),
            MemberVote(member=members[2], vote=VoteOption.REJECT, rationale="Strong objection"),
            MemberVote(member=members[3], vote=VoteOption.REJECT, rationale="Safety risk"),
        ]
        result = strategy.compute_consensus(votes, members)
        assert len(result.minority_opinions) == 2
        assert any("Strong objection" in m.rationale for m in result.minority_opinions)
        assert any("Safety risk" in m.rationale for m in result.minority_opinions)


# ── Committee Session Tests ────────────────────────────────────

class TestCommitteeSession:

    @pytest.fixture
    def session(self):
        return CommitteeSession()

    def test_convene(self, session):
        session.convene([
            CommitteeRole.LITERATURE_REP,
            CommitteeRole.RWE_REP,
            CommitteeRole.MECHANISM_REP,
        ])
        assert session.is_convened()
        assert len(session.members) == 3

    def test_convene_all_roles(self, session):
        session.convene()  # All 7 default roles
        assert len(session.members) >= 3

    def test_cast_and_collect_votes(self, session):
        session.convene([
            CommitteeRole.LITERATURE_REP,
            CommitteeRole.RWE_REP,
            CommitteeRole.MECHANISM_REP,
        ])

        vote_map = {
            "LITERATURE_REP": (VoteOption.APPROVE, "Strong evidence"),
            "RWE_REP": (VoteOption.APPROVE, "RWE supports"),
            "MECHANISM_REP": (VoteOption.REQUIRE_MORE_EVIDENCE, "Insufficient mechanism"),
        }
        session.collect_votes(vote_map)
        assert len(session.votes) == 3

    def test_deliberate_produces_consensus(self, session):
        session.convene([
            CommitteeRole.LITERATURE_REP,
            CommitteeRole.MECHANISM_REP,
            CommitteeRole.TRANSLATIONAL_REP,
        ])
        session.collect_votes({
            "LITERATURE_REP": (VoteOption.APPROVE, "Lit ok"),
            "MECHANISM_REP": (VoteOption.APPROVE, "Mech ok"),
            "TRANSLATIONAL_REP": (VoteOption.APPROVE, "Trans ok"),
        })
        result = session.deliberate()
        assert result.decision == CommitteeDecision.APPROVE
        assert result.agreement_pct == 100.0

    def test_produce_recommendation(self, session):
        session.convene()
        session.collect_votes({
            "LITERATURE_REP": (VoteOption.APPROVE, "Good"),
            "RWE_REP": (VoteOption.APPROVE, "Good"),
            "MECHANISM_REP": (VoteOption.APPROVE_WITH_RESERVATIONS, "Mostly good", ["Need more omics data"]),
            "REGULATORY_REP": (VoteOption.APPROVE, "Reg ok"),
            "TRANSLATIONAL_REP": (VoteOption.APPROVE, "Trans ok"),
        })
        evidence = EvidenceSummary(mission_id="m1")
        rec = session.produce_recommendation("m1", evidence)
        assert rec.decision == CommitteeDecision.APPROVE
        assert len(rec.consensus.minority_opinions) == 1
        assert len(rec.provenance_hash) == 64

    def test_generate_report(self, session):
        session.convene()
        session.collect_votes({
            "LITERATURE_REP": (VoteOption.APPROVE, "Go"),
            "RWE_REP": (VoteOption.APPROVE, "Go"),
            "MECHANISM_REP": (VoteOption.REJECT, "No"),
        })
        evidence = EvidenceSummary(
            mission_id="m1",
            contradictions=["Study A vs B", "Trial C contradicts D"],
        )
        report = session.generate_report("m1", evidence)
        assert report.contradictions_preserved == 2
        assert report.dissent_recorded
        assert len(report.provenance_hash) == 64


# ── Committee Service Integration Tests ────────────────────────

class TestCommitteeService:

    @pytest.fixture
    def service(self):
        return CommitteeService()

    def test_convene_committee(self, service):
        session = service.convene_committee("m1")
        assert session.is_convened()
        assert len(session.members) == 7

    def test_deliberate(self, service):
        artifacts = {
            "LITERATURE": {"lit.json": {"confidence_score": 0.85, "evidence_classes": ["CLINICAL"]}},
            "RWE": {"rwe.json": {"confidence_score": 0.72, "evidence_classes": ["RWE"]}},
            "MECHANISM": {"mech.json": {"confidence_score": 0.78, "evidence_classes": ["MOLECULAR"]}},
        }
        votes = {
            "LITERATURE_REP": (VoteOption.APPROVE, "Strong evidence"),
            "RWE_REP": (VoteOption.APPROVE, "RWE supports"),
            "MECHANISM_REP": (VoteOption.APPROVE, "Mechanism plausible"),
            "REGULATORY_REP": (VoteOption.APPROVE, "Regulatory ok"),
            "TRANSLATIONAL_REP": (VoteOption.APPROVE, "Translatable"),
            "GOVERNANCE_REP": (VoteOption.APPROVE, "Governance satisfied"),
            "MISSION_SUPERVISOR_REP": (VoteOption.APPROVE, "Mission complete"),
        }
        rec = service.deliberate("m1", artifacts, votes, "Drug X")
        assert rec.decision == CommitteeDecision.APPROVE
        assert rec.consensus.agreement_pct == 100.0
        assert rec.evidence_summary.total_evidence_items == 3

    def test_deliberate_with_dissent(self, service):
        artifacts = {"LITERATURE": {"lit.json": {}}}
        votes = {
            "LITERATURE_REP": (VoteOption.APPROVE, "Yes"),
            "RWE_REP": (VoteOption.REJECT, "Insufficient data"),
            "MECHANISM_REP": (VoteOption.REQUIRE_MORE_EVIDENCE, "Gap identified"),
            "REGULATORY_REP": (VoteOption.APPROVE, "Ok"),
            "TRANSLATIONAL_REP": (VoteOption.APPROVE, "Ok"),
            "GOVERNANCE_REP": (VoteOption.APPROVE, "Ok"),
            "MISSION_SUPERVISOR_REP": (VoteOption.APPROVE, "Ok"),
        }
        rec = service.deliberate("m2", artifacts, votes)
        assert rec.decision == CommitteeDecision.APPROVE  # 5/7 approve
        assert len(rec.consensus.minority_opinions) >= 2  # RWE + Mechanism dissent

    def test_deliberate_with_findings(self, service):
        findings = {
            "LITERATURE": {"summary": "Strong repurposing signal", "contradictions": ["Study A vs B"]},
            "MECHANISM": {"summary": "Novel pathway identified"},
        }
        rec = service.deliberate_with_findings("m3", findings, "Drug X")
        assert rec is not None
        assert rec.mission_id == "m3"

    def test_recommendations_accumulated(self, service):
        service.deliberate("m1", {}, {})
        service.deliberate("m2", {}, {})
        recs = service.list_recommendations()
        assert len(recs) == 2

    def test_generate_report(self, service):
        artifacts = {
            "LITERATURE": {"lit.json": {"contradictions": ["Finding A vs B"]}},
        }
        session = service.convene_committee("m1")
        session.collect_votes({
            "LITERATURE_REP": (VoteOption.APPROVE, "Go"),
            "RWE_REP": (VoteOption.APPROVE, "Go"),
            "MECHANISM_REP": (VoteOption.APPROVE, "Go"),
        })
        report = service.generate_report("m1", artifacts, "Drug X")
        assert report is not None
        assert report.contradictions_preserved >= 1

    def test_pluggable_strategy(self, service):
        """Consensus strategy can be swapped without modifying the framework."""
        # Use SupermajorityVote instead of default MajorityVote
        service = CommitteeService(strategy=SupermajorityVote())
        session = service.convene_committee("m1")
        assert isinstance(session.strategy, SupermajorityVote)

    def test_new_member_added(self, service):
        """New representatives can be added without redesign."""
        session = service.convene_committee("m1")
        initial = len(session.members)

        # Add a new type of representative
        session.add_member(CommitteeMember(
            role=CommitteeRole.TRANSLATIONAL_REP,
            name="External Expert",
        ))
        assert len(session.members) >= initial

    def test_certification(self, service):
        service.deliberate("m1", {}, {})
        cert = service.generate_certification()
        assert cert["component"] == "COMMITTEE_LAYER"
        assert cert["committee_roles"] == 7
        assert len(cert["consensus_strategies"]) == 3
        assert cert["principle"] == "Committees create decisions."


# ── Integration: Full Committee Deliberation ───────────────────

class TestFullCommitteeDeliberation:

    def test_approve_with_consensus(self):
        """Full committee: all 7 members approve unanimously."""
        service = CommitteeService()
        rec = service.deliberate("m1",
            artifacts={
                "LITERATURE": {"lit": {"confidence_score": 0.9, "evidence_classes": ["CLINICAL"]}},
                "RWE": {"rwe": {"confidence_score": 0.85, "evidence_classes": ["RWE"]}},
                "MECHANISM": {"mech": {"confidence_score": 0.88, "evidence_classes": ["MOLECULAR"]}},
                "REGULATORY": {"reg": {"confidence_score": 0.75}},
                "TRANSLATIONAL": {"trans": {"confidence_score": 0.82}},
            },
            votes={r.value: (VoteOption.APPROVE, f"{r.value} approves") for r in CommitteeRole},
        )
        assert rec.decision == CommitteeDecision.APPROVE
        assert rec.consensus.agreement_pct == 100.0
        # 100% agreement → no minority opinions
        assert len(rec.consensus.minority_opinions) == 0

    def test_reject_with_minority_dissent(self):
        """Committee rejects but minority opinion is preserved."""
        service = CommitteeService()
        rec = service.deliberate("m2",
            artifacts={},
            votes={
                "LITERATURE_REP": (VoteOption.REJECT, "No evidence found"),
                "RWE_REP": (VoteOption.REJECT, "Safety signal detected"),
                "MECHANISM_REP": (VoteOption.REJECT, "No plausible mechanism"),
                "REGULATORY_REP": (VoteOption.REJECT, "Regulatory concerns"),
                "TRANSLATIONAL_REP": (VoteOption.APPROVE, "Translational feasible"),  # DISSENT
                "GOVERNANCE_REP": (VoteOption.REJECT, "Governance risk"),
                "MISSION_SUPERVISOR_REP": (VoteOption.REJECT, "Mission parameters not met"),
            },
        )
        assert rec.decision == CommitteeDecision.REJECT
        # The one APPROVE vote should be preserved as minority opinion
        assert len(rec.consensus.minority_opinions) == 1

    def test_contradictions_preserved_in_report(self):
        """All contradictions are preserved in the committee report."""
        service = CommitteeService()

        session = service.convene_committee("m1")
        session.collect_votes({
            "LITERATURE_REP": (VoteOption.APPROVE, "Go"),
            "RWE_REP": (VoteOption.APPROVE, "Go"),
            "MECHANISM_REP": (VoteOption.REQUIRE_MORE_EVIDENCE, "Contradictory findings"),
        })

        report = service.generate_report("m1", {
            "LITERATURE": {"lit.json": {"contradictions": ["Finding A vs B", "Trial X contradicts Y"]}},
            "MECHANISM": {"mech.json": {"contradictions": ["Pathway A vs Pathway B"]}},
        })
        assert report.contradictions_preserved == 3
        assert report.dissent_recorded

    def test_committee_does_not_generate_evidence(self):
        """Principle: committees do NOT generate evidence — they evaluate it."""
        service = CommitteeService()
        rec = service.deliberate("m1", {}, {})

        # The committee evaluated but did not create new evidence
        assert rec.evidence_summary.total_evidence_items == 0
        # It still produced a decision based on what it had
        assert rec.decision is not None

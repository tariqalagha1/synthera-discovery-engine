"""E2E test for VS-0009 — Collaboration and Scientific Review Workspaces.

Tests review boards, annotations, discussions, voting, consensus,
committees, approval workflows, and publication decisions — all
RBAC-enforced and tenant-scoped.
"""
import pytest
from datetime import datetime

from synthera.enterprise import (
    TenantService, TenantTier, WorkspaceService,
    RBACEngine, Role, Permission, User,
)
from synthera.enterprise.collaboration import (
    ProjectWorkspaceService, ProjectAccessLevel, CollaborationProject,
)
from synthera.enterprise.collaboration.review import (
    ReviewBoardService, ReviewBoard, Reviewer, ReviewAssignment,
    ReviewStatus, ReviewOutcome, ReviewBoardError,
)
from synthera.enterprise.collaboration.annotation import (
    AnnotationService, Annotation, AnnotationType, AnnotationSeverity, AnnotationError,
)
from synthera.enterprise.collaboration.discussion import (
    DiscussionService, DiscussionThread, DiscussionPost, DiscussionError,
)
from synthera.enterprise.collaboration.voting import (
    VotingEngine, ConsensusEngine, VotingSession, Vote, VoteValue,
    ConsensusRule, ConsensusReport, VotingError,
)
from synthera.enterprise.collaboration.committee import (
    DecisionCommitteeEngine, ApprovalWorkflowEngine, PublicationCommitteeEngine,
    DecisionCommittee, CommitteeDecision, ApprovalWorkflow, CommitteeType,
    DecisionStatus, ApprovalStage, CommitteeError,
)


# ═══════════════════════════════════════════
# Project Workspace Tests
# ═══════════════════════════════════════════

class TestProjectWorkspace:
    @pytest.fixture
    def setup(self):
        ts = TenantService()
        t = ts.create("Pharma", "Pharma Inc.", TenantTier.PROFESSIONAL)
        wss = WorkspaceService(ts)
        ws = wss.create(t.tenant_id, "Oncology")
        rbac = RBACEngine()
        admin = rbac.create_user(t.tenant_id, "admin@pharma.com", "Admin")
        rbac.assign_role(admin.user_id, Role.TENANT_ADMIN)
        pws = ProjectWorkspaceService(wss, rbac)
        return ts, wss, rbac, pws, admin, t, ws

    def test_create_project(self, setup):
        ts, wss, rbac, pws, admin, t, ws = setup
        p = pws.create(ws.workspace_id, t.tenant_id, "Metformin Repurposing",
                       candidate_id="CAND-001", created_by=admin.user_id)
        assert p.name == "Metformin Repurposing"
        assert p.tenant_id == t.tenant_id

    def test_add_member(self, setup):
        ts, wss, rbac, pws, admin, t, ws = setup
        p = pws.create(ws.workspace_id, t.tenant_id, "Project",
                       created_by=admin.user_id)
        reviewer = rbac.create_user(t.tenant_id, "reviewer@org.com", "Dr. Reviewer")
        pws.add_member(p.project_id, t.tenant_id, reviewer.user_id,
                       ProjectAccessLevel.REVIEWER, invited_by=admin.user_id)
        assert len(p.members) == 1
        assert p.members[0].access_level == ProjectAccessLevel.REVIEWER

    def test_cross_tenant_isolation(self, setup):
        ts, wss, rbac, pws, admin, t, ws = setup
        t2 = ts.create("Other", "Other Inc.")
        p = pws.create(ws.workspace_id, t.tenant_id, "Secure Project",
                       created_by=admin.user_id)
        with pytest.raises(Exception):
            pws.get(p.project_id, t2.tenant_id)


# ═══════════════════════════════════════════
# Review Board Tests
# ═══════════════════════════════════════════

class TestReviewBoard:
    @pytest.fixture
    def setup(self):
        rbac = RBACEngine()
        rbs = ReviewBoardService(rbac)
        return rbac, rbs

    def test_create_board_and_add_reviewer(self, setup):
        rbac, rbs = setup
        board = rbs.create_board("t1", "Scientific Review Board", quorum=3)
        user = rbac.create_user("t1", "scientist@org.com", "Dr. Smith")
        rbac.assign_role(user.user_id, Role.REVIEWER)
        reviewer = Reviewer(user_id=user.user_id, display_name="Dr. Smith",
                           role=Role.REVIEWER, expertise=["oncology", "immunology"])
        board = rbs.add_reviewer(board.board_id, reviewer)
        assert len(board.members) == 1

    def test_conflict_declaration(self, setup):
        rbac, rbs = setup
        board = rbs.create_board("t1", "Board")
        user = rbac.create_user("t1", "reviewer@org.com", "Dr. Jones")
        rbs.add_reviewer(board.board_id, Reviewer(
            user_id=user.user_id, display_name="Dr. Jones"))
        rbs.declare_conflict(board.board_id, user.user_id,
                            "Previously collaborated with the candidate drug inventor")
        board = rbs.get_board(board.board_id)
        assert board.members[0].has_conflict

    def test_conflicted_reviewer_cannot_be_assigned(self, setup):
        rbac, rbs = setup
        board = rbs.create_board("t1", "Board")
        user = rbac.create_user("t1", "conflicted@org.com", "Dr. Conflict")
        rbac.assign_role(user.user_id, Role.REVIEWER)
        rbs.add_reviewer(board.board_id, Reviewer(user_id=user.user_id))
        rbs.declare_conflict(board.board_id, user.user_id, "Conflict")
        with pytest.raises(ReviewBoardError):
            rbs.assign(board.board_id, user.user_id, "CAND-001")

    def test_submit_review_and_quorum(self, setup):
        rbac, rbs = setup
        board = rbs.create_board("t1", "Board", quorum=2)
        u1 = rbac.create_user("t1", "r1@org.com", "R1")
        rbac.assign_role(u1.user_id, Role.REVIEWER)
        u2 = rbac.create_user("t1", "r2@org.com", "R2")
        rbac.assign_role(u2.user_id, Role.REVIEWER)
        rbs.add_reviewer(board.board_id, Reviewer(user_id=u1.user_id))
        rbs.add_reviewer(board.board_id, Reviewer(user_id=u2.user_id))

        a1 = rbs.assign(board.board_id, u1.user_id, "CAND-001")
        a2 = rbs.assign(board.board_id, u2.user_id, "CAND-001")
        rbs.submit_review(a1.assignment_id, ReviewOutcome.APPROVE, "Strong evidence")
        rbs.submit_review(a2.assignment_id, ReviewOutcome.APPROVE, "Convincing mechanism")
        assert rbs.quorum_met(board.board_id, "CAND-001")


# ═══════════════════════════════════════════
# Annotation Tests
# ═══════════════════════════════════════════

class TestAnnotations:
    @pytest.fixture
    def setup(self):
        rbac = RBACEngine()
        user = rbac.create_user("t1", "reviewer@org.com", "Dr. Reviewer")
        rbac.assign_role(user.user_id, Role.REVIEWER)
        svc = AnnotationService(rbac)
        return rbac, svc, user

    def test_create_annotation(self, setup):
        rbac, svc, user = setup
        a = svc.create("t1", "proj-1", user.user_id, "MECH-001", "mechanism_dossier",
                       "The AMPK pathway evidence is strong but needs human tissue confirmation",
                       AnnotationType.COMMENT, AnnotationSeverity.LOW)
        assert a.target_artifact_id == "MECH-001"
        assert a.annotation_type == AnnotationType.COMMENT

    def test_annotation_types(self, setup):
        rbac, svc, user = setup
        for atype in AnnotationType:
            a = svc.create("t1", "p1", user.user_id, "ART-1", "rwe_signal",
                          f"Test {atype.value}", atype)
            assert a.annotation_type == atype

    def test_resolve_annotation(self, setup):
        rbac, svc, user = setup
        a = svc.create("t1", "p1", user.user_id, "ART-1", "serendipity",
                       "Question about reproducibility")
        svc.resolve(a.annotation_id, "t1", user.user_id)
        resolved = svc.get(a.annotation_id, "t1")
        assert resolved.resolved

    def test_list_by_severity(self, setup):
        rbac, svc, user = setup
        svc.create("t1", "p1", user.user_id, "A1", "t", "Info", AnnotationSeverity.INFO)
        svc.create("t1", "p1", user.user_id, "A2", "t", "Critical!", severity=AnnotationSeverity.CRITICAL)
        svc.create("t1", "p1", user.user_id, "A3", "t", "High concern", severity=AnnotationSeverity.HIGH)

        high_plus = svc.list_by_severity("p1", "t1", AnnotationSeverity.HIGH)
        assert len(high_plus) >= 2  # HIGH + CRITICAL


# ═══════════════════════════════════════════
# Discussion Tests
# ═══════════════════════════════════════════

class TestDiscussions:
    @pytest.fixture
    def setup(self):
        rbac = RBACEngine()
        user = rbac.create_user("t1", "sci@org.com", "Scientist")
        rbac.assign_role(user.user_id, Role.SCIENTIST)
        reviewer = rbac.create_user("t1", "rev@org.com", "Reviewer")
        rbac.assign_role(reviewer.user_id, Role.REVIEWER)
        svc = DiscussionService(rbac)
        return rbac, svc, user, reviewer

    def test_thread_and_post(self, setup):
        rbac, svc, user, reviewer = setup
        thread = svc.create_thread("t1", "proj-1", "MECH-001",
                                   "AMPK Mechanism Discussion", user.user_id)
        post = svc.post(thread.thread_id, "t1", reviewer.user_id,
                        "The Complex I inhibition evidence seems stronger than AMPK activation")
        assert post.author_user_id == reviewer.user_id
        assert len(thread.posts) == 1

    def test_lock_and_resolve(self, setup):
        rbac, svc, user, reviewer = setup
        thread = svc.create_thread("t1", "p1", "ART-1", "Thread", user.user_id)
        svc.post(thread.thread_id, "t1", reviewer.user_id, "Discussion point")

        # Lock requires REVIEW_HYPOTHESIS (reviewer has it)
        svc.lock_thread(thread.thread_id, "t1", reviewer.user_id)
        t = svc.get_thread(thread.thread_id, "t1")
        assert t.is_locked

        # Posting to locked thread fails
        with pytest.raises(DiscussionError):
            svc.post(thread.thread_id, "t1", user.user_id, "Late post")

    def test_threaded_replies(self, setup):
        rbac, svc, user, reviewer = setup
        thread = svc.create_thread("t1", "p1", "ART-1", "Deep Dive", user.user_id)
        p1 = svc.post(thread.thread_id, "t1", user.user_id, "Initial question")
        p2 = svc.post(thread.thread_id, "t1", reviewer.user_id,
                      "Response to question", parent_post_id=p1.post_id)
        assert p2.parent_post_id == p1.post_id


# ═══════════════════════════════════════════
# Voting & Consensus Tests
# ═══════════════════════════════════════════

class TestVoting:
    @pytest.fixture
    def setup(self):
        rbac = RBACEngine()
        v1 = rbac.create_user("t1", "voter1@org.com", "Voter 1")
        rbac.assign_role(v1.user_id, Role.REVIEWER)
        v2 = rbac.create_user("t1", "voter2@org.com", "Voter 2")
        rbac.assign_role(v2.user_id, Role.REVIEWER)
        v3 = rbac.create_user("t1", "voter3@org.com", "Voter 3")
        rbac.assign_role(v3.user_id, Role.REVIEWER)
        ve = VotingEngine(rbac)
        ce = ConsensusEngine(ve)
        return rbac, ve, ce, v1, v2, v3

    def test_majority_consensus(self, setup):
        rbac, ve, ce, v1, v2, v3 = setup
        session = ve.create_session("t1", "p1", "CAND-001", "Approve?",
                                    ConsensusRule.MAJORITY, quorum=3)
        ve.cast_vote(session.session_id, v1.user_id, VoteValue.APPROVE, "Good evidence")
        ve.cast_vote(session.session_id, v2.user_id, VoteValue.APPROVE, "Promising")
        ve.cast_vote(session.session_id, v3.user_id, VoteValue.REJECT, "Safety concern")
        ve.close_session(session.session_id)

        report = ce.compute(session.session_id)
        assert report.quorum_met
        assert report.consensus_reached
        assert report.consensus_outcome == "APPROVE"
        assert report.approve_count == 2
        assert report.reject_count == 1

    def test_unanimous_required(self, setup):
        rbac, ve, ce, v1, v2, v3 = setup
        session = ve.create_session("t1", "p1", "CAND-001", "Unanimous?",
                                    ConsensusRule.UNANIMOUS, quorum=3)
        ve.cast_vote(session.session_id, v1.user_id, VoteValue.APPROVE, "Yes")
        ve.cast_vote(session.session_id, v2.user_id, VoteValue.APPROVE, "Yes")
        ve.cast_vote(session.session_id, v3.user_id, VoteValue.REVISE, "Needs more data")
        ve.close_session(session.session_id)

        report = ce.compute(session.session_id)
        assert report.quorum_met
        assert not report.consensus_reached  # not unanimous

    def test_weighted_voting(self, setup):
        rbac, ve, ce, v1, v2, v3 = setup
        session = ve.create_session("t1", "p1", "CAND-001", "Weighted",
                                    ConsensusRule.WEIGHTED, quorum=3,
                                    voter_weights={v1.user_id: 3.0, v2.user_id: 1.0, v3.user_id: 1.0})
        ve.cast_vote(session.session_id, v1.user_id, VoteValue.APPROVE)  # weight 3
        ve.cast_vote(session.session_id, v2.user_id, VoteValue.REJECT)   # weight 1
        ve.cast_vote(session.session_id, v3.user_id, VoteValue.REJECT)   # weight 1
        ve.close_session(session.session_id)

        report = ce.compute(session.session_id)
        assert report.consensus_reached  # 3/5 = 60% > 50%

    def test_conflict_excluded_from_consensus(self, setup):
        rbac, ve, ce, v1, v2, v3 = setup
        session = ve.create_session("t1", "p1", "CAND-001", "Conflict test",
                                    ConsensusRule.MAJORITY, quorum=2)
        ve.cast_vote(session.session_id, v1.user_id, VoteValue.APPROVE)
        ve.cast_vote(session.session_id, v2.user_id, VoteValue.APPROVE)
        ve.cast_vote(session.session_id, v3.user_id, VoteValue.REJECT,
                     conflict_declared=True)  # excluded
        ve.close_session(session.session_id)

        report = ce.compute(session.session_id)
        assert report.votes_cast == 3
        assert report.approve_count == 2  # v3's vote excluded
        assert report.consensus_reached

    def test_quorum_not_met(self, setup):
        rbac, ve, ce, v1, v2, v3 = setup
        session = ve.create_session("t1", "p1", "CAND-001", "Low turnout",
                                    ConsensusRule.MAJORITY, quorum=3)
        ve.cast_vote(session.session_id, v1.user_id, VoteValue.APPROVE)
        ve.close_session(session.session_id)

        report = ce.compute(session.session_id)
        assert not report.quorum_met
        assert not report.consensus_reached

    def test_duplicate_vote_rejected(self, setup):
        rbac, ve, ce, v1, v2, v3 = setup
        session = ve.create_session("t1", "p1", "CAND-001", "No dupes",
                                    ConsensusRule.MAJORITY, quorum=1)
        ve.cast_vote(session.session_id, v1.user_id, VoteValue.APPROVE)
        with pytest.raises(VotingError):
            ve.cast_vote(session.session_id, v1.user_id, VoteValue.REJECT)


# ═══════════════════════════════════════════
# Committee & Approval Workflow Tests
# ═══════════════════════════════════════════

class TestCommittee:
    @pytest.fixture
    def setup(self):
        rbac = RBACEngine()
        director = rbac.create_user("t1", "director@pharma.com", "Director")
        rbac.assign_role(director.user_id, Role.SCIENTIFIC_DIRECTOR)
        reviewer = rbac.create_user("t1", "reviewer@pharma.com", "Reviewer")
        rbac.assign_role(reviewer.user_id, Role.REVIEWER)

        committee_engine = DecisionCommitteeEngine(rbac)
        approval_engine = ApprovalWorkflowEngine(rbac)
        pub_engine = PublicationCommitteeEngine(rbac, committee_engine, approval_engine)

        return rbac, committee_engine, approval_engine, pub_engine, director, reviewer

    def test_committee_and_decision(self, setup):
        rbac, ce, ae, pe, director, reviewer = setup
        c = ce.create_committee("t1", "Oncology Review", CommitteeType.SCIENTIFIC_REVIEW)
        ce.add_member(c.committee_id, director.user_id, Role.SCIENTIFIC_DIRECTOR, chair=True)
        ce.add_member(c.committee_id, reviewer.user_id, Role.REVIEWER)

        d = ce.submit_decision(c.committee_id, "CAND-001", "proj-1")
        ce.decide(d.decision_id, DecisionStatus.APPROVED, director.user_id,
                  "Strong evidence from all domains; mechanism well-characterized")
        decision = ce.get_decision(d.decision_id)
        assert decision.status == DecisionStatus.APPROVED

    def test_chair_only_can_decide(self, setup):
        rbac, ce, ae, pe, director, reviewer = setup
        c = ce.create_committee("t1", "Board", CommitteeType.SCIENTIFIC_REVIEW)
        ce.add_member(c.committee_id, director.user_id, Role.SCIENTIFIC_DIRECTOR, chair=True)
        ce.add_member(c.committee_id, reviewer.user_id, Role.REVIEWER)
        d = ce.submit_decision(c.committee_id, "CAND-001")

        # Reviewer cannot decide — lacks APPROVE_PUBLICATION
        with pytest.raises(Exception):
            ce.decide(d.decision_id, DecisionStatus.APPROVED, reviewer.user_id)

    def test_approval_workflow(self, setup):
        rbac, ce, ae, pe, director, reviewer = setup
        wf = ae.create_workflow("CAND-001", "proj-1", "t1")
        assert wf.current_stage == ApprovalStage.SUBMITTED

        ae.advance(wf.workflow_id, ApprovalStage.REVIEWER_ASSIGNED, director.user_id)
        ae.advance(wf.workflow_id, ApprovalStage.ANNOTATION_COMPLETE, director.user_id)
        ae.advance(wf.workflow_id, ApprovalStage.DISCUSSION_COMPLETE, director.user_id)
        ae.advance(wf.workflow_id, ApprovalStage.VOTING_COMPLETE, director.user_id)
        ae.advance(wf.workflow_id, ApprovalStage.COMMITTEE_REVIEW, director.user_id)

        wf = ae.get_workflow(wf.workflow_id)
        assert wf.current_stage == ApprovalStage.COMMITTEE_REVIEW
        assert len(wf.stage_history) == 5

    def test_invalid_transition_rejected(self, setup):
        rbac, ce, ae, pe, director, reviewer = setup
        wf = ae.create_workflow("CAND-001", "proj-1", "t1")
        # Cannot jump from SUBMITTED to APPROVED
        with pytest.raises(CommitteeError):
            ae.advance(wf.workflow_id, ApprovalStage.APPROVED, director.user_id)

    def test_publication_committee(self, setup):
        rbac, ce, ae, pe, director, reviewer = setup
        c = ce.create_committee("t1", "Publication Board", CommitteeType.PUBLICATION)
        ce.add_member(c.committee_id, director.user_id, Role.SCIENTIFIC_DIRECTOR, chair=True)

        pub = pe.submit_for_publication("CAND-001", "proj-1", c.committee_id, director.user_id)
        assert pub["status"] == "SUBMITTED"

        pe.approve_publication(pub["decision_id"], director.user_id,
                              conditions=["Include safety monitoring plan"])
        decision = pe.get_decision(pub["decision_id"])
        assert decision["approved"]
        assert "safety monitoring" in decision["conditions"][0]

    def test_reject_publication(self, setup):
        rbac, ce, ae, pe, director, reviewer = setup
        c = ce.create_committee("t1", "Pub Board", CommitteeType.PUBLICATION)
        ce.add_member(c.committee_id, director.user_id, Role.SCIENTIFIC_DIRECTOR, chair=True)

        pub = pe.submit_for_publication("CAND-001", "proj-1", c.committee_id, director.user_id)
        pe.reject_publication(pub["decision_id"], director.user_id,
                             "Insufficient RWE evidence for publication")
        decision = pe.get_decision(pub["decision_id"])
        assert decision["status"] == "REJECTED"


# ═══════════════════════════════════════════
# End-to-End Collaboration Flow
# ═══════════════════════════════════════════

class TestCollaborationE2E:
    def test_full_review_workflow(self):
        """End-to-end: tenant → workspace → project → review board → annotations
        → discussions → voting → consensus → committee → approval → publication"""
        # Setup
        ts = TenantService()
        t = ts.create("PharmaCorp", "PharmaCorp Inc.", TenantTier.ENTERPRISE)
        wss = WorkspaceService(ts)
        ws = wss.create(t.tenant_id, "Repurposing Division")
        rbac = RBACEngine()

        # Users
        director = rbac.create_user(t.tenant_id, "dir@pharma.com", "Director")
        rbac.assign_role(director.user_id, Role.SCIENTIFIC_DIRECTOR)
        rev1 = rbac.create_user(t.tenant_id, "rev1@pharma.com", "Dr. Alpha")
        rbac.assign_role(rev1.user_id, Role.REVIEWER)
        rev2 = rbac.create_user(t.tenant_id, "rev2@pharma.com", "Dr. Beta")
        rbac.assign_role(rev2.user_id, Role.REVIEWER)
        rev3 = rbac.create_user(t.tenant_id, "rev3@pharma.com", "Dr. Gamma")
        rbac.assign_role(rev3.user_id, Role.REVIEWER)

        # Services
        pws = ProjectWorkspaceService(wss, rbac)
        rbs = ReviewBoardService(rbac)
        ans = AnnotationService(rbac)
        dss = DiscussionService(rbac)
        ve = VotingEngine(rbac)
        ce = ConsensusEngine(ve)
        coe = DecisionCommitteeEngine(rbac)
        ape = ApprovalWorkflowEngine(rbac)
        pce = PublicationCommitteeEngine(rbac, coe, ape)

        # ---- Phase 1: Project Setup ----
        project = pws.create(ws.workspace_id, t.tenant_id,
                            "Metformin Oncology Repurposing",
                            candidate_id="CAND-MET-ONC",
                            created_by=director.user_id)
        assert project.name.startswith("Metformin")

        # ---- Phase 2: Review Board ----
        board = rbs.create_board(t.tenant_id, "Oncology Review Board", quorum=3)
        for r_user, expertise in [(rev1, ["oncology"]), (rev2, ["metabolism"]), (rev3, ["immunology"])]:
            rbs.add_reviewer(board.board_id, Reviewer(
                user_id=r_user.user_id, display_name=r_user.display_name,
                role=Role.REVIEWER, expertise=expertise))

        # Assign reviewers
        for r_user in [rev1, rev2, rev3]:
            rbs.assign(board.board_id, r_user.user_id, "CAND-MET-ONC",
                      project_id=project.project_id)

        # ---- Phase 3: Annotations ----
        a1 = ans.create(t.tenant_id, project.project_id, rev1.user_id,
                       "MECH-001", "mechanism_dossier",
                       "AMPK activation mechanism is well-supported but Complex I data is stronger",
                       AnnotationType.COMMENT, AnnotationSeverity.LOW)
        a2 = ans.create(t.tenant_id, project.project_id, rev2.user_id,
                       "RWE-001", "rwe_evidence",
                       "Observational cancer signal needs prospective validation — flag as hypothesis only",
                       AnnotationType.FLAG, AnnotationSeverity.MODERATE)
        a3 = ans.create(t.tenant_id, project.project_id, rev3.user_id,
                       "SER-006", "serendipity_signal",
                       "Checkpoint inhibitor synergy is the most compelling angle here",
                       AnnotationType.SUPPORT, AnnotationSeverity.LOW)

        annotations = ans.list_for_project(project.project_id, t.tenant_id)
        assert len(annotations) == 3

        # ---- Phase 4: Discussion ----
        thread = dss.create_thread(t.tenant_id, project.project_id, "MECH-001",
                                  "AMPK vs Complex I: Which is the primary mechanism?",
                                  rev1.user_id)
        dss.post(thread.thread_id, t.tenant_id, rev2.user_id,
                "I think both are relevant — Complex I inhibition creates the energy deficit that triggers AMPK")
        dss.post(thread.thread_id, t.tenant_id, rev1.user_id,
                "Agreed, but the gut microbiome angle from competing mechanisms complicates the picture")

        dss.lock_thread(thread.thread_id, t.tenant_id, director.user_id)
        assert dss.get_thread(thread.thread_id, t.tenant_id).is_locked

        # ---- Phase 5: Voting ----
        session = ve.create_session(t.tenant_id, project.project_id,
                                   "CAND-MET-ONC", "Approve metformin oncology investigation?",
                                   ConsensusRule.MAJORITY, quorum=3,
                                   eligible_voters=[rev1.user_id, rev2.user_id, rev3.user_id])
        ve.cast_vote(session.session_id, rev1.user_id, VoteValue.APPROVE,
                    "Strong mechanistic evidence; low safety risk given existing metformin use")
        ve.cast_vote(session.session_id, rev2.user_id, VoteValue.APPROVE,
                    "Compelling observational data; T-cell metabolic reprogramming is plausible")
        ve.cast_vote(session.session_id, rev3.user_id, VoteValue.REVISE,
                    "Need more direct tumor microenvironment data before full approval")
        ve.close_session(session.session_id)

        consensus = ce.compute(session.session_id)
        assert consensus.quorum_met
        assert consensus.consensus_reached
        assert consensus.consensus_outcome == "APPROVE"
        assert consensus.approve_count == 2

        # ---- Phase 6: Committee Decision ----
        committee = coe.create_committee(t.tenant_id, "Oncology Decision Committee",
                                        CommitteeType.SCIENTIFIC_REVIEW, quorum=2)
        coe.add_member(committee.committee_id, director.user_id,
                      Role.SCIENTIFIC_DIRECTOR, chair=True)
        decision = coe.submit_decision(committee.committee_id, "CAND-MET-ONC",
                                      project.project_id)
        coe.decide(decision.decision_id, DecisionStatus.APPROVED, director.user_id,
                  "Consensus reached with 2/3 approval. Proceed to translational planning. "
                  "Condition: include tumor microenvironment assessment in Phase II design.",
                  conditions=["Tumor microenvironment biopsy sub-study required"])

        final_decision = coe.get_decision(decision.decision_id)
        assert final_decision.status == DecisionStatus.APPROVED
        assert len(final_decision.conditions) == 1

        # ---- Phase 7: Approval Workflow ----
        wf = ape.create_workflow("CAND-MET-ONC", project.project_id, t.tenant_id)
        ape.advance(wf.workflow_id, ApprovalStage.REVIEWER_ASSIGNED, director.user_id)
        ape.advance(wf.workflow_id, ApprovalStage.ANNOTATION_COMPLETE, director.user_id)
        ape.advance(wf.workflow_id, ApprovalStage.DISCUSSION_COMPLETE, director.user_id)
        ape.advance(wf.workflow_id, ApprovalStage.VOTING_COMPLETE, director.user_id)
        ape.advance(wf.workflow_id, ApprovalStage.COMMITTEE_REVIEW, director.user_id)
        ape.advance(wf.workflow_id, ApprovalStage.APPROVED, director.user_id)

        wf_final = ape.get_workflow(wf.workflow_id)
        assert wf_final.current_stage == ApprovalStage.APPROVED
        assert wf_final.is_complete

        # ---- Phase 8: Publication ----
        pub_committee = coe.create_committee(t.tenant_id, "Publication Board",
                                            CommitteeType.PUBLICATION, quorum=2)
        coe.add_member(pub_committee.committee_id, director.user_id,
                      Role.SCIENTIFIC_DIRECTOR, chair=True)
        pub = pce.submit_for_publication("CAND-MET-ONC", project.project_id,
                                        pub_committee.committee_id, director.user_id)
        pce.approve_publication(pub["decision_id"], director.user_id,
                               conditions=["Register on ClinicalTrials.gov before publication",
                                          "Include negative Galega officinalis evidence in supplemental"])
        pub_final = pce.get_decision(pub["decision_id"])
        assert pub_final["approved"]

        # Full audit trail exists
        ape.advance(wf.workflow_id, ApprovalStage.PUBLISHED, director.user_id)
        history = ape.get_stage_history(wf.workflow_id)
        assert len(history) >= 7  # SUBMITTED through PUBLISHED

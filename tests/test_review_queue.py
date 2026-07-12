"""Tests for Scientific Review Queue and SLA Engine — MISSION-P0-002."""
import json
import time
import pytest

from src.synthera.enterprise.review_queue.review_queue_service import (
    ReviewQueueService, ReviewItem, ReviewState, ReviewPriority,
)
from src.synthera.enterprise.review_queue.reviewer_assignment_engine import (
    ReviewerAssignmentEngine, Reviewer,
)
from src.synthera.enterprise.review_queue.sla_engine import SLAEngine, SLATarget
from src.synthera.enterprise.review_queue.escalation_service import (
    EscalationService, EscalationLevel,
)
from src.synthera.enterprise.review_queue.reminder_service import ReminderService


# ── Fixtures ───────────────────────────────────────────────────

@pytest.fixture
def queue():
    return ReviewQueueService(tenant_id="test_tenant")

@pytest.fixture
def assigner():
    return ReviewerAssignmentEngine(tenant_id="test_tenant")

@pytest.fixture
def sla():
    return SLAEngine()

@pytest.fixture
def escalation():
    return EscalationService(tenant_id="test_tenant")

@pytest.fixture
def reminders():
    return ReminderService()


# ── ReviewQueueService Tests ───────────────────────────────────

class TestReviewQueueService:

    def test_requires_tenant_id(self):
        with pytest.raises(ValueError, match="tenant_id"):
            ReviewQueueService(tenant_id="")

    def test_enqueue(self, queue):
        item = queue.enqueue("CAND-001", "DOS-001", title="Review metformin for T2D")
        assert item.state == ReviewState.NEW
        assert item.priority == ReviewPriority.NORMAL
        assert item.sla_target is not None
        assert item.tenant_id == "test_tenant"

    def test_enqueue_with_priority(self, queue):
        item = queue.enqueue("CAND-002", "DOS-002", priority=ReviewPriority.CRITICAL)
        assert item.priority == ReviewPriority.CRITICAL
        target = item.sla_target
        assert target["completion_hours"] == 72

    def test_assign(self, queue):
        queue._assigner.register_reviewer("rev-001", "Dr. Smith")
        item = queue.enqueue("CAND-001", "DOS-001")
        updated = queue.assign(item.item_id, "rev-001")
        assert updated.state == ReviewState.ASSIGNED
        assert updated.assigned_reviewer == "rev-001"

    def test_start_review(self, queue):
        queue._assigner.register_reviewer("rev-001")
        item = queue.enqueue("CAND-001", "DOS-001")
        queue.assign(item.item_id, "rev-001")
        updated = queue.start_review(item.item_id)
        assert updated.state == ReviewState.IN_REVIEW

    def test_request_input(self, queue):
        queue._assigner.register_reviewer("rev-001")
        item = queue.enqueue("CAND-001", "DOS-001")
        queue.assign(item.item_id, "rev-001")
        queue.start_review(item.item_id)
        updated = queue.request_input(item.item_id, reason="Need PK data")
        assert updated.state == ReviewState.WAITING_FOR_INPUT

    def test_escalate(self, queue):
        queue._assigner.register_reviewer("rev-001")
        item = queue.enqueue("CAND-001", "DOS-001", priority=ReviewPriority.HIGH)
        queue.assign(item.item_id, "rev-001")
        queue.start_review(item.item_id)
        updated = queue.escalate(item.item_id, reason="SLA warning")
        assert updated.state == ReviewState.ESCALATED
        assert updated.escalation_level > 0

    def test_complete(self, queue):
        queue._assigner.register_reviewer("rev-001")
        item = queue.enqueue("CAND-001", "DOS-001")
        queue.assign(item.item_id, "rev-001")
        queue.start_review(item.item_id)
        updated = queue.complete(item.item_id, verdict="WORTH_INVESTIGATING")
        assert updated.state == ReviewState.COMPLETED
        assert updated.completed_at is not None

    def test_reject(self, queue):
        item = queue.enqueue("CAND-001", "DOS-001")
        updated = queue.reject(item.item_id, reason="Duplicate candidate")
        assert updated.state == ReviewState.REJECTED

    def test_invalid_transition_blocked(self, queue):
        item = queue.enqueue("CAND-001", "DOS-001")
        with pytest.raises(ValueError, match="Invalid state transition"):
            queue.complete(item.item_id)  # Cannot complete from NEW

    def test_queue_ordering(self, queue):
        i1 = queue.enqueue("CAND-001", "DOS-001", priority=ReviewPriority.LOW)
        i2 = queue.enqueue("CAND-002", "DOS-002", priority=ReviewPriority.CRITICAL)
        i3 = queue.enqueue("CAND-003", "DOS-003", priority=ReviewPriority.HIGH)

        active = queue.get_active_queue()
        assert active[0].item_id == i2.item_id  # CRITICAL first
        assert active[1].item_id == i3.item_id  # HIGH second
        assert active[2].item_id == i1.item_id  # LOW last

    def test_queue_by_state(self, queue):
        queue.enqueue("CAND-001", "DOS-001")
        queue.enqueue("CAND-002", "DOS-002")

        new_items = queue.get_queue(state_filter=[ReviewState.NEW])
        assert len(new_items) == 2

    def test_get_reviewer_queue(self, queue):
        queue._assigner.register_reviewer("rev-001")
        queue._assigner.register_reviewer("rev-002")

        item1 = queue.enqueue("CAND-001", "DOS-001")
        item2 = queue.enqueue("CAND-002", "DOS-002")
        queue.assign(item1.item_id, "rev-001")
        queue.assign(item2.item_id, "rev-002")

        rev1_queue = queue.get_reviewer_queue("rev-001")
        assert len(rev1_queue) == 1
        assert rev1_queue[0].item_id == item1.item_id

    def test_check_sla(self, queue):
        queue.enqueue("CAND-001", "DOS-001", priority=ReviewPriority.CRITICAL)
        result = queue.check_sla()
        assert result["tenant_id"] == "test_tenant"
        assert "total_active" in result
        assert "sla_compliance_pct" in result

    def test_get_analytics(self, queue):
        queue.enqueue("CAND-001", "DOS-001", priority=ReviewPriority.HIGH)
        queue.enqueue("CAND-002", "DOS-002", priority=ReviewPriority.NORMAL)

        analytics = queue.get_analytics()
        assert analytics["queue_summary"]["active"] == 2
        assert "by_state" in analytics
        assert "by_priority" in analytics
        assert "sla" in analytics
        assert "reviewers" in analytics

    def test_audit_log(self, queue):
        queue.enqueue("CAND-001", "DOS-001")
        log = queue.get_audit_log()
        assert len(log) >= 1
        assert log[0]["action"] == "ENQUEUED"

    def test_tenant_isolation(self, queue):
        item = queue.enqueue("CAND-001", "DOS-001")
        # Simulate cross-tenant access
        item.tenant_id = "other_tenant"
        with pytest.raises(ValueError, match="Tenant isolation"):
            queue._get(item.item_id)


# ── ReviewerAssignmentEngine Tests ─────────────────────────────

class TestReviewerAssignmentEngine:

    def test_register_reviewer(self, assigner):
        r = assigner.register_reviewer("rev-001", "Dr. Alice", role="lead")
        assert r.reviewer_id == "rev-001"
        assert r.current_load == 0

    def test_assign(self, assigner):
        assigner.register_reviewer("rev-001")
        reviewer = assigner.assign("ITEM-001", "rev-001", ReviewPriority.NORMAL)
        assert reviewer.current_load == 1

    def test_assign_at_capacity(self, assigner):
        r = assigner.register_reviewer("rev-001", max_concurrent=2)
        assigner.assign("ITEM-001", "rev-001", ReviewPriority.NORMAL)
        assigner.assign("ITEM-002", "rev-001", ReviewPriority.NORMAL)
        with pytest.raises(ValueError, match="max capacity"):
            assigner.assign("ITEM-003", "rev-001", ReviewPriority.NORMAL)

    def test_auto_assign(self, assigner):
        assigner.register_reviewer("rev-001", max_concurrent=3)
        assigner.register_reviewer("rev-002", max_concurrent=3)

        # Assign one to rev-001 first
        assigner.assign("ITEM-001", "rev-001", ReviewPriority.NORMAL)

        # Auto-assign should go to rev-002 (least loaded)
        assigned = assigner.auto_assign("ITEM-002", ReviewPriority.NORMAL)
        assert assigned == "rev-002"

    def test_release(self, assigner):
        assigner.register_reviewer("rev-001")
        assigner.assign("ITEM-001", "rev-001", ReviewPriority.NORMAL)
        assigner.release("rev-001", "ITEM-001")

        reviewer = assigner.get_reviewer("rev-001")
        assert reviewer.current_load == 0
        assert reviewer.completed_items == 1

    def test_workload_summary(self, assigner):
        assigner.register_reviewer("rev-001", max_concurrent=3)
        assigner.register_reviewer("rev-002", max_concurrent=5)
        assigner.assign("ITEM-001", "rev-001", ReviewPriority.NORMAL)
        assigner.assign("ITEM-002", "rev-001", ReviewPriority.NORMAL)

        summary = assigner.get_workload_summary()
        assert summary["total_reviewers"] == 2
        assert summary["total_active_items"] == 2
        assert summary["total_capacity"] == 8

    def test_availability(self, assigner):
        assigner.register_reviewer("rev-001")
        assigner.set_availability("rev-001", False)
        r = assigner.get_reviewer("rev-001")
        assert not r.is_available


# ── SLAEngine Tests ────────────────────────────────────────────

class TestSLAEngine:

    def test_get_targets(self, sla):
        critical = sla.get_target(ReviewPriority.CRITICAL)
        assert critical.response_hours == 24
        assert critical.completion_hours == 72

        normal = sla.get_target(ReviewPriority.NORMAL)
        assert normal.completion_hours == 168

        low = sla.get_target(ReviewPriority.LOW)
        assert low.completion_hours == 336

    def test_compute_deadline(self, sla):
        deadline = sla.compute_deadline(ReviewPriority.HIGH, "2026-01-01T00:00:00+00:00")
        assert "response_deadline" in deadline
        assert "completion_deadline" in deadline
        assert "warning_deadline" in deadline

    def test_get_status_ok(self, sla):
        status = sla.get_status(ReviewPriority.NORMAL, 24)
        assert status["status"] == "OK"

    def test_get_status_warning(self, sla):
        # NORMAL warning at 75% of 168h = 126h
        status = sla.get_status(ReviewPriority.NORMAL, 140)
        assert status["status"] == "WARNING"

    def test_get_status_breached(self, sla):
        status = sla.get_status(ReviewPriority.NORMAL, 200)
        assert status["status"] == "BREACHED"

    def test_get_all_targets(self, sla):
        targets = sla.get_all_targets()
        assert len(targets) == 4
        priorities = {t["priority"] for t in targets}
        assert priorities == {"CRITICAL", "HIGH", "NORMAL", "LOW"}


# ── EscalationService Tests ────────────────────────────────────

class TestEscalationService:

    def test_escalate_levels(self, escalation):
        level = escalation.escalate("ITEM-001", 0, ReviewPriority.HIGH, 100)
        assert level == EscalationLevel.REVIEW_LEAD

        level = escalation.escalate("ITEM-001", 1, ReviewPriority.HIGH, 150)
        assert level == EscalationLevel.SCIENTIFIC_DIRECTOR

        level = escalation.escalate("ITEM-001", 2, ReviewPriority.HIGH, 200)
        assert level == EscalationLevel.TENANT_ADMIN

    def test_max_level(self, escalation):
        level = escalation.escalate("ITEM-001", 3, ReviewPriority.HIGH, 500)
        assert level == EscalationLevel.MAX

    def test_should_escalate_breach(self, escalation):
        should, reason = escalation.should_escalate(0, "BREACHED")
        assert should is True
        assert "SLA breached" in reason

    def test_should_escalate_warning(self, escalation):
        should, reason = escalation.should_escalate(0, "WARNING")
        assert should is True
        assert "warning" in reason

    def test_should_not_escalate_ok(self, escalation):
        should, _ = escalation.should_escalate(0, "OK")
        assert should is False

    def test_history(self, escalation):
        escalation.escalate("ITEM-001", 0, ReviewPriority.NORMAL, 100)
        escalation.escalate("ITEM-001", 1, ReviewPriority.NORMAL, 150)

        history = escalation.get_escalation_history("ITEM-001")
        assert len(history) == 2

    def test_acknowledge(self, escalation):
        escalation.escalate("ITEM-001", 0, ReviewPriority.HIGH, 100)
        escalation.acknowledge("ITEM-001")

        events = escalation.get_all_events()
        assert events[0]["acknowledged"] is True


# ── ReminderService Tests ──────────────────────────────────────

class TestReminderService:

    def test_should_remind_first_time(self, reminders):
        should, msg = reminders.should_remind("ITEM-001", ReviewPriority.CRITICAL, 10)
        assert should is True

    def test_should_not_remind_too_early(self, reminders):
        # NORMAL interval is 48h, age is 10h — too early
        should, _ = reminders.should_remind("ITEM-001", ReviewPriority.NORMAL, 10)
        assert should is False

    def test_max_reminders(self, reminders):
        # Force-send 5 reminders to test max count per item
        for i in range(5):
            age = 50 + i * 50
            reminders.send_reminder("ITEM-MAX", "rev-001", ReviewPriority.NORMAL, age, force=True)

        # Verify 5 reminders sent
        assert reminders.get_reminder_count("ITEM-MAX") == 5

        # 6th should be blocked by the non-force check
        should, msg = reminders.should_remind("ITEM-MAX", ReviewPriority.NORMAL, 300)
        assert should is False
        assert "Max reminders" in msg

    def test_send_reminder(self, reminders):
        r = reminders.send_reminder("ITEM-001", "rev-001", ReviewPriority.HIGH, 50)
        assert r.reviewer_id == "rev-001"
        assert reminders.get_reminder_count("ITEM-001") == 1

    def test_get_item_reminders(self, reminders):
        reminders.send_reminder("ITEM-A", "rev-001", ReviewPriority.HIGH, 50)
        reminders.send_reminder("ITEM-B", "rev-002", ReviewPriority.HIGH, 50)

        assert reminders.get_reminder_count("ITEM-A") == 1
        assert reminders.get_reminder_count("ITEM-B") == 1

    def test_acknowledge_reminder(self, reminders):
        r = reminders.send_reminder("ITEM-001", "rev-001", ReviewPriority.HIGH, 50)
        reminders.acknowledge(r.reminder_id)

        item_reminders = reminders.get_reminders_for_item("ITEM-001")
        assert item_reminders[0]["acknowledged"] is True

    def test_summary(self, reminders):
        reminders.send_reminder("ITEM-001", "rev-001", ReviewPriority.HIGH, 50)
        reminders.send_reminder("ITEM-002", "rev-002", ReviewPriority.NORMAL, 100)

        summary = reminders.get_summary()
        assert summary["total_reminders_sent"] == 2
        assert summary["items_with_reminders"] == 2


# ── Full Queue Flow Tests ──────────────────────────────────────

class TestFullQueueFlow:

    def test_full_review_lifecycle(self, queue):
        """Complete lifecycle: enqueue → assign → review → complete."""
        # Register reviewers
        queue._assigner.register_reviewer("rev-dr-alice", "Dr. Alice", max_concurrent=5)
        queue._assigner.register_reviewer("rev-dr-bob", "Dr. Bob", max_concurrent=5)

        # Enqueue items
        items = []
        for i in range(5):
            priority = [ReviewPriority.CRITICAL, ReviewPriority.HIGH,
                        ReviewPriority.NORMAL, ReviewPriority.NORMAL,
                        ReviewPriority.LOW][i]
            item = queue.enqueue(
                f"CAND-{i:03d}", f"DOS-{i:03d}",
                title=f"Review candidate {i}",
                priority=priority,
            )
            items.append(item)

        # Verify queue ordering
        active = queue.get_active_queue()
        assert active[0].priority == ReviewPriority.CRITICAL
        assert active[-1].priority == ReviewPriority.LOW

        # Assign and complete first item
        queue.assign(items[0].item_id, "rev-dr-alice")
        queue.start_review(items[0].item_id)
        queue.complete(items[0].item_id, verdict="WORTH_INVESTIGATING")

        # Verify it's no longer active
        remaining = queue.get_active_queue()
        assert len(remaining) == 4

        # Check analytics
        analytics = queue.get_analytics()
        assert analytics["queue_summary"]["completed"] == 1
        assert analytics["queue_summary"]["active"] == 4

        # Check SLA
        sla_check = queue.check_sla()
        assert sla_check["total_active"] == 4

    def test_escalation_flow(self, queue):
        """Test escalation path triggers correctly."""
        queue._assigner.register_reviewer("rev-001")

        item = queue.enqueue("CAND-001", "DOS-001", priority=ReviewPriority.HIGH)
        queue.assign(item.item_id, "rev-001")
        queue.start_review(item.item_id)
        queue.escalate(item.item_id, reason="SLA warning at 75%")

        assert item.state == ReviewState.ESCALATED
        assert item.escalation_level >= 1

        # Escalated items show in analytics
        analytics = queue.get_analytics()
        assert analytics["queue_summary"]["escalated"] == 1

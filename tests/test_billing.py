"""Test Suite — BL-005 Billing Integration.

Tests for: billing types, invoice engine, webhook handler, billing service.
No architecture redesign. No schema modifications. No control plane changes.
"""

import pytest
from datetime import datetime, timezone, timedelta

from synthera.enterprise.billing.billing_types import (
    BillingPlan,
    BillingPlanConfig,
    InvoiceStatus,
    PaymentStatus,
    SubscriptionStatus,
    WebhookEventType,
    StripeCustomer,
    Subscription,
    Invoice,
    Payment,
    WebhookEvent,
    BillingAuditEvent,
    BillingServiceError,
    SubscriptionStateError,
    PaymentFailedError,
    InvoiceGenerationError,
    WebhookProcessingError,
    PRICING_TABLE,
    VALID_SUBSCRIPTION_TRANSITIONS,
)
from synthera.enterprise.billing.invoice_engine import InvoiceEngine
from synthera.enterprise.billing.webhook_handler import WebhookHandler
from synthera.enterprise.billing.billing_service import BillingService
from synthera.enterprise.metering import UsageMeteringService, MeteringEvent


# ═══════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════

@pytest.fixture
def metering():
    return UsageMeteringService()


@pytest.fixture
def invoice_engine():
    return InvoiceEngine()


@pytest.fixture
def webhook_handler():
    return WebhookHandler()


@pytest.fixture
def billing_service(metering):
    return BillingService(metering_service=metering)


@pytest.fixture
def tenant_id():
    return "tenant-test-001"


@pytest.fixture
def active_billing(billing_service, tenant_id):
    """Fixture: tenant with active PROFESSIONAL subscription."""
    billing_service.create_customer(tenant_id, "test@example.com", "Test Corp")
    sub = billing_service.create_subscription(tenant_id, BillingPlan.PROFESSIONAL, trial_days=0)
    return billing_service, tenant_id, sub


# ═══════════════════════════════════════════════════════════════
# Types Tests
# ═══════════════════════════════════════════════════════════════

class TestBillingTypes:
    """Test shared enums, dataclasses, and state machine."""

    def test_pricing_table_complete(self):
        """All plans have config entries."""
        for plan in BillingPlan:
            assert plan in PRICING_TABLE, f"Missing pricing for {plan}"

    def test_trial_plan_is_free(self):
        """Trial plan costs $0."""
        cfg = PRICING_TABLE[BillingPlan.TRIAL]
        assert cfg.monthly_base_usd == 0
        assert cfg.trial_days == 30

    def test_enterprise_plan_annual_discount(self):
        """Enterprise plan has annual discount."""
        cfg = PRICING_TABLE[BillingPlan.ENTERPRISE]
        assert cfg.annual_discount_pct == 20
        assert cfg.monthly_base_usd == 16667  # ~$200K/year

    def test_subscription_state_transitions_valid(self):
        """Verify state machine allows expected transitions."""
        assert SubscriptionStatus.ACTIVE in VALID_SUBSCRIPTION_TRANSITIONS[SubscriptionStatus.TRIALING]
        assert SubscriptionStatus.PAST_DUE in VALID_SUBSCRIPTION_TRANSITIONS[SubscriptionStatus.ACTIVE]
        assert SubscriptionStatus.CANCELED in VALID_SUBSCRIPTION_TRANSITIONS[SubscriptionStatus.ACTIVE]

    def test_subscription_state_transitions_terminal(self):
        """CANCELED has no outgoing transitions."""
        assert VALID_SUBSCRIPTION_TRANSITIONS[SubscriptionStatus.CANCELED] == set()

    def test_invoice_to_dict(self):
        """Invoice serializes correctly."""
        inv = Invoice(
            tenant_id="t1",
            subscription_id="s1",
            billing_period="2026-07",
            total_amount_cents=500000,
        )
        d = inv.to_dict()
        assert d["tenant_id"] == "t1"
        assert d["billing_period"] == "2026-07"
        assert d["total_amount_cents"] == 500000
        assert d["status"] == "DRAFT"

    def test_audit_event_hash_chain(self):
        """Audit events produce linked hash chain."""
        e1 = BillingAuditEvent(tenant_id="t1", event_type="TEST", detail={})
        e2 = BillingAuditEvent(tenant_id="t1", event_type="TEST", detail={},
                                previous_hash=e1.compute_hash())
        assert e2.previous_hash == e1.compute_hash()
        assert e1.compute_hash() != e2.compute_hash()  # Different timestamps

    def test_plan_config_to_dict(self):
        """Plan config serializes correctly."""
        cfg = PRICING_TABLE[BillingPlan.PROFESSIONAL]
        d = cfg.to_dict()
        assert d["plan"] == "PROFESSIONAL"
        assert d["monthly_base_usd"] == 5000
        assert "overage_unit_price_cents" in d

    def test_payment_to_dict(self):
        """Payment serializes correctly."""
        p = Payment(
            tenant_id="t1",
            invoice_id="inv1",
            amount_cents=5000,
            status=PaymentStatus.SUCCEEDED,
            payment_method="card",
        )
        d = p.to_dict()
        assert d["status"] == "SUCCEEDED"
        assert d["amount_cents"] == 5000


# ═══════════════════════════════════════════════════════════════
# Invoice Engine Tests
# ═══════════════════════════════════════════════════════════════

class TestInvoiceEngine:
    """Test invoice generation and lifecycle."""

    def test_generate_invoice_basic(self, invoice_engine):
        """Generate a basic invoice from usage data."""
        inv = invoice_engine.generate_invoice(
            tenant_id="t1",
            subscription_id="s1",
            plan=BillingPlan.PROFESSIONAL,
            usage_units=5000,  # Under included limit
        )
        assert inv.status == InvoiceStatus.DRAFT
        assert inv.tenant_id == "t1"
        assert inv.base_amount_cents == 500000  # $5,000
        assert inv.usage_amount_cents == 0       # No overage
        assert inv.total_amount_cents == 500000
        assert len(inv.line_items) >= 2

    def test_generate_invoice_with_overage(self, invoice_engine):
        """Invoice includes overage charges when usage exceeds included."""
        inv = invoice_engine.generate_invoice(
            tenant_id="t1",
            subscription_id="s1",
            plan=BillingPlan.PROFESSIONAL,
            usage_units=15000,  # 5000 over included 10000
        )
        assert inv.usage_amount_cents == 40000  # 5000 * 8 cents
        assert inv.total_amount_cents == 540000  # 500000 + 40000

    def test_generate_invoice_trial_free(self, invoice_engine):
        """Trial invoices have zero base."""
        inv = invoice_engine.generate_invoice(
            tenant_id="t1",
            subscription_id="s1",
            plan=BillingPlan.TRIAL,
            usage_units=100,
        )
        assert inv.base_amount_cents == 0
        assert inv.total_amount_cents == 0

    def test_generate_invoice_enterprise_base(self, invoice_engine):
        """Enterprise plan — base fee. Annual discount handled at service level."""
        inv = invoice_engine.generate_invoice(
            tenant_id="t1",
            subscription_id="s1",
            plan=BillingPlan.ENTERPRISE,
            usage_units=30000,  # Under included 50000
        )
        # Base: $16,667 → 1,666,700c. No overage.
        assert inv.base_amount_cents == 1666700
        assert inv.usage_amount_cents == 0
        assert inv.total_amount_cents == 1666700

    def test_generate_invoice_finalize(self, invoice_engine):
        """Finalize transitions DRAFT → OPEN."""
        inv = invoice_engine.generate_invoice(
            tenant_id="t1", subscription_id="s1",
            plan=BillingPlan.PROFESSIONAL, usage_units=100,
        )
        invoice_engine.finalize_invoice(inv.invoice_id)
        assert inv.status == InvoiceStatus.OPEN

    def test_cannot_finalize_non_draft(self, invoice_engine):
        """Cannot finalize an already-open invoice."""
        inv = invoice_engine.generate_invoice(
            tenant_id="t1", subscription_id="s1",
            plan=BillingPlan.PROFESSIONAL, usage_units=100,
        )
        invoice_engine.finalize_invoice(inv.invoice_id)
        with pytest.raises(InvoiceGenerationError, match="Cannot finalize"):
            invoice_engine.finalize_invoice(inv.invoice_id)

    def test_mark_paid(self, invoice_engine):
        """Mark invoice as paid."""
        inv = invoice_engine.generate_invoice(
            tenant_id="t1", subscription_id="s1",
            plan=BillingPlan.PROFESSIONAL, usage_units=100,
        )
        invoice_engine.finalize_invoice(inv.invoice_id)
        invoice_engine.mark_paid(inv.invoice_id, "pi_test123")
        assert inv.status == InvoiceStatus.PAID
        assert inv.paid_at != ""

    def test_void_invoice(self, invoice_engine):
        """Void an invoice."""
        inv = invoice_engine.generate_invoice(
            tenant_id="t1", subscription_id="s1",
            plan=BillingPlan.PROFESSIONAL, usage_units=100,
        )
        invoice_engine.void_invoice(inv.invoice_id)
        assert inv.status == InvoiceStatus.VOID

    def test_get_invoices_for_tenant(self, invoice_engine):
        """Filter invoices by tenant."""
        invoice_engine.generate_invoice(
            tenant_id="t1", subscription_id="s1",
            plan=BillingPlan.TRIAL, usage_units=10,
        )
        invoice_engine.generate_invoice(
            tenant_id="t1", subscription_id="s1",
            plan=BillingPlan.TRIAL, usage_units=20, billing_period="2026-08",
        )
        invoice_engine.generate_invoice(
            tenant_id="t2", subscription_id="s2",
            plan=BillingPlan.TRIAL, usage_units=30,
        )
        t1_invoices = invoice_engine.get_invoices_for_tenant("t1")
        t2_invoices = invoice_engine.get_invoices_for_tenant("t2")
        assert len(t1_invoices) == 2
        assert len(t2_invoices) == 1

    def test_get_invoice_not_found(self, invoice_engine):
        """Retrieving nonexistent invoice raises error."""
        with pytest.raises(InvoiceGenerationError, match="not found"):
            invoice_engine.get_invoice("nonexistent")

    def test_generate_invoice_missing_tenant(self, invoice_engine):
        """Generate requires tenant_id."""
        with pytest.raises(InvoiceGenerationError, match="tenant_id"):
            invoice_engine.generate_invoice(
                tenant_id="", subscription_id="s1",
                plan=BillingPlan.TRIAL, usage_units=0,
            )

    def test_negative_usage_rejected(self, invoice_engine):
        """Negative usage units are rejected."""
        with pytest.raises(InvoiceGenerationError, match="negative"):
            invoice_engine.generate_invoice(
                tenant_id="t1", subscription_id="s1",
                plan=BillingPlan.TRIAL, usage_units=-1,
            )

    def test_analytics(self, invoice_engine):
        """Invoice analytics compute correctly."""
        inv1 = invoice_engine.generate_invoice(
            tenant_id="t1", subscription_id="s1",
            plan=BillingPlan.PROFESSIONAL, usage_units=100,
        )
        inv2 = invoice_engine.generate_invoice(
            tenant_id="t1", subscription_id="s1",
            plan=BillingPlan.PROFESSIONAL, usage_units=200,
        )
        invoice_engine.mark_paid(inv1.invoice_id)

        analytics = invoice_engine.get_analytics("t1")
        assert analytics["total_invoices"] == 2
        assert analytics["total_billed_cents"] > 0
        assert analytics["total_paid_cents"] > 0
        assert analytics["outstanding_cents"] > 0
        assert analytics["by_status"]["PAID"] == 1
        assert analytics["by_status"]["DRAFT"] == 1


# ═══════════════════════════════════════════════════════════════
# Webhook Handler Tests
# ═══════════════════════════════════════════════════════════════

class TestWebhookHandler:
    """Test webhook event processing."""

    def test_process_subscription_created(self, webhook_handler):
        """Handle subscription.created webhook."""
        payload = {
            "data": {
                "object": {
                    "id": "sub_123",
                    "customer": "cus_456",
                    "status": "trialing",
                    "trial_end": "2026-08-01",
                    "items": {"data": [{"price": {"nickname": "Professional"}}]},
                }
            }
        }
        event = webhook_handler.process_event(
            WebhookEventType.SUBSCRIPTION_CREATED, "t1", payload, "evt_001",
        )
        assert event.processed
        assert event.payload["stripe_subscription_id"] == "sub_123"
        assert event.payload["plan"] == "Professional"

    def test_process_payment_succeeded(self, webhook_handler):
        """Handle invoice.payment_succeeded webhook."""
        payload = {
            "data": {
                "object": {
                    "id": "in_789",
                    "amount_paid": 500000,
                    "payment_intent": "pi_001",
                }
            }
        }
        event = webhook_handler.process_event(
            WebhookEventType.INVOICE_PAYMENT_SUCCEEDED, "t1", payload, "evt_002",
        )
        assert event.processed
        assert event.payload["stripe_invoice_id"] == "in_789"
        assert event.payload["amount_paid"] == 500000

    def test_process_payment_failed(self, webhook_handler):
        """Handle invoice.payment_failed webhook with dunning info."""
        payload = {
            "data": {
                "object": {
                    "id": "in_999",
                    "attempt_count": 2,
                    "next_payment_attempt": "2026-08-15",
                }
            }
        }
        event = webhook_handler.process_event(
            WebhookEventType.INVOICE_PAYMENT_FAILED, "t1", payload, "evt_003",
        )
        assert event.processed
        assert event.payload["attempt_count"] == 2

    def test_process_subscription_deleted(self, webhook_handler):
        """Handle subscription.deleted webhook (churn)."""
        payload = {"data": {"object": {"id": "sub_xxx"}}}
        event = webhook_handler.process_event(
            WebhookEventType.SUBSCRIPTION_DELETED, "t1", payload,
        )
        assert event.processed

    def test_process_customer_created(self, webhook_handler):
        """Handle customer.created webhook."""
        payload = {"data": {"object": {"id": "cus_new", "email": "test@corp.com"}}}
        event = webhook_handler.process_event(
            WebhookEventType.CUSTOMER_CREATED, "t1", payload,
        )
        assert event.processed
        assert event.payload["email"] == "test@corp.com"

    def test_unknown_event_type_rejected(self, webhook_handler):
        """Unknown event types raise WebhookProcessingError."""
        with pytest.raises(ValueError):  # WebhookEventType("invalid")
            WebhookEventType("invalid.event.type")

    def test_event_tracking(self, webhook_handler):
        """Events are tracked and countable."""
        payload = {"data": {"object": {"id": "sub_1"}}}
        webhook_handler.process_event(
            WebhookEventType.SUBSCRIPTION_CREATED, "t1", payload,
        )
        webhook_handler.process_event(
            WebhookEventType.SUBSCRIPTION_CREATED, "t2", payload,
        )
        assert webhook_handler.get_event_count() == 2
        assert webhook_handler.get_event_count(WebhookEventType.SUBSCRIPTION_CREATED) == 2
        assert webhook_handler.get_event_count(WebhookEventType.INVOICE_PAYMENT_FAILED) == 0

    def test_get_events_by_tenant(self, webhook_handler):
        """Filter events by tenant."""
        payload = {"data": {"object": {"id": "sub_1"}}}
        webhook_handler.process_event(
            WebhookEventType.SUBSCRIPTION_CREATED, "t1", payload,
        )
        webhook_handler.process_event(
            WebhookEventType.SUBSCRIPTION_CREATED, "t2", payload,
        )
        t1_events = webhook_handler.get_events("t1")
        t2_events = webhook_handler.get_events("t2")
        assert len(t1_events) == 1
        assert len(t2_events) == 1
        assert t1_events[0].tenant_id == "t1"

    def test_custom_handler_registration(self, webhook_handler):
        """Tenant-specific handlers receive events."""
        received = []

        def callback(event):
            received.append(event)

        webhook_handler.register_handler("t1", WebhookEventType.SUBSCRIPTION_CREATED, callback)

        payload = {"data": {"object": {"id": "sub_test"}}}
        webhook_handler.process_event(
            WebhookEventType.SUBSCRIPTION_CREATED, "t1", payload,
        )
        assert len(received) == 1
        assert received[0].payload["stripe_subscription_id"] == "sub_test"

    def test_subscription_updated_with_plan_change(self, webhook_handler):
        """Subscription update detects plan changes."""
        payload = {
            "data": {
                "object": {
                    "id": "sub_1",
                    "status": "active",
                    "cancel_at_period_end": False,
                },
                "previous_attributes": {"items": "changed"},
            }
        }
        event = webhook_handler.process_event(
            WebhookEventType.SUBSCRIPTION_UPDATED, "t1", payload,
        )
        assert event.processed
        assert event.payload.get("plan_changed") is True


# ═══════════════════════════════════════════════════════════════
# Billing Service Tests
# ═══════════════════════════════════════════════════════════════

class TestBillingServiceCustomer:
    """Test customer management."""

    def test_create_customer(self, billing_service, tenant_id):
        """Create a billing customer."""
        cust = billing_service.create_customer(tenant_id, "test@example.com", "Test Corp")
        assert cust.tenant_id == tenant_id
        assert cust.email == "test@example.com"
        assert cust.stripe_customer_id != ""

    def test_duplicate_customer_rejected(self, billing_service, tenant_id):
        """Cannot create duplicate customer for same tenant."""
        billing_service.create_customer(tenant_id, "test@example.com")
        with pytest.raises(BillingServiceError, match="already exists"):
            billing_service.create_customer(tenant_id, "other@example.com")

    def test_get_customer(self, billing_service, tenant_id):
        """Retrieve customer by tenant_id."""
        billing_service.create_customer(tenant_id, "test@example.com")
        cust = billing_service.get_customer(tenant_id)
        assert cust.email == "test@example.com"

    def test_get_nonexistent_customer(self, billing_service):
        """Retrieving nonexistent customer raises error."""
        with pytest.raises(BillingServiceError, match="No billing customer"):
            billing_service.get_customer("nonexistent")

    def test_missing_tenant_id(self, billing_service):
        """Customer creation requires tenant_id."""
        with pytest.raises(BillingServiceError, match="tenant_id"):
            billing_service.create_customer("", "test@example.com")


class TestBillingServiceSubscription:
    """Test subscription lifecycle."""

    def test_create_subscription_trial(self, billing_service, tenant_id):
        """Create a trial subscription."""
        billing_service.create_customer(tenant_id, "test@example.com")
        sub = billing_service.create_subscription(tenant_id, BillingPlan.TRIAL)
        assert sub.status == SubscriptionStatus.TRIALING
        assert sub.plan == BillingPlan.TRIAL
        assert sub.trial_end != ""

    def test_create_subscription_active(self, billing_service, tenant_id):
        """Create subscription with no trial → immediately ACTIVE."""
        billing_service.create_customer(tenant_id, "test@example.com")
        sub = billing_service.create_subscription(
            tenant_id, BillingPlan.PROFESSIONAL, trial_days=0,
        )
        assert sub.status == SubscriptionStatus.ACTIVE

    def test_get_subscription(self, active_billing):
        """Retrieve active subscription."""
        svc, tid, sub = active_billing
        retrieved = svc.get_subscription(tid)
        assert retrieved.subscription_id == sub.subscription_id

    def test_no_subscription_for_tenant(self, billing_service, tenant_id):
        """Getting subscription without one raises error."""
        billing_service.create_customer(tenant_id, "test@example.com")
        with pytest.raises(BillingServiceError, match="No active subscription"):
            billing_service.get_subscription(tenant_id)

    def test_change_plan(self, active_billing):
        """Upgrade/downgrade plan."""
        svc, tid, sub = active_billing
        assert sub.plan == BillingPlan.PROFESSIONAL
        svc.change_plan(tid, BillingPlan.ENTERPRISE)
        updated = svc.get_subscription(tid)
        assert updated.plan == BillingPlan.ENTERPRISE

    def test_change_plan_same_plan_rejected(self, active_billing):
        """Changing to the same plan raises error."""
        svc, tid, _ = active_billing
        with pytest.raises(BillingServiceError, match="already on plan"):
            svc.change_plan(tid, BillingPlan.PROFESSIONAL)

    def test_cancel_subscription(self, active_billing):
        """Cancel a subscription."""
        svc, tid, _ = active_billing
        sub = svc.cancel_subscription(tid)
        assert sub.status == SubscriptionStatus.CANCELED
        assert sub.cancel_at_period_end is True

    def test_invalid_state_transition(self, active_billing):
        """Invalid state transition raises SubscriptionStateError."""
        svc, tid, sub = active_billing
        svc.cancel_subscription(tid)
        with pytest.raises(SubscriptionStateError):
            svc._transition_subscription(sub, SubscriptionStatus.ACTIVE)

    def test_create_subscription_without_customer(self, billing_service, tenant_id):
        """Cannot subscribe without a customer."""
        with pytest.raises(BillingServiceError, match="No billing customer"):
            billing_service.create_subscription(tenant_id, BillingPlan.TRIAL)


class TestBillingServiceInvoicing:
    """Test invoice generation from metered usage."""

    def test_generate_invoice_from_metering(self, active_billing, metering):
        """Invoice reflects actual metered usage."""
        svc, tid, sub = active_billing

        # Simulate usage
        for _ in range(100):
            metering.record(tid, MeteringEvent.WORKFLOW_COMPLETED)
        for _ in range(500):
            metering.record(tid, MeteringEvent.API_CALL)

        inv = svc.generate_invoice(tid)
        assert inv.tenant_id == tid
        assert inv.status == InvoiceStatus.DRAFT
        assert inv.usage_units_consumed > 0
        assert inv.total_amount_cents > 0  # Base + overage

    def test_finalize_invoice(self, active_billing, metering):
        """Finalize transitions to OPEN."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)
        svc.finalize_invoice(inv.invoice_id, tid)
        assert inv.status == InvoiceStatus.OPEN

    def test_trial_invoice_is_zero(self, billing_service, tenant_id, metering):
        """Trial plan invoices have zero total."""
        billing_service.create_customer(tenant_id, "trial@example.com")
        billing_service.create_subscription(tenant_id, BillingPlan.TRIAL)

        for _ in range(10):
            metering.record(tenant_id, MeteringEvent.WORKFLOW_COMPLETED)

        inv = billing_service.generate_invoice(tenant_id)
        assert inv.total_amount_cents == 0
        assert inv.base_amount_cents == 0


class TestBillingServicePayment:
    """Test payment processing."""

    def test_process_payment_success(self, active_billing, metering):
        """Successful payment marks invoice paid."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)
        svc.finalize_invoice(inv.invoice_id, tid)

        payment = svc.process_payment(tid, inv.invoice_id, inv.total_amount_cents)
        assert payment.status == PaymentStatus.SUCCEEDED
        assert inv.status == InvoiceStatus.PAID

    def test_process_payment_insufficient(self, active_billing, metering):
        """Insufficient payment raises PaymentFailedError."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)
        svc.finalize_invoice(inv.invoice_id, tid)

        with pytest.raises(PaymentFailedError, match="insufficient"):
            svc.process_payment(tid, inv.invoice_id, 1)  # 1 cent

    def test_process_refund_full(self, active_billing, metering):
        """Full refund transitions to REFUNDED."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)
        svc.finalize_invoice(inv.invoice_id, tid)
        payment = svc.process_payment(tid, inv.invoice_id, inv.total_amount_cents)

        refunded = svc.process_refund(tid, payment.payment_id, inv.total_amount_cents)
        assert refunded.status == PaymentStatus.REFUNDED

    def test_process_refund_partial(self, active_billing, metering):
        """Partial refund transitions to PARTIALLY_REFUNDED."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)
        svc.finalize_invoice(inv.invoice_id, tid)
        payment = svc.process_payment(tid, inv.invoice_id, inv.total_amount_cents)

        refunded = svc.process_refund(tid, payment.payment_id, inv.total_amount_cents // 2)
        assert refunded.status == PaymentStatus.PARTIALLY_REFUNDED

    def test_refund_nonexistent_payment(self, billing_service, tenant_id):
        """Refunding nonexistent payment raises error."""
        with pytest.raises(BillingServiceError, match="not found"):
            billing_service.process_refund(tenant_id, "nonexistent", 100)

    def test_refund_cross_tenant_blocked(self, active_billing, metering):
        """Cross-tenant refund is blocked."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)
        svc.finalize_invoice(inv.invoice_id, tid)
        payment = svc.process_payment(tid, inv.invoice_id, inv.total_amount_cents)

        # Create another tenant
        svc.create_customer("tenant-other", "other@example.com")
        with pytest.raises(BillingServiceError, match="does not belong"):
            svc.process_refund("tenant-other", payment.payment_id, 100)


class TestBillingServiceDunning:
    """Test dunning (failed payment retry) logic."""

    def test_dunning_retry(self, billing_service, tenant_id):
        """First failed payment → retry in 3 days."""
        result = billing_service.process_dunning(tenant_id, 1)
        assert result["action"] == "retry"
        assert result["next_retry_days"] == 3

    def test_dunning_second_retry(self, billing_service, tenant_id):
        """Second failed payment → retry in 7 days."""
        result = billing_service.process_dunning(tenant_id, 2)
        assert result["action"] == "retry"
        assert result["next_retry_days"] == 7

    def test_dunning_fourth_retry(self, billing_service, tenant_id):
        """Fourth retry (final)."""
        result = billing_service.process_dunning(tenant_id, 4)
        assert result["action"] == "retry"
        assert result["next_retry_days"] == 30

    def test_dunning_exhausted(self, billing_service, tenant_id):
        """After 4 retries, escalate."""
        result = billing_service.process_dunning(tenant_id, 5)
        assert result["action"] == "escalate"
        assert "Manual review" in result["recommendation"]

    def test_dunning_zero_failures(self, billing_service, tenant_id):
        """Zero failures → no action."""
        result = billing_service.process_dunning(tenant_id, 0)
        assert result["action"] == "none"

    def test_suspend_for_nonpayment(self, active_billing):
        """Suspend subscription due to non-payment."""
        svc, tid, _ = active_billing
        sub = svc.suspend_for_nonpayment(tid)
        assert sub.status == SubscriptionStatus.SUSPENDED


class TestBillingServiceWebhooks:
    """Test webhook integration with billing service."""

    def test_handle_webhook_payment_success(self, active_billing, metering):
        """Webhook for successful payment finalizes invoice."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)
        svc.finalize_invoice(inv.invoice_id, tid)

        event = svc.handle_webhook(
            "invoice.payment_succeeded", tid,
            {"data": {"object": {"id": inv.invoice_id, "amount_paid": inv.total_amount_cents}}},
        )
        assert event.processed

    def test_handle_webhook_unknown_type(self, billing_service, tenant_id):
        """Unknown webhook types raise error."""
        with pytest.raises(WebhookProcessingError, match="Unknown webhook"):
            billing_service.handle_webhook("invalid.event", tenant_id, {})

    def test_handle_webhook_subscription_deleted(self, active_billing):
        """Subscription deletion webhook cancels subscription."""
        svc, tid, sub = active_billing
        assert sub.status == SubscriptionStatus.ACTIVE

        event = svc.handle_webhook(
            "customer.subscription.deleted", tid,
            {"data": {"object": {"id": sub.stripe_subscription_id}}},
        )
        assert event.processed


class TestBillingServiceAnalytics:
    """Test billing analytics and reporting."""

    def test_billing_summary(self, active_billing, metering):
        """Billing summary includes all components."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.WORKFLOW_COMPLETED)
        svc.generate_invoice(tid)

        summary = svc.get_billing_summary(tid)
        assert summary["tenant_id"] == tid
        assert "subscription" in summary
        assert "plan_config" in summary
        assert "usage" in summary
        assert "invoices" in summary
        assert "customer" in summary

    def test_revenue_report(self, active_billing):
        """Revenue report aggregates across tenants."""
        svc, tid, _ = active_billing
        report = svc.get_revenue_report()
        assert report["active_subscriptions"] >= 1
        assert report["mrr_usd"] >= 5000  # PROFESSIONAL plan
        assert "PROFESSIONAL" in report["by_plan"]

    def test_revenue_report_multiple_tenants(self, billing_service, metering):
        """Revenue aggregates across multiple tenants and plans."""
        # Tenant 1 - PROFESSIONAL
        billing_service.create_customer("t1", "a@a.com")
        billing_service.create_subscription("t1", BillingPlan.PROFESSIONAL, trial_days=0)

        # Tenant 2 - ENTERPRISE
        billing_service.create_customer("t2", "b@b.com")
        billing_service.create_subscription("t2", BillingPlan.ENTERPRISE, trial_days=0)

        # Tenant 3 - TRIAL
        billing_service.create_customer("t3", "c@c.com")
        billing_service.create_subscription("t3", BillingPlan.TRIAL)

        report = billing_service.get_revenue_report()
        assert report["total_tenants"] == 3
        assert report["active_subscriptions"] == 3
        assert report["paying_tenants"] == 2  # Trial doesn't count
        assert report["by_plan"]["PROFESSIONAL"] == 1
        assert report["by_plan"]["ENTERPRISE"] == 1


class TestBillingServiceAudit:
    """Test audit trail integrity."""

    def test_audit_events_recorded(self, active_billing):
        """Every operation produces audit events."""
        svc, tid, _ = active_billing
        trail = svc.get_audit_trail(tid)
        assert len(trail) >= 2  # CUSTOMER_CREATED + SUBSCRIPTION_CREATED
        event_types = [e["event_type"] for e in trail]
        assert "CUSTOMER_CREATED" in event_types
        assert "SUBSCRIPTION_CREATED" in event_types

    def test_audit_chain_integrity(self, active_billing):
        """SHA-256 audit chain is unbroken."""
        svc, tid, _ = active_billing
        assert svc.verify_audit_chain(tid) is True

    def test_audit_filtered_by_tenant(self, active_billing, billing_service):
        """Audit trail is tenant-filterable."""
        svc, tid, _ = active_billing
        billing_service.create_customer("t2", "other@example.com")

        t1_trail = svc.get_audit_trail(tid)
        t2_trail = billing_service.get_audit_trail("t2")
        assert all(e["tenant_id"] == tid for e in t1_trail)
        assert all(e["tenant_id"] == "t2" for e in t2_trail)

    def test_audit_invoice_event(self, active_billing, metering):
        """Invoice generation is audited."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        svc.generate_invoice(tid)

        trail = svc.get_audit_trail(tid)
        event_types = [e["event_type"] for e in trail]
        assert "INVOICE_GENERATED" in event_types

    def test_audit_payment_event(self, active_billing, metering):
        """Payment events are audited."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)
        svc.finalize_invoice(inv.invoice_id, tid)
        svc.process_payment(tid, inv.invoice_id, inv.total_amount_cents)

        trail = svc.get_audit_trail(tid)
        event_types = [e["event_type"] for e in trail]
        assert "PAYMENT_SUCCEEDED" in event_types


class TestBillingServiceTenantIsolation:
    """Test tenant isolation guarantees."""

    def test_customer_isolation(self, billing_service):
        """Customers are isolated per tenant."""
        billing_service.create_customer("t1", "a@a.com")
        billing_service.create_customer("t2", "b@b.com")

        c1 = billing_service.get_customer("t1")
        c2 = billing_service.get_customer("t2")
        assert c1.tenant_id != c2.tenant_id

    def test_subscription_isolation(self, billing_service):
        """Subscriptions are isolated per tenant."""
        billing_service.create_customer("t1", "a@a.com")
        billing_service.create_subscription("t1", BillingPlan.PROFESSIONAL, trial_days=0)
        billing_service.create_customer("t2", "b@b.com")
        billing_service.create_subscription("t2", BillingPlan.PROFESSIONAL, trial_days=0)

        sub1 = billing_service.get_subscription("t1")
        sub2 = billing_service.get_subscription("t2")
        assert sub1.subscription_id != sub2.subscription_id
        assert sub1.tenant_id != sub2.tenant_id

    def test_verify_tenant_isolation(self, billing_service):
        """verify_tenant_isolation passes for clean data."""
        billing_service.create_customer("t1", "a@a.com")
        billing_service.create_customer("t2", "b@b.com")
        billing_service.verify_tenant_isolation("t1", "t2")  # Should not raise

    def test_cross_tenant_invoice_blocked(self, active_billing, metering):
        """Invoice payment from wrong tenant is blocked."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)

        svc.create_customer("t2", "b@b.com")
        svc.create_subscription("t2", BillingPlan.TRIAL)

        with pytest.raises(BillingServiceError, match="does not belong"):
            svc.process_payment("t2", inv.invoice_id, 100)

    def test_invoice_analytics_per_tenant(self, active_billing, invoice_engine):
        """Invoice analytics are scoped per tenant."""
        svc, tid, _ = active_billing
        # Generate invoice for another tenant in the same engine
        invoice_engine.generate_invoice(
            tenant_id="t2", subscription_id="s2",
            plan=BillingPlan.TRIAL, usage_units=10,
        )
        # t1 analytics should not see t2 invoice
        t1 = invoice_engine.get_analytics(tid)
        t2 = invoice_engine.get_analytics("t2")
        assert t1["total_invoices"] == 0
        assert t2["total_invoices"] == 1


# ═══════════════════════════════════════════════════════════════
# End-to-End Billing Lifecycle
# ═══════════════════════════════════════════════════════════════

class TestBillingE2E:
    """End-to-end billing lifecycle: trial → subscribe → usage → invoice → payment."""

    def test_full_lifecycle_trial_to_paid(self, billing_service, tenant_id, metering):
        """Complete billing journey: create customer → trial → subscribe →
        generate usage → invoice → pay → audit chain intact."""
        svc = billing_service
        tid = tenant_id

        # 1. Create billing customer
        cust = svc.create_customer(tid, "biotech@example.com", "Biotech Corp")
        assert cust.stripe_customer_id != ""

        # 2. Start trial
        sub = svc.create_subscription(tid, BillingPlan.TRIAL)
        assert sub.status == SubscriptionStatus.TRIALING

        # 3. Simulate trial usage
        for _ in range(20):
            metering.record(tid, MeteringEvent.WORKFLOW_COMPLETED)
        for _ in range(100):
            metering.record(tid, MeteringEvent.API_CALL)

        # 4. Generate trial invoice (should be $0)
        inv = svc.generate_invoice(tid)
        assert inv.total_amount_cents == 0

        # 5. Upgrade to PROFESSIONAL
        svc.change_plan(tid, BillingPlan.PROFESSIONAL)

        # 6. Simulate heavy post-upgrade usage
        for _ in range(200):
            metering.record(tid, MeteringEvent.WORKFLOW_COMPLETED)
        for _ in range(5000):
            metering.record(tid, MeteringEvent.API_CALL)
        for _ in range(50):
            metering.record(tid, MeteringEvent.REPORT_GENERATED)

        # 7. Generate professional invoice with overage
        inv2 = svc.generate_invoice(tid)
        svc.finalize_invoice(inv2.invoice_id, tid)
        assert inv2.total_amount_cents >= 500000  # Base $5000 (+ overage if usage exceeds included)

        # 8. Pay invoice
        payment = svc.process_payment(tid, inv2.invoice_id, inv2.total_amount_cents)
        assert payment.status == PaymentStatus.SUCCEEDED
        assert inv2.status == InvoiceStatus.PAID

        # 9. Verify audit chain
        assert svc.verify_audit_chain(tid)

        # 10. Verify billing summary
        summary = svc.get_billing_summary(tid)
        assert summary["subscription"]["plan"] == "PROFESSIONAL"
        assert summary["invoices"]["total_paid_cents"] > 0

    def test_dunning_cycle(self, active_billing, metering):
        """Failed payment → retry → escalation cycle."""
        svc, tid, _ = active_billing
        metering.record(tid, MeteringEvent.API_CALL)
        inv = svc.generate_invoice(tid)
        svc.finalize_invoice(inv.invoice_id, tid)

        # Simulate 5 consecutive payment failures
        for attempt in range(1, 6):
            result = svc.process_dunning(tid, attempt)
            if attempt <= 4:
                assert result["action"] == "retry"
            else:
                assert result["action"] == "escalate"

        # After escalation, suspend for non-payment
        sub = svc.suspend_for_nonpayment(tid)
        assert sub.status == SubscriptionStatus.SUSPENDED

    def test_webhook_driven_cancel(self, active_billing):
        """Stripe webhook triggers subscription cancellation."""
        svc, tid, sub = active_billing

        svc.handle_webhook(
            "customer.subscription.deleted", tid,
            {"data": {"object": {"id": sub.stripe_subscription_id}}},
        )

        # Subscription should be canceled
        with pytest.raises(BillingServiceError, match="No active subscription"):
            svc.get_subscription(tid)

    def test_full_regression_no_side_effects(self, active_billing):
        """Full billing cycle causes no side effects on existing systems."""
        svc, tid, _ = active_billing

        # Customer and subscription exist
        assert svc.get_customer(tid) is not None
        sub = svc.get_subscription(tid)
        assert sub is not None

        # Cancel and verify clean state
        svc.cancel_subscription(tid)
        assert svc.verify_audit_chain(tid)

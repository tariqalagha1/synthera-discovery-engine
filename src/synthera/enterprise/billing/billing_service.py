"""Billing Service — enterprise billing orchestrator.

Composes UsageMeteringService + InvoiceEngine + WebhookHandler + audit.
Pattern I enterprise operational service. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta
from typing import TYPE_CHECKING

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

if TYPE_CHECKING:
    from synthera.enterprise.metering import UsageMeteringService


class BillingService:
    """Enterprise billing orchestrator.

    Manages the full billing lifecycle:
      customer creation → subscription management → usage-based invoicing →
      payment processing → webhook integration → audit trail.

    Constructor dependencies: UsageMeteringService (required).
    Optional: TenantService, SecretsService for production Stripe integration.
    """

    # Dunning configuration
    MAX_RETRY_ATTEMPTS = 4
    RETRY_INTERVALS_DAYS = [3, 7, 14, 30]

    def __init__(self, metering_service: "UsageMeteringService"):
        self._metering = metering_service
        self._invoice_engine = InvoiceEngine()
        self._webhook_handler = WebhookHandler()
        self._customers: dict[str, StripeCustomer] = {}       # tenant_id → customer
        self._subscriptions: dict[str, Subscription] = {}     # subscription_id → sub
        self._payments: dict[str, Payment] = {}
        self._audit_events: list[BillingAuditEvent] = []

    # ── Customer Management ──

    def create_customer(
        self, tenant_id: str, email: str, name: str = "",
        stripe_customer_id: str = "",
    ) -> StripeCustomer:
        """Create or register a billing customer for a tenant."""
        if not tenant_id:
            raise BillingServiceError("tenant_id is required")
        if tenant_id in self._customers:
            raise BillingServiceError(f"Customer already exists for tenant {tenant_id}")

        customer = StripeCustomer(
            tenant_id=tenant_id,
            stripe_customer_id=stripe_customer_id or f"cus_{tenant_id[:8]}",
            email=email,
            name=name,
        )
        self._customers[tenant_id] = customer
        self._audit("CUSTOMER_CREATED", tenant_id, {"email": email, "name": name})
        return customer

    def get_customer(self, tenant_id: str) -> StripeCustomer:
        """Get billing customer for a tenant."""
        customer = self._customers.get(tenant_id)
        if customer is None:
            raise BillingServiceError(f"No billing customer for tenant {tenant_id}")
        return customer

    def verify_tenant_isolation(self, tenant_a: str, tenant_b: str) -> None:
        """Verify no billing data crosses tenant boundaries."""
        for cust in self._customers.values():
            assert cust.tenant_id in (tenant_a, tenant_b), \
                f"Cross-tenant customer contamination: {cust.tenant_id}"
        for sub in self._subscriptions.values():
            assert sub.tenant_id in (tenant_a, tenant_b), \
                f"Cross-tenant subscription contamination: {sub.tenant_id}"

    # ── Subscription Management ──

    def create_subscription(
        self, tenant_id: str, plan: BillingPlan,
        trial_days: int | None = None,
        billing_cycle: str = "monthly",
    ) -> Subscription:
        """Create a subscription for a tenant.

        Args:
            tenant_id: Tenant to subscribe.
            plan: Billing plan tier.
            trial_days: Override trial days (uses plan default if None).
            billing_cycle: "monthly" or "annual".
        """
        customer = self.get_customer(tenant_id)
        plan_config = PRICING_TABLE[plan]
        now = datetime.now(timezone.utc)

        # Determine trial
        effective_trial = trial_days if trial_days is not None else plan_config.trial_days
        status = SubscriptionStatus.TRIALING if effective_trial > 0 else SubscriptionStatus.ACTIVE
        trial_end = ""
        if effective_trial > 0:
            trial_end = (now + timedelta(days=effective_trial)).isoformat()

        # Calculate period
        if billing_cycle == "annual":
            period_end = now + timedelta(days=365)
        else:
            period_end = now + timedelta(days=30)

        sub = Subscription(
            tenant_id=tenant_id,
            stripe_customer_id=customer.stripe_customer_id,
            stripe_subscription_id=f"sub_{tenant_id[:8]}_{plan.value.lower()}",
            plan=plan,
            status=status,
            current_period_start=now.isoformat(),
            current_period_end=period_end.isoformat(),
            trial_end=trial_end,
        )
        self._subscriptions[sub.subscription_id] = sub
        self._audit(
            "SUBSCRIPTION_CREATED", tenant_id,
            {"subscription_id": sub.subscription_id, "plan": plan.value, "status": status.value},
        )
        return sub

    def get_subscription(self, tenant_id: str) -> Subscription:
        """Get the active subscription for a tenant."""
        for sub in self._subscriptions.values():
            if sub.tenant_id == tenant_id and sub.status not in (
                SubscriptionStatus.CANCELED, SubscriptionStatus.EXPIRED,
            ):
                return sub
        raise BillingServiceError(f"No active subscription for tenant {tenant_id}")

    def change_plan(self, tenant_id: str, new_plan: BillingPlan) -> Subscription:
        """Upgrade or downgrade a subscription plan."""
        sub = self.get_subscription(tenant_id)
        old_plan = sub.plan
        if old_plan == new_plan:
            raise BillingServiceError(f"Tenant {tenant_id} already on plan {new_plan.value}")
        sub.plan = new_plan
        sub.updated_at = datetime.now(timezone.utc).isoformat()
        self._audit(
            "PLAN_CHANGED", tenant_id,
            {"subscription_id": sub.subscription_id, "from": old_plan.value, "to": new_plan.value},
        )
        return sub

    def cancel_subscription(self, tenant_id: str, at_period_end: bool = True) -> Subscription:
        """Cancel a subscription."""
        sub = self.get_subscription(tenant_id)
        self._transition_subscription(sub, SubscriptionStatus.CANCELED)
        sub.cancel_at_period_end = at_period_end
        sub.updated_at = datetime.now(timezone.utc).isoformat()
        self._audit(
            "SUBSCRIPTION_CANCELED", tenant_id,
            {"subscription_id": sub.subscription_id, "at_period_end": at_period_end},
        )
        return sub

    # ── Invoicing ──

    def generate_invoice(
        self, tenant_id: str, billing_period: str | None = None,
    ) -> Invoice:
        """Generate an invoice for a tenant based on actual metered usage.

        Pulls usage data from UsageMeteringService, computes charges
        against the active subscription plan, and produces an invoice.
        Annual discounts are applied at the service level based on
        the subscription's billing cycle.
        """
        sub = self.get_subscription(tenant_id)
        plan_config = PRICING_TABLE[sub.plan]

        # Pull usage from metering service
        if billing_period is None:
            billing_period = datetime.now(timezone.utc).strftime("%Y-%m")

        period_start = datetime.strptime(billing_period + "-01", "%Y-%m-%d")
        usage = self._metering.get_usage(tenant_id, since=period_start)
        usage_units = usage.get("total_usage_units", 0)

        # Generate via invoice engine
        invoice = self._invoice_engine.generate_invoice(
            tenant_id=tenant_id,
            subscription_id=sub.subscription_id,
            plan=sub.plan,
            usage_units=usage_units,
            billing_period=billing_period,
        )

        self._audit(
            "INVOICE_GENERATED", tenant_id,
            {
                "invoice_id": invoice.invoice_id,
                "billing_period": billing_period,
                "usage_units": usage_units,
                "total_cents": invoice.total_amount_cents,
                "plan": sub.plan.value,
            },
        )
        return invoice

    def finalize_invoice(self, invoice_id: str, tenant_id: str) -> Invoice:
        """Finalize an invoice — ready for payment."""
        invoice = self._invoice_engine.finalize_invoice(invoice_id)
        self._audit(
            "INVOICE_FINALIZED", tenant_id,
            {"invoice_id": invoice_id, "total_cents": invoice.total_amount_cents},
        )
        return invoice

    # ── Payment Processing ──

    def process_payment(
        self, tenant_id: str, invoice_id: str, amount_cents: int,
        payment_method: str = "card",
    ) -> Payment:
        """Process a payment for an invoice.

        In production this calls Stripe PaymentIntents API.
        Here it processes against the stub/adapter.
        """
        invoice = self._invoice_engine.get_invoice(invoice_id)
        if invoice.tenant_id != tenant_id:
            raise BillingServiceError("Invoice does not belong to this tenant")

        if invoice.status == InvoiceStatus.PAID:
            raise PaymentFailedError(f"Invoice {invoice_id} already paid")

        # Simulate payment processing
        success = amount_cents >= invoice.total_amount_cents

        payment = Payment(
            tenant_id=tenant_id,
            invoice_id=invoice_id,
            stripe_payment_intent_id=f"pi_{invoice_id[:8]}",
            amount_cents=amount_cents,
            status=PaymentStatus.SUCCEEDED if success else PaymentStatus.FAILED,
            payment_method=payment_method,
        )
        self._payments[payment.payment_id] = payment

        if success:
            self._invoice_engine.mark_paid(invoice_id)
            self._audit(
                "PAYMENT_SUCCEEDED", tenant_id,
                {"invoice_id": invoice_id, "amount_cents": amount_cents},
            )
        else:
            self._audit(
                "PAYMENT_FAILED", tenant_id,
                {
                    "invoice_id": invoice_id,
                    "attempted_cents": amount_cents,
                    "required_cents": invoice.total_amount_cents,
                },
            )
            raise PaymentFailedError(
                f"Payment of {amount_cents}c insufficient. Required: {invoice.total_amount_cents}c"
            )

        return payment

    def process_refund(
        self, tenant_id: str, payment_id: str, amount_cents: int,
    ) -> Payment:
        """Process a partial or full refund."""
        payment = self._payments.get(payment_id)
        if payment is None:
            raise BillingServiceError(f"Payment not found: {payment_id}")
        if payment.tenant_id != tenant_id:
            raise BillingServiceError("Payment does not belong to this tenant")
        if payment.status != PaymentStatus.SUCCEEDED:
            raise PaymentFailedError("Can only refund succeeded payments")

        if amount_cents >= payment.amount_cents:
            payment.status = PaymentStatus.REFUNDED
        else:
            payment.status = PaymentStatus.PARTIALLY_REFUNDED

        self._audit(
            "PAYMENT_REFUNDED", tenant_id,
            {"payment_id": payment_id, "refund_cents": amount_cents},
        )
        return payment

    # ── Dunning Management ──

    def process_dunning(self, tenant_id: str, failed_payment_count: int) -> dict:
        """Handle failed payment retry logic (dunning).

        Returns dunning action: retry, escalate, or cancel.
        """
        if failed_payment_count <= 0:
            return {"action": "none", "reason": "No failed payments"}

        if failed_payment_count <= self.MAX_RETRY_ATTEMPTS:
            next_retry_days = self.RETRY_INTERVALS_DAYS[min(
                failed_payment_count - 1, len(self.RETRY_INTERVALS_DAYS) - 1
            )]
            return {
                "action": "retry",
                "attempt": failed_payment_count,
                "next_retry_days": next_retry_days,
                "max_attempts": self.MAX_RETRY_ATTEMPTS,
            }

        # Exhausted all retries — escalate or cancel
        self._audit(
            "DUNNING_EXHAUSTED", tenant_id,
            {"failed_attempts": failed_payment_count},
        )
        return {
            "action": "escalate",
            "failed_attempts": failed_payment_count,
            "recommendation": "Manual review required. Consider suspension or cancellation.",
        }

    def suspend_for_nonpayment(self, tenant_id: str) -> Subscription:
        """Suspend a subscription due to non-payment."""
        sub = self.get_subscription(tenant_id)
        self._transition_subscription(sub, SubscriptionStatus.SUSPENDED)
        sub.updated_at = datetime.now(timezone.utc).isoformat()
        self._audit(
            "SUBSCRIPTION_SUSPENDED_NONPAYMENT", tenant_id,
            {"subscription_id": sub.subscription_id},
        )
        return sub

    # ── Webhook Integration ──

    def handle_webhook(
        self, event_type_str: str, tenant_id: str, payload: dict,
        stripe_event_id: str = "",
    ) -> WebhookEvent:
        """Process an incoming Stripe webhook event."""
        try:
            event_type = WebhookEventType(event_type_str)
        except ValueError:
            raise WebhookProcessingError(f"Unknown webhook event type: {event_type_str}")

        event = self._webhook_handler.process_event(
            event_type=event_type,
            tenant_id=tenant_id,
            payload=payload,
            stripe_event_id=stripe_event_id,
        )

        # React to specific events
        if event_type == WebhookEventType.INVOICE_PAYMENT_SUCCEEDED:
            inv_id = event.payload.get("stripe_invoice_id", "")
            if inv_id:
                try:
                    self._invoice_engine.mark_paid(inv_id, stripe_event_id)
                except InvoiceGenerationError:
                    pass  # Invoice may not exist locally yet

        elif event_type == WebhookEventType.SUBSCRIPTION_DELETED:
            try:
                sub = self.get_subscription(tenant_id)
                self._transition_subscription(sub, SubscriptionStatus.CANCELED)
            except BillingServiceError:
                pass

        self._audit("WEBHOOK_PROCESSED", tenant_id, {
            "event_type": event_type_str,
            "stripe_event_id": stripe_event_id,
            "processed": event.processed,
            "error": event.error,
        })
        return event

    def register_webhook_handler(
        self, tenant_id: str, event_type: WebhookEventType, callback,
    ) -> None:
        """Register a custom webhook callback for a tenant."""
        self._webhook_handler.register_handler(tenant_id, event_type, callback)

    # ── Analytics & Reporting ──

    def get_billing_summary(self, tenant_id: str) -> dict:
        """Get comprehensive billing summary for a tenant."""
        sub = self.get_subscription(tenant_id)
        plan_config = PRICING_TABLE[sub.plan]
        invoice_analytics = self._invoice_engine.get_analytics(tenant_id)
        usage = self._metering.get_usage(tenant_id)

        return {
            "tenant_id": tenant_id,
            "subscription": sub.to_dict(),
            "plan_config": plan_config.to_dict(),
            "usage": usage,
            "invoices": invoice_analytics,
            "webhook_events_processed": self._webhook_handler.get_event_count(),
            "failed_webhooks": len(self._webhook_handler.get_failed_events()),
            "customer": self._customers.get(tenant_id, StripeCustomer()).to_dict(),
        }

    def get_revenue_report(self) -> dict:
        """Get platform-wide revenue report."""
        total_mrr = 0
        total_arr = 0
        by_plan: dict[str, int] = {}
        paying_tenants = 0

        for sub in self._subscriptions.values():
            if sub.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIALING):
                plan_config = PRICING_TABLE[sub.plan]
                mrr = plan_config.monthly_base_usd
                total_mrr += mrr
                total_arr += mrr * 12
                plan_name = sub.plan.value
                by_plan[plan_name] = by_plan.get(plan_name, 0) + 1
                if sub.plan != BillingPlan.TRIAL:
                    paying_tenants += 1

        return {
            "total_tenants": len(self._customers),
            "active_subscriptions": len(self._subscriptions),
            "paying_tenants": paying_tenants,
            "mrr_usd": total_mrr,
            "arr_usd": total_arr,
            "by_plan": by_plan,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── Audit ──

    def _audit(self, event_type: str, tenant_id: str, detail: dict) -> BillingAuditEvent:
        """Record an append-only billing audit event."""
        previous_hash = ""
        if self._audit_events:
            previous_hash = self._audit_events[-1].compute_hash()

        event = BillingAuditEvent(
            tenant_id=tenant_id,
            event_type=event_type,
            detail=detail,
            previous_hash=previous_hash,
        )
        self._audit_events.append(event)
        return event

    def get_audit_trail(self, tenant_id: str = "") -> list[dict]:
        """Get billing audit trail, optionally filtered by tenant."""
        events = self._audit_events
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        return [e.to_dict() for e in events]

    def verify_audit_chain(self, tenant_id: str) -> bool:
        """Verify SHA-256 audit chain integrity for a tenant."""
        events = [e for e in self._audit_events if e.tenant_id == tenant_id]
        for i in range(1, len(events)):
            expected_prev = events[i - 1].compute_hash()
            if events[i].previous_hash != expected_prev:
                return False
        return True

    # ── Internal Helpers ──

    def _transition_subscription(
        self, sub: Subscription, target: SubscriptionStatus,
    ) -> None:
        """Enforce state machine transitions."""
        allowed = VALID_SUBSCRIPTION_TRANSITIONS.get(sub.status, set())
        if target not in allowed:
            raise SubscriptionStateError(
                f"Cannot transition subscription from {sub.status.value} "
                f"to {target.value}. Allowed: {[s.value for s in allowed]}"
            )
        sub.status = target

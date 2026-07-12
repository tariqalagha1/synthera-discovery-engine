"""Webhook Handler — processes Stripe webhook events.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone

from synthera.enterprise.billing.billing_types import (
    BillingPlan,
    InvoiceStatus,
    PaymentStatus,
    SubscriptionStatus,
    WebhookEvent,
    WebhookEventType,
    WebhookProcessingError,
)


class WebhookHandler:
    """Processes Stripe webhook events into billing state transitions."""

    # Mapping of webhook event types to handlers
    EVENT_HANDLERS: dict[WebhookEventType, str] = {
        WebhookEventType.SUBSCRIPTION_CREATED: "_handle_subscription_created",
        WebhookEventType.SUBSCRIPTION_UPDATED: "_handle_subscription_updated",
        WebhookEventType.SUBSCRIPTION_DELETED: "_handle_subscription_deleted",
        WebhookEventType.INVOICE_PAYMENT_SUCCEEDED: "_handle_payment_succeeded",
        WebhookEventType.INVOICE_PAYMENT_FAILED: "_handle_payment_failed",
        WebhookEventType.INVOICE_FINALIZED: "_handle_invoice_finalized",
        WebhookEventType.CUSTOMER_CREATED: "_handle_customer_created",
        WebhookEventType.CUSTOMER_DELETED: "_handle_customer_deleted",
    }

    def __init__(self):
        self._events: list[WebhookEvent] = []
        self._handlers: dict = {}  # Per-tenant callback registry

    def register_handler(
        self, tenant_id: str, event_type: WebhookEventType, callback
    ) -> None:
        """Register a callback for a specific tenant + event type."""
        key = (tenant_id, event_type)
        self._handlers[key] = callback

    def process_event(
        self,
        event_type: WebhookEventType,
        tenant_id: str,
        payload: dict,
        stripe_event_id: str = "",
    ) -> WebhookEvent:
        """Process a webhook event — validate, route, execute handler."""
        if not tenant_id:
            raise WebhookProcessingError("tenant_id is required")

        event = WebhookEvent(
            event_type=event_type,
            stripe_event_id=stripe_event_id,
            tenant_id=tenant_id,
            payload=payload,
            processed=False,
        )
        self._events.append(event)

        try:
            handler_name = self.EVENT_HANDLERS.get(event_type)
            if handler_name:
                handler = getattr(self, handler_name)
                handler(event, payload)
            event.processed = True
            event.processed_at = datetime.now(timezone.utc).isoformat()
        except Exception as exc:
            event.processed = False
            event.error = str(exc)

        # Call tenant-specific handler if registered
        key = (tenant_id, event_type)
        if key in self._handlers:
            try:
                self._handlers[key](event)
            except Exception:
                pass  # Tenant callback failures don't block core processing

        return event

    def _handle_subscription_created(self, event: WebhookEvent, payload: dict) -> None:
        """Subscription created — extract plan, customer, trial."""
        sub_data = payload.get("data", {}).get("object", {})
        event.payload["stripe_subscription_id"] = sub_data.get("id", "")
        event.payload["stripe_customer_id"] = sub_data.get("customer", "")
        event.payload["plan"] = self._extract_plan(sub_data)
        event.payload["status"] = sub_data.get("status", "trialing")
        trial_end = sub_data.get("trial_end")
        if trial_end:
            event.payload["trial_end"] = trial_end

    def _handle_subscription_updated(self, event: WebhookEvent, payload: dict) -> None:
        """Subscription updated — plan change, status change."""
        sub_data = payload.get("data", {}).get("object", {})
        event.payload["stripe_subscription_id"] = sub_data.get("id", "")
        event.payload["status"] = sub_data.get("status", "")
        event.payload["cancel_at_period_end"] = sub_data.get("cancel_at_period_end", False)
        # Detect plan change
        prev = payload.get("data", {}).get("previous_attributes", {})
        if "items" in prev:
            event.payload["plan_changed"] = True

    def _handle_subscription_deleted(self, event: WebhookEvent, payload: dict) -> None:
        """Subscription deleted — customer churned."""
        sub_data = payload.get("data", {}).get("object", {})
        event.payload["stripe_subscription_id"] = sub_data.get("id", "")

    def _handle_payment_succeeded(self, event: WebhookEvent, payload: dict) -> None:
        """Payment succeeded — invoice paid."""
        inv_data = payload.get("data", {}).get("object", {})
        event.payload["stripe_invoice_id"] = inv_data.get("id", "")
        event.payload["amount_paid"] = inv_data.get("amount_paid", 0)
        event.payload["payment_intent_id"] = inv_data.get("payment_intent", "")

    def _handle_payment_failed(self, event: WebhookEvent, payload: dict) -> None:
        """Payment failed — dunning required."""
        inv_data = payload.get("data", {}).get("object", {})
        event.payload["stripe_invoice_id"] = inv_data.get("id", "")
        event.payload["attempt_count"] = inv_data.get("attempt_count", 1)
        event.payload["next_payment_attempt"] = inv_data.get("next_payment_attempt")

    def _handle_invoice_finalized(self, event: WebhookEvent, payload: dict) -> None:
        """Invoice finalized — ready for payment."""
        inv_data = payload.get("data", {}).get("object", {})
        event.payload["stripe_invoice_id"] = inv_data.get("id", "")
        event.payload["total"] = inv_data.get("total", 0)

    def _handle_customer_created(self, event: WebhookEvent, payload: dict) -> None:
        """Customer created in Stripe."""
        cust_data = payload.get("data", {}).get("object", {})
        event.payload["stripe_customer_id"] = cust_data.get("id", "")
        event.payload["email"] = cust_data.get("email", "")

    def _handle_customer_deleted(self, event: WebhookEvent, payload: dict) -> None:
        """Customer deleted in Stripe."""
        cust_data = payload.get("data", {}).get("object", {})
        event.payload["stripe_customer_id"] = cust_data.get("id", "")

    def _extract_plan(self, sub_data: dict) -> str:
        """Extract plan name from subscription data."""
        items = sub_data.get("items", {}).get("data", [])
        if items:
            price = items[0].get("price", {})
            return price.get("nickname", price.get("id", "unknown"))
        return "unknown"

    def get_events(self, tenant_id: str = "") -> list[WebhookEvent]:
        """Get processed webhook events, optionally filtered by tenant."""
        if tenant_id:
            return [e for e in self._events if e.tenant_id == tenant_id]
        return list(self._events)

    def get_event_count(self, event_type: WebhookEventType | None = None) -> int:
        """Count processed events, optionally filtered by type."""
        if event_type:
            return sum(1 for e in self._events if e.event_type == event_type)
        return len(self._events)

    def get_failed_events(self) -> list[WebhookEvent]:
        """Get all events that failed processing."""
        return [e for e in self._events if not e.processed and e.error]

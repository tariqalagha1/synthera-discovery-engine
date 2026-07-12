"""Billing Integration — Stripe-backed recurring revenue collection.

Pattern I enterprise operational service. No control plane changes.
No schema modifications. No architecture redesign.

Composes: UsageMeteringService → Stripe → InvoiceEngine → WebhookHandler → Audit.
"""

from synthera.enterprise.billing.billing_types import (
    BillingPlan,
    InvoiceStatus,
    PaymentStatus,
    SubscriptionStatus,
    WebhookEventType,
    BillingPlanConfig,
    Subscription,
    Invoice,
    Payment,
    StripeCustomer,
    WebhookEvent,
    BillingAuditEvent,
    BillingServiceError,
    SubscriptionStateError,
    PaymentFailedError,
    VALID_SUBSCRIPTION_TRANSITIONS,
    PRICING_TABLE,
)
from synthera.enterprise.billing.invoice_engine import InvoiceEngine
from synthera.enterprise.billing.webhook_handler import WebhookHandler
from synthera.enterprise.billing.billing_service import BillingService

__all__ = [
    # Types
    "BillingPlan",
    "InvoiceStatus",
    "PaymentStatus",
    "SubscriptionStatus",
    "WebhookEventType",
    "BillingPlanConfig",
    "Subscription",
    "Invoice",
    "Payment",
    "StripeCustomer",
    "WebhookEvent",
    "BillingAuditEvent",
    "BillingServiceError",
    "SubscriptionStateError",
    "PaymentFailedError",
    "VALID_SUBSCRIPTION_TRANSITIONS",
    # Engines
    "InvoiceEngine",
    "WebhookHandler",
    # Service
    "BillingService",
]

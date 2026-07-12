"""Billing Types — shared enums, dataclasses, and state machine.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


# ── Billing Plans ──

class BillingPlan(str, Enum):
    """Subscription plans mapped from TenantTier + pricing model."""
    TRIAL = "TRIAL"                    # 30-day free trial, limited quotas
    ACADEMIC = "ACADEMIC"              # Discounted, non-commercial use
    PROFESSIONAL = "PROFESSIONAL"      # Standard commercial
    ENTERPRISE = "ENTERPRISE"          # Custom pricing, highest quotas
    PAY_AS_YOU_GO = "PAY_AS_YOU_GO"   # Usage-based only, no base subscription


@dataclass
class BillingPlanConfig:
    """Pricing configuration per plan tier."""
    plan: BillingPlan = BillingPlan.TRIAL
    monthly_base_usd: int = 0            # Base subscription fee in USD
    included_usage_units: int = 1000      # Units included in base fee
    overage_unit_price_cents: int = 10    # Cents per usage unit beyond included
    trial_days: int = 30
    max_workflows_per_month: int = 50
    max_users: int = 5
    annual_discount_pct: int = 0          # Discount for annual billing

    def to_dict(self) -> dict:
        return {
            "plan": self.plan.value,
            "monthly_base_usd": self.monthly_base_usd,
            "included_usage_units": self.included_usage_units,
            "overage_unit_price_cents": self.overage_unit_price_cents,
            "trial_days": self.trial_days,
            "max_workflows_per_month": self.max_workflows_per_month,
            "max_users": self.max_users,
            "annual_discount_pct": self.annual_discount_pct,
        }


# ── Pricing Table ──

PRICING_TABLE: dict[BillingPlan, BillingPlanConfig] = {
    BillingPlan.TRIAL: BillingPlanConfig(
        plan=BillingPlan.TRIAL,
        monthly_base_usd=0,
        included_usage_units=500,
        overage_unit_price_cents=0,
        trial_days=30,
        max_workflows_per_month=10,
        max_users=3,
    ),
    BillingPlan.ACADEMIC: BillingPlanConfig(
        plan=BillingPlan.ACADEMIC,
        monthly_base_usd=2500,
        included_usage_units=5000,
        overage_unit_price_cents=5,
        trial_days=0,
        max_workflows_per_month=200,
        max_users=25,
        annual_discount_pct=15,
    ),
    BillingPlan.PROFESSIONAL: BillingPlanConfig(
        plan=BillingPlan.PROFESSIONAL,
        monthly_base_usd=5000,
        included_usage_units=10000,
        overage_unit_price_cents=8,
        trial_days=0,
        max_workflows_per_month=500,
        max_users=50,
        annual_discount_pct=10,
    ),
    BillingPlan.ENTERPRISE: BillingPlanConfig(
        plan=BillingPlan.ENTERPRISE,
        monthly_base_usd=16667,            # $200K/year
        included_usage_units=50000,
        overage_unit_price_cents=5,
        trial_days=0,
        max_workflows_per_month=5000,
        max_users=500,
        annual_discount_pct=20,
    ),
    BillingPlan.PAY_AS_YOU_GO: BillingPlanConfig(
        plan=BillingPlan.PAY_AS_YOU_GO,
        monthly_base_usd=0,
        included_usage_units=0,
        overage_unit_price_cents=12,
        trial_days=0,
        max_workflows_per_month=100,
        max_users=10,
    ),
}


# ── Subscription State Machine ──

class SubscriptionStatus(str, Enum):
    TRIALING = "TRIALING"
    ACTIVE = "ACTIVE"
    PAST_DUE = "PAST_DUE"
    CANCELED = "CANCELED"
    EXPIRED = "EXPIRED"
    SUSPENDED = "SUSPENDED"


VALID_SUBSCRIPTION_TRANSITIONS: dict[SubscriptionStatus, set[SubscriptionStatus]] = {
    SubscriptionStatus.TRIALING: {SubscriptionStatus.ACTIVE, SubscriptionStatus.EXPIRED,
                                   SubscriptionStatus.CANCELED},
    SubscriptionStatus.ACTIVE: {SubscriptionStatus.PAST_DUE, SubscriptionStatus.CANCELED,
                                 SubscriptionStatus.SUSPENDED},
    SubscriptionStatus.PAST_DUE: {SubscriptionStatus.ACTIVE, SubscriptionStatus.CANCELED,
                                   SubscriptionStatus.SUSPENDED},
    SubscriptionStatus.CANCELED: set(),
    SubscriptionStatus.EXPIRED: {SubscriptionStatus.ACTIVE},
    SubscriptionStatus.SUSPENDED: {SubscriptionStatus.ACTIVE, SubscriptionStatus.CANCELED},
}


class InvoiceStatus(str, Enum):
    DRAFT = "DRAFT"
    OPEN = "OPEN"
    PAID = "PAID"
    VOID = "VOID"
    UNCOLLECTIBLE = "UNCOLLECTIBLE"


class PaymentStatus(str, Enum):
    PENDING = "PENDING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"


class WebhookEventType(str, Enum):
    SUBSCRIPTION_CREATED = "customer.subscription.created"
    SUBSCRIPTION_UPDATED = "customer.subscription.updated"
    SUBSCRIPTION_DELETED = "customer.subscription.deleted"
    INVOICE_PAYMENT_SUCCEEDED = "invoice.payment_succeeded"
    INVOICE_PAYMENT_FAILED = "invoice.payment_failed"
    INVOICE_FINALIZED = "invoice.finalized"
    PAYMENT_INTENT_SUCCEEDED = "payment_intent.succeeded"
    PAYMENT_INTENT_FAILED = "payment_intent.payment_failed"
    CUSTOMER_CREATED = "customer.created"
    CUSTOMER_DELETED = "customer.deleted"


# ── Core Entities ──

@dataclass
class StripeCustomer:
    """Tenant-to-Stripe customer mapping."""
    customer_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    stripe_customer_id: str = ""       # Stripe's `cus_xxx` ID
    email: str = ""
    name: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "customer_id": self.customer_id,
            "tenant_id": self.tenant_id,
            "stripe_customer_id": self.stripe_customer_id,
            "email": self.email,
            "name": self.name,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }


@dataclass
class Subscription:
    """Active billing subscription."""
    subscription_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    stripe_subscription_id: str = ""
    stripe_customer_id: str = ""
    plan: BillingPlan = BillingPlan.TRIAL
    status: SubscriptionStatus = SubscriptionStatus.TRIALING
    current_period_start: str = ""
    current_period_end: str = ""
    trial_end: str = ""
    cancel_at_period_end: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "subscription_id": self.subscription_id,
            "tenant_id": self.tenant_id,
            "stripe_subscription_id": self.stripe_subscription_id,
            "stripe_customer_id": self.stripe_customer_id,
            "plan": self.plan.value,
            "status": self.status.value,
            "current_period_start": self.current_period_start,
            "current_period_end": self.current_period_end,
            "trial_end": self.trial_end,
            "cancel_at_period_end": self.cancel_at_period_end,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "metadata": self.metadata,
        }


@dataclass
class Invoice:
    """Billing invoice — generated from metering data."""
    invoice_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    subscription_id: str = ""
    stripe_invoice_id: str = ""
    billing_period: str = ""            # "2026-07"
    status: InvoiceStatus = InvoiceStatus.DRAFT
    base_amount_cents: int = 0          # Base subscription fee
    usage_units_consumed: int = 0
    usage_amount_cents: int = 0         # Overage charges
    total_amount_cents: int = 0
    currency: str = "usd"
    due_date: str = ""
    paid_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    line_items: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "invoice_id": self.invoice_id,
            "tenant_id": self.tenant_id,
            "subscription_id": self.subscription_id,
            "stripe_invoice_id": self.stripe_invoice_id,
            "billing_period": self.billing_period,
            "status": self.status.value,
            "base_amount_cents": self.base_amount_cents,
            "usage_units_consumed": self.usage_units_consumed,
            "usage_amount_cents": self.usage_amount_cents,
            "total_amount_cents": self.total_amount_cents,
            "currency": self.currency,
            "due_date": self.due_date,
            "paid_at": self.paid_at,
            "created_at": self.created_at,
            "line_items": self.line_items,
        }


@dataclass
class Payment:
    """Payment record for an invoice."""
    payment_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    invoice_id: str = ""
    stripe_payment_intent_id: str = ""
    amount_cents: int = 0
    status: PaymentStatus = PaymentStatus.PENDING
    payment_method: str = ""            # "card", "bank_transfer", etc.
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "payment_id": self.payment_id,
            "tenant_id": self.tenant_id,
            "invoice_id": self.invoice_id,
            "stripe_payment_intent_id": self.stripe_payment_intent_id,
            "amount_cents": self.amount_cents,
            "status": self.status.value,
            "payment_method": self.payment_method,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }


@dataclass
class WebhookEvent:
    """Processed Stripe webhook event."""
    event_id: str = field(default_factory=lambda: str(uuid4()))
    event_type: WebhookEventType = WebhookEventType.SUBSCRIPTION_CREATED
    stripe_event_id: str = ""
    tenant_id: str = ""
    payload: dict = field(default_factory=dict)
    processed: bool = False
    error: str = ""
    received_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    processed_at: str = ""

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "stripe_event_id": self.stripe_event_id,
            "tenant_id": self.tenant_id,
            "payload": self.payload,
            "processed": self.processed,
            "error": self.error,
            "received_at": self.received_at,
            "processed_at": self.processed_at,
        }


@dataclass
class BillingAuditEvent:
    """Append-only billing audit event."""
    event_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    event_type: str = ""
    detail: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    previous_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "tenant_id": self.tenant_id,
            "event_type": self.event_type,
            "detail": self.detail,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
        }

    def compute_hash(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, default=str)
        return hashlib.sha256(payload.encode()).hexdigest()


# ── Exception Hierarchy ──

class BillingServiceError(Exception):
    """Base billing exception."""
    pass


class SubscriptionStateError(BillingServiceError):
    """Invalid subscription state transition."""
    pass


class PaymentFailedError(BillingServiceError):
    """Payment processing failure."""
    pass


class InvoiceGenerationError(BillingServiceError):
    """Invoice generation failure."""
    pass


class WebhookProcessingError(BillingServiceError):
    """Webhook processing failure."""
    pass

"""Invoice Engine — generates invoices from metering data and billing plans.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta

from synthera.enterprise.billing.billing_types import (
    BillingPlan,
    BillingPlanConfig,
    Invoice,
    InvoiceStatus,
    InvoiceGenerationError,
    PRICING_TABLE,
)


class InvoiceEngine:
    """Generates invoices from metering data against plan pricing."""

    def __init__(self):
        self._invoices: dict[str, Invoice] = {}

    def generate_invoice(
        self,
        tenant_id: str,
        subscription_id: str,
        plan: BillingPlan,
        usage_units: int,
        billing_period: str | None = None,
        stripe_invoice_id: str = "",
    ) -> Invoice:
        """Generate an invoice from usage data against a billing plan.

        Args:
            tenant_id: Tenant being billed.
            subscription_id: Active subscription.
            plan: Billing plan determining pricing.
            usage_units: Total usage units consumed in the billing period.
            billing_period: YYYY-MM format. Defaults to current month.
            stripe_invoice_id: Stripe invoice ID if synced.

        Returns:
            Invoice with computed line items and totals.
        """
        if not tenant_id:
            raise InvoiceGenerationError("tenant_id is required")
        if not subscription_id:
            raise InvoiceGenerationError("subscription_id is required")
        if usage_units < 0:
            raise InvoiceGenerationError("usage_units cannot be negative")

        plan_config = PRICING_TABLE.get(plan)
        if plan_config is None:
            raise InvoiceGenerationError(f"Unknown billing plan: {plan}")

        if billing_period is None:
            billing_period = datetime.now(timezone.utc).strftime("%Y-%m")

        # Compute amounts
        base_amount_cents = plan_config.monthly_base_usd * 100
        included = plan_config.included_usage_units
        overage_units = max(0, usage_units - included)
        usage_amount_cents = overage_units * plan_config.overage_unit_price_cents
        total_amount_cents = base_amount_cents + usage_amount_cents

        # Build line items
        line_items = [
            {
                "description": f"{plan.value} Plan — Base Subscription",
                "quantity": 1,
                "unit_price_cents": base_amount_cents,
                "amount_cents": base_amount_cents,
            },
        ]
        if included > 0:
            line_items.append({
                "description": f"Included Usage ({included} units)",
                "quantity": min(usage_units, included),
                "unit_price_cents": 0,
                "amount_cents": 0,
            })
        if overage_units > 0:
            line_items.append({
                "description": f"Overage Usage ({overage_units} units @ ${plan_config.overage_unit_price_cents / 100:.2f}/unit)",
                "quantity": overage_units,
                "unit_price_cents": plan_config.overage_unit_price_cents,
                "amount_cents": usage_amount_cents,
            })

        due_date = (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%d")

        invoice = Invoice(
            tenant_id=tenant_id,
            subscription_id=subscription_id,
            stripe_invoice_id=stripe_invoice_id,
            billing_period=billing_period,
            status=InvoiceStatus.DRAFT,
            base_amount_cents=base_amount_cents,
            usage_units_consumed=usage_units,
            usage_amount_cents=usage_amount_cents,
            total_amount_cents=max(0, total_amount_cents),
            currency="usd",
            due_date=due_date,
            line_items=line_items,
        )
        self._invoices[invoice.invoice_id] = invoice
        return invoice

    def finalize_invoice(self, invoice_id: str) -> Invoice:
        """Finalize a draft invoice — transitions to OPEN."""
        inv = self._invoices.get(invoice_id)
        if inv is None:
            raise InvoiceGenerationError(f"Invoice not found: {invoice_id}")
        if inv.status != InvoiceStatus.DRAFT:
            raise InvoiceGenerationError(
                f"Cannot finalize invoice in status {inv.status.value}"
            )
        inv.status = InvoiceStatus.OPEN
        return inv

    def mark_paid(self, invoice_id: str, stripe_payment_id: str = "") -> Invoice:
        """Mark an open invoice as paid."""
        inv = self._invoices.get(invoice_id)
        if inv is None:
            raise InvoiceGenerationError(f"Invoice not found: {invoice_id}")
        if inv.status not in (InvoiceStatus.OPEN, InvoiceStatus.DRAFT):
            raise InvoiceGenerationError(
                f"Cannot mark invoice as paid from status {inv.status.value}"
            )
        inv.status = InvoiceStatus.PAID
        inv.paid_at = datetime.now(timezone.utc).isoformat()
        if stripe_payment_id:
            inv.stripe_invoice_id = stripe_payment_id
        return inv

    def void_invoice(self, invoice_id: str) -> Invoice:
        """Void an invoice."""
        inv = self._invoices.get(invoice_id)
        if inv is None:
            raise InvoiceGenerationError(f"Invoice not found: {invoice_id}")
        inv.status = InvoiceStatus.VOID
        return inv

    def get_invoice(self, invoice_id: str) -> Invoice:
        """Retrieve an invoice by ID."""
        inv = self._invoices.get(invoice_id)
        if inv is None:
            raise InvoiceGenerationError(f"Invoice not found: {invoice_id}")
        return inv

    def get_invoices_for_tenant(self, tenant_id: str) -> list[Invoice]:
        """Get all invoices for a tenant."""
        return [inv for inv in self._invoices.values() if inv.tenant_id == tenant_id]

    def get_analytics(self, tenant_id: str) -> dict:
        """Billing analytics for a tenant."""
        invoices = self.get_invoices_for_tenant(tenant_id)
        total_billed = sum(inv.total_amount_cents for inv in invoices)
        total_paid = sum(
            inv.total_amount_cents for inv in invoices
            if inv.status == InvoiceStatus.PAID
        )
        by_status = {}
        for inv in invoices:
            s = inv.status.value
            by_status[s] = by_status.get(s, 0) + 1

        return {
            "tenant_id": tenant_id,
            "total_invoices": len(invoices),
            "total_billed_cents": total_billed,
            "total_paid_cents": total_paid,
            "outstanding_cents": total_billed - total_paid,
            "by_status": by_status,
        }

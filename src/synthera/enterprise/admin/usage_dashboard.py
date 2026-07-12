"""Usage Dashboard — quota tracking, usage dashboards, and forecasts.

Tracks: storage usage, API usage, workflow usage, report exports,
active users, upload volume. Provides warnings, thresholds, and quota forecasts.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta
from typing import Any

from synthera.enterprise.metering import UsageMeteringService, UsageRecord, MeteringEvent
from synthera.enterprise.tenant import TenantService, Tenant

from .types import QuotaSnapshot, QuotaForecast


class UsageDashboard:
    """Tenant usage dashboard with quota tracking and forecasting.

    Wraps UsageMeteringService with quota snapshots and forward-looking forecasts.
    """

    # Thresholds for warnings
    WARNING_PCT = 80.0
    CRITICAL_PCT = 95.0

    def __init__(self, metering: UsageMeteringService, tenant_service: TenantService):
        self._metering = metering
        self._tenants = tenant_service

    # ── Quota Snapshots ──

    def get_quota_snapshot(self, tenant_id: str) -> QuotaSnapshot:
        """Get current quota snapshot for a tenant."""
        tenant = self._tenants.get(tenant_id)
        usage = self._metering.get_usage(tenant_id, since=datetime.utcnow() - timedelta(days=30))

        by_event = usage.get("by_event", {})
        return QuotaSnapshot(
            tenant_id=tenant_id,
            storage_used_mb=0,  # Would come from object storage in production
            storage_limit_mb=500,
            api_calls_used=by_event.get("API_CALL", 0),
            api_calls_limit=10000,
            workflows_used=by_event.get("WORKFLOW_COMPLETED", 0),
            workflows_limit=tenant.max_workflows_per_month,
            reports_exported=by_event.get("REPORT_GENERATED", 0),
            reports_limit=100,
            active_users=0,  # Tenant-actor scoped — populated from RBAC in production
            users_limit=tenant.max_users,
            upload_volume_mb=0,
            upload_limit_mb=500,
        )

    def get_all_quota_snapshots(self) -> dict[str, QuotaSnapshot]:
        """Get quota snapshots for all tenants."""
        return {
            t.tenant_id: self.get_quota_snapshot(t.tenant_id)
            for t in self._tenants.list_all()
        }

    # ── Quota Warnings ──

    def get_quota_warnings(self, tenant_id: str) -> dict[str, Any]:
        """Get quota warnings for a tenant — which resources are near limit."""
        snapshot = self.get_quota_snapshot(tenant_id)
        snap_dict = snapshot.to_dict()

        warnings = []
        critical = []
        for resource in ["storage", "api_calls", "workflows", "reports", "users", "upload"]:
            res = snap_dict.get(resource, {})
            pct = res.get("usage_pct", 0)
            if pct >= self.CRITICAL_PCT:
                critical.append({
                    "resource": resource,
                    "usage_pct": pct,
                    "used": res.get("used", 0),
                    "limit": res.get("limit", 0),
                    "severity": "CRITICAL",
                })
            elif pct >= self.WARNING_PCT:
                warnings.append({
                    "resource": resource,
                    "usage_pct": pct,
                    "used": res.get("used", 0),
                    "limit": res.get("limit", 0),
                    "severity": "WARNING",
                })

        return {
            "tenant_id": tenant_id,
            "snapshot": snap_dict,
            "warnings": warnings,
            "critical": critical,
            "any_warnings": len(warnings) > 0,
            "any_critical": len(critical) > 0,
        }

    def get_all_quota_warnings(self) -> dict[str, Any]:
        """Get quota warnings across all tenants."""
        all_warnings = {}
        for tenant in self._tenants.list_all():
            tid = tenant.tenant_id
            w = self.get_quota_warnings(tid)
            if w["any_warnings"] or w["any_critical"]:
                all_warnings[tid] = w
        return {
            "total_tenants": len(list(self._tenants.list_all())),
            "tenants_with_warnings": len(all_warnings),
            "warnings": all_warnings,
        }

    # ── Usage Dashboards ──

    def get_usage_dashboard(self, tenant_id: str) -> dict[str, Any]:
        """Get a comprehensive usage dashboard for a tenant."""
        usage = self._metering.get_usage(tenant_id, since=datetime.utcnow() - timedelta(days=30))
        snapshot = self.get_quota_snapshot(tenant_id)
        warnings = self.get_quota_warnings(tenant_id)
        forecast = self.forecast_quota(tenant_id)

        return {
            "tenant_id": tenant_id,
            "period": "Last 30 days",
            "snapshot": snapshot.to_dict(),
            "usage_summary": usage,
            "warnings": warnings,
            "forecast": forecast.to_dict(),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def get_global_usage_dashboard(self) -> dict[str, Any]:
        """Get a cross-tenant usage dashboard."""
        tenants = self._tenants.list_all()
        tenant_dashboards = {}
        total_usage_units = 0

        for tenant in tenants:
            usage = self._metering.get_usage(tenant.tenant_id, since=datetime.utcnow() - timedelta(days=30))
            tenant_dashboards[tenant.tenant_id] = {
                "name": tenant.name,
                "tier": tenant.tier.value,
                "usage_units": usage.get("total_usage_units", 0),
                "workflows": usage.get("by_event", {}).get("WORKFLOW_COMPLETED", 0),
                "api_calls": usage.get("by_event", {}).get("API_CALL", 0),
            }
            total_usage_units += usage.get("total_usage_units", 0)

        return {
            "total_tenants": len(tenants),
            "total_usage_units": total_usage_units,
            "by_tenant": tenant_dashboards,
            "by_tier": {
                tier.value: sum(
                    d["usage_units"] for d in tenant_dashboards.values()
                    if d["tier"] == tier.value
                )
                for tier in {t.tier for t in tenants}
            },
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── Quota Forecasting ──

    def forecast_quota(self, tenant_id: str, days_to_forecast: int = 30) -> QuotaForecast:
        """Forecast quota exhaustion based on current usage trends."""
        tenant = self._tenants.get(tenant_id)

        # Get historical usage to compute trends
        current = self._metering.get_usage(tenant_id, since=datetime.utcnow() - timedelta(days=7))
        prior = self._metering.get_usage(
            tenant_id,
            since=datetime.utcnow() - timedelta(days=14),
        )

        by_event_current = current.get("by_event", {})
        by_event_prior = prior.get("by_event", {})

        # Daily rates (difference between 14-day and 7-day windows)
        wf_current = by_event_current.get("WORKFLOW_COMPLETED", 0)
        wf_prior = by_event_prior.get("WORKFLOW_COMPLETED", 0)
        wf_daily = max(0, (wf_prior - wf_current) / 7) if wf_prior > wf_current else max(1, wf_current / 7)

        api_current = by_event_current.get("API_CALL", 0)
        api_prior = by_event_prior.get("API_CALL", 0)
        api_daily = max(0, (api_prior - api_current) / 7) if api_prior > api_current else max(1, api_current / 7)

        # Default limits
        wf_limit = tenant.max_workflows_per_month
        api_limit = 10000

        forecast = QuotaForecast(tenant_id=tenant_id)

        # Workflow forecast
        wf_used = wf_current
        if wf_daily > 0 and wf_used < wf_limit:
            days_until_wf = int((wf_limit - wf_used) / wf_daily)
            forecast.days_until_workflow_limit = max(0, days_until_wf)
        else:
            forecast.days_until_workflow_limit = None

        # API forecast
        api_used = api_current
        if api_daily > 0 and api_used < api_limit:
            days_until_api = int((api_limit - api_used) / api_daily)
            forecast.days_until_api_limit = max(0, days_until_api)
        else:
            forecast.days_until_api_limit = None

        # Find soonest overage
        overage_dates = []
        if forecast.days_until_workflow_limit is not None:
            overage_dates.append(forecast.days_until_workflow_limit)
        if forecast.days_until_api_limit is not None:
            overage_dates.append(forecast.days_until_api_limit)

        if overage_dates:
            min_days = min(overage_dates)
            forecast.projected_overage_date = (
                datetime.now(timezone.utc) + timedelta(days=min_days)
            ).isoformat()

            # Recommendations
            if min_days <= 7:
                forecast.recommended_action = (
                    f"Quota exhaustion projected in {min_days} days. "
                    "Immediate tier upgrade or quota increase recommended."
                )
            elif min_days <= 30:
                forecast.recommended_action = (
                    f"Quota exhaustion projected in {min_days} days. "
                    "Plan tier upgrade within the next billing cycle."
                )
            else:
                forecast.recommended_action = (
                    f"Quota exhaustion projected in {min_days} days. "
                    "No urgent action required."
                )
        else:
            forecast.projected_overage_date = ""
            forecast.recommended_action = "No quota exhaustion projected. Usage is within limits."

        return forecast

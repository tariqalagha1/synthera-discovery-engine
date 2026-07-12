"""Admin Console — P1-001 Administrative Console and Tenant Operations.

Unified admin console for tenant lifecycle management, workspace operations,
user management, quota monitoring, health scoring, and support tooling.

Modules:
- types: Shared enums and dataclasses
- tenant_health_monitor: Health scoring, risk flags, recommendations
- tenant_dashboard: Tenant lifecycle management
- workspace_dashboard: Workspace operations
- usage_dashboard: Quota tracking, usage dashboards, forecasts
- support_toolkit: Diagnostics, audit lookup, support snapshots
- admin_console_service: Unified orchestrator
"""

from .types import (
    HealthGrade, RiskFlag, TenantOperation, SubscriptionTier,
    QuotaSnapshot, QuotaForecast, TenantHealthReport,
    SupportSnapshot, AdminAuditEvent,
)
from .tenant_health_monitor import TenantHealthMonitor
from .tenant_dashboard import TenantDashboard, TenantDashboardError
from .workspace_dashboard import WorkspaceDashboard, WorkspaceDashboardError
from .usage_dashboard import UsageDashboard
from .support_toolkit import SupportToolkit
from .admin_console_service import AdminConsoleService

__all__ = [
    "HealthGrade", "RiskFlag", "TenantOperation", "SubscriptionTier",
    "QuotaSnapshot", "QuotaForecast", "TenantHealthReport",
    "SupportSnapshot", "AdminAuditEvent",
    "TenantHealthMonitor",
    "TenantDashboard", "TenantDashboardError",
    "WorkspaceDashboard", "WorkspaceDashboardError",
    "UsageDashboard",
    "SupportToolkit",
    "AdminConsoleService",
]

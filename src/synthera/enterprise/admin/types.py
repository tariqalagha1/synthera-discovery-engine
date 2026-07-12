"""Admin Console Types — shared enums and dataclasses.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


# ── Health ──

class HealthGrade(str, Enum):
    HEALTHY = "HEALTHY"
    AT_RISK = "AT_RISK"
    DEGRADED = "DEGRADED"
    CRITICAL = "CRITICAL"


class RiskFlag(str, Enum):
    USAGE_SPIKE = "USAGE_SPIKE"
    QUOTA_APPROACHING = "QUOTA_APPROACHING"
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    WORKFLOW_FAILURE_RATE_HIGH = "WORKFLOW_FAILURE_RATE_HIGH"
    QUEUE_BACKLOG = "QUEUE_BACKLOG"
    SLA_BREACH = "SLA_BREACH"
    STORAGE_GROWTH_ANOMALOUS = "STORAGE_GROWTH_ANOMALOUS"
    INACTIVE_TENANT = "INACTIVE_TENANT"
    SOURCE_HEALTH_DEGRADED = "SOURCE_HEALTH_DEGRADED"
    SUPPORT_INCIDENT_OPEN = "SUPPORT_INCIDENT_OPEN"
    SECURITY_ANOMALY = "SECURITY_ANOMALY"


# ── Tenant Lifecycle ──

class TenantOperation(str, Enum):
    CREATE = "CREATE"
    SUSPEND = "SUSPEND"
    REACTIVATE = "REACTIVATE"
    ARCHIVE = "ARCHIVE"
    UPDATE_QUOTA = "UPDATE_QUOTA"
    UPDATE_SUBSCRIPTION = "UPDATE_SUBSCRIPTION"


class SubscriptionTier(str, Enum):
    ENTERPRISE = "ENTERPRISE"
    PROFESSIONAL = "PROFESSIONAL"
    ACADEMIC = "ACADEMIC"
    TRIAL = "TRIAL"


# ── Quota ──

@dataclass
class QuotaSnapshot:
    tenant_id: str = ""
    storage_used_mb: float = 0.0
    storage_limit_mb: float = 500.0
    api_calls_used: int = 0
    api_calls_limit: int = 10000
    workflows_used: int = 0
    workflows_limit: int = 50
    reports_exported: int = 0
    reports_limit: int = 100
    active_users: int = 0
    users_limit: int = 10
    upload_volume_mb: float = 0.0
    upload_limit_mb: float = 500.0
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "tenant_id": self.tenant_id,
            "storage": {
                "used_mb": self.storage_used_mb,
                "limit_mb": self.storage_limit_mb,
                "usage_pct": round(self.storage_used_mb / max(self.storage_limit_mb, 1) * 100, 1),
            },
            "api_calls": {
                "used": self.api_calls_used,
                "limit": self.api_calls_limit,
                "usage_pct": round(self.api_calls_used / max(self.api_calls_limit, 1) * 100, 1),
            },
            "workflows": {
                "used": self.workflows_used,
                "limit": self.workflows_limit,
                "usage_pct": round(self.workflows_used / max(self.workflows_limit, 1) * 100, 1),
            },
            "reports": {
                "exported": self.reports_exported,
                "limit": self.reports_limit,
                "usage_pct": round(self.reports_exported / max(self.reports_limit, 1) * 100, 1),
            },
            "users": {
                "active": self.active_users,
                "limit": self.users_limit,
                "usage_pct": round(self.active_users / max(self.users_limit, 1) * 100, 1),
            },
            "upload": {
                "volume_mb": self.upload_volume_mb,
                "limit_mb": self.upload_limit_mb,
                "usage_pct": round(self.upload_volume_mb / max(self.upload_limit_mb, 1) * 100, 1),
            },
            "timestamp": self.timestamp,
        }


@dataclass
class QuotaForecast:
    tenant_id: str = ""
    days_until_storage_full: int | None = None
    days_until_api_limit: int | None = None
    days_until_workflow_limit: int | None = None
    days_until_user_limit: int | None = None
    projected_overage_date: str = ""
    recommended_action: str = ""

    def to_dict(self) -> dict:
        return {
            "tenant_id": self.tenant_id,
            "days_until_storage_full": self.days_until_storage_full,
            "days_until_api_limit": self.days_until_api_limit,
            "days_until_workflow_limit": self.days_until_workflow_limit,
            "days_until_user_limit": self.days_until_user_limit,
            "projected_overage_date": self.projected_overage_date,
            "recommended_action": self.recommended_action,
        }


# ── Health ──

@dataclass
class TenantHealthReport:
    tenant_id: str = ""
    health_grade: HealthGrade = HealthGrade.HEALTHY
    health_score: float = 100.0
    active_workflows: int = 0
    workflow_success_rate: float = 100.0
    queue_backlog: int = 0
    sla_compliance_pct: float = 100.0
    storage_growth_mb_per_day: float = 0.0
    source_health_ok: bool = True
    open_support_incidents: int = 0
    risk_flags: list[RiskFlag] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "tenant_id": self.tenant_id,
            "health_grade": self.health_grade.value,
            "health_score": self.health_score,
            "active_workflows": self.active_workflows,
            "workflow_success_rate": self.workflow_success_rate,
            "queue_backlog": self.queue_backlog,
            "sla_compliance_pct": self.sla_compliance_pct,
            "storage_growth_mb_per_day": self.storage_growth_mb_per_day,
            "source_health_ok": self.source_health_ok,
            "open_support_incidents": self.open_support_incidents,
            "risk_flags": [rf.value for rf in self.risk_flags],
            "recommendations": self.recommendations,
            "generated_at": self.generated_at,
        }


# ── Support ──

@dataclass
class SupportSnapshot:
    snapshot_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    generated_by: str = ""
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    tenant_info: dict = field(default_factory=dict)
    workspace_info: list[dict] = field(default_factory=list)
    user_info: list[dict] = field(default_factory=list)
    usage_summary: dict = field(default_factory=dict)
    health_report: dict = field(default_factory=dict)
    recent_audit_events: list[dict] = field(default_factory=list)
    workflow_status: list[dict] = field(default_factory=list)
    export_history: list[dict] = field(default_factory=list)
    issue_notes: str = ""
    snapshot_hash: str = ""

    def compute_hash(self) -> str:
        payload = json.dumps({
            "snapshot_id": self.snapshot_id,
            "tenant_id": self.tenant_id,
            "generated_at": self.generated_at,
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()[:16]

    def seal(self) -> None:
        self.snapshot_hash = self.compute_hash()

    def to_dict(self) -> dict:
        return {
            "snapshot_id": self.snapshot_id,
            "tenant_id": self.tenant_id,
            "generated_by": self.generated_by,
            "generated_at": self.generated_at,
            "tenant_info": self.tenant_info,
            "workspace_info": self.workspace_info,
            "user_info": self.user_info,
            "usage_summary": self.usage_summary,
            "health_report": self.health_report,
            "recent_audit_events": self.recent_audit_events,
            "workflow_status": self.workflow_status,
            "export_history": self.export_history,
            "issue_notes": self.issue_notes,
            "snapshot_hash": self.snapshot_hash,
        }


# ── Audit ──

@dataclass
class AdminAuditEvent:
    event_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    admin_user: str = ""
    operation: str = ""
    target: str = ""
    detail: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "tenant_id": self.tenant_id,
            "admin_user": self.admin_user,
            "operation": self.operation,
            "target": self.target,
            "detail": self.detail,
            "timestamp": self.timestamp,
        }

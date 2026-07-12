"""Support Toolkit — tenant diagnostics, audit lookup, workflow tracing,
export history, issue investigation, support snapshots.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from .types import SupportSnapshot, AdminAuditEvent


class SupportToolkit:
    """Support investigation toolkit for admin users.

    Provides diagnostic tools: tenant snapshots, audit lookups,
    workflow tracing, export history, and issue investigation.
    """

    def __init__(self):
        self._snapshots: dict[str, SupportSnapshot] = {}
        self._investigation_log: list[AdminAuditEvent] = []

    # ── Support Snapshots ──

    def create_snapshot(
        self, tenant_id: str, generated_by: str,
        tenant_info: dict | None = None,
        workspace_info: list[dict] | None = None,
        user_info: list[dict] | None = None,
        usage_summary: dict | None = None,
        health_report: dict | None = None,
        recent_audit_events: list[dict] | None = None,
        workflow_status: list[dict] | None = None,
        export_history: list[dict] | None = None,
        issue_notes: str = "",
    ) -> SupportSnapshot:
        """Create a comprehensive support snapshot for a tenant.

        Combines data from all dashboards into one investigation artifact.
        """
        snapshot = SupportSnapshot(
            tenant_id=tenant_id,
            generated_by=generated_by,
            tenant_info=tenant_info or {},
            workspace_info=workspace_info or [],
            user_info=user_info or [],
            usage_summary=usage_summary or {},
            health_report=health_report or {},
            recent_audit_events=recent_audit_events or [],
            workflow_status=workflow_status or [],
            export_history=export_history or [],
            issue_notes=issue_notes,
        )
        snapshot.seal()
        self._snapshots[snapshot.snapshot_id] = snapshot

        self._investigation_log.append(AdminAuditEvent(
            tenant_id=tenant_id,
            admin_user=generated_by,
            operation="CREATE_SNAPSHOT",
            target=snapshot.snapshot_id,
            detail={"issue_notes": issue_notes},
        ))
        return snapshot

    def get_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        """Retrieve a support snapshot by ID."""
        snap = self._snapshots.get(snapshot_id)
        if snap is None:
            raise KeyError(f"Snapshot {snapshot_id} not found")
        return snap.to_dict()

    def list_snapshots(self, tenant_id: str = "") -> list[dict[str, Any]]:
        """List all snapshots, optionally filtered by tenant."""
        snaps = list(self._snapshots.values())
        if tenant_id:
            snaps = [s for s in snaps if s.tenant_id == tenant_id]
        return [
            {
                "snapshot_id": s.snapshot_id,
                "tenant_id": s.tenant_id,
                "generated_by": s.generated_by,
                "generated_at": s.generated_at,
                "issue_notes": s.issue_notes,
                "snapshot_hash": s.snapshot_hash,
            }
            for s in sorted(snaps, key=lambda x: x.generated_at, reverse=True)
        ]

    # ── Tenant Diagnostics ──

    def run_diagnostics(self, tenant_id: str, admin_user: str,
                        tenant_info: dict, workspace_info: list[dict],
                        usage_summary: dict, health_report: dict) -> dict[str, Any]:
        """Run comprehensive tenant diagnostics."""
        issues: list[dict] = []
        findings: list[str] = []

        # Check tenant status
        if tenant_info.get("status") == "SUSPENDED":
            issues.append({
                "severity": "HIGH",
                "category": "tenant_status",
                "finding": "Tenant is suspended",
                "recommendation": "Review suspension reason and consider reactivation",
            })

        # Check workspace health
        archived_count = sum(1 for ws in workspace_info if ws.get("status") == "ARCHIVED")
        locked_count = sum(1 for ws in workspace_info if ws.get("status") == "LOCKED")
        if archived_count > 0:
            findings.append(f"{archived_count} archived workspace(s) — review for cleanup")
        if locked_count > 0:
            issues.append({
                "severity": "MEDIUM",
                "category": "workspace_locked",
                "finding": f"{locked_count} locked workspace(s)",
                "recommendation": "Investigate reason for lock and restore if appropriate",
            })

        # Check quota
        for resource, data in usage_summary.get("snapshot", {}).items():
            if isinstance(data, dict):
                pct = data.get("usage_pct", 0)
                if pct >= 95:
                    issues.append({
                        "severity": "HIGH",
                        "category": f"quota_{resource}",
                        "finding": f"{resource} quota at {pct}% — critical",
                        "recommendation": "Immediate quota increase or tier upgrade required",
                    })
                elif pct >= 80:
                    findings.append(f"{resource} quota at {pct}% — approaching limit")

        # Check health
        health_grade = health_report.get("health_grade", "HEALTHY")
        if health_grade in ("DEGRADED", "CRITICAL"):
            issues.append({
                "severity": "HIGH",
                "category": "health_grade",
                "finding": f"Tenant health grade is {health_grade}",
                "recommendation": "Review health recommendations and address risk flags",
            })

        # Log investigation
        self._investigation_log.append(AdminAuditEvent(
            tenant_id=tenant_id,
            admin_user=admin_user,
            operation="RUN_DIAGNOSTICS",
            target=tenant_id,
            detail={"issues_found": len(issues), "findings": len(findings)},
        ))

        return {
            "tenant_id": tenant_id,
            "run_by": admin_user,
            "run_at": datetime.now(timezone.utc).isoformat(),
            "issues": issues,
            "findings": findings,
            "total_issues": len(issues),
            "total_findings": len(findings),
            "needs_attention": len(issues) > 0,
        }

    # ── Audit Lookup ──

    def search_audit(self, tenant_id: str, query: str,
                     audit_events: list[dict]) -> list[dict]:
        """Search audit events by keyword."""
        query_lower = query.lower()
        results = []
        for event in audit_events:
            event_str = str(event).lower()
            if query_lower in event_str:
                results.append(event)
        return results[-50:]  # Limit to 50 most recent

    # ── Workflow Tracing ──

    def trace_workflow(self, workflow_id: str,
                       audit_events: list[dict]) -> dict[str, Any]:
        """Trace workflow execution through audit events."""
        workflow_events = [
            e for e in audit_events
            if workflow_id in str(e.get("detail", {})) or workflow_id in str(e)
        ]
        return {
            "workflow_id": workflow_id,
            "event_count": len(workflow_events),
            "events": workflow_events[-50:],
            "traced_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── Investigation Log ──

    def get_investigation_log(self, tenant_id: str = "") -> list[dict[str, Any]]:
        """Get the support investigation log."""
        events = self._investigation_log
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        return [e.to_dict() for e in events]

    # ── Support Audit ──

    def generate_support_audit(self) -> dict[str, Any]:
        """Generate the support_audit.json deliverable."""
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_snapshots": len(self._snapshots),
            "total_investigations": len(self._investigation_log),
            "snapshots": self.list_snapshots(),
            "investigations": [e.to_dict() for e in self._investigation_log],
            "by_tenant": {
                tid: {
                    "snapshots": len([s for s in self._snapshots.values() if s.tenant_id == tid]),
                    "investigations": len([e for e in self._investigation_log if e.tenant_id == tid]),
                }
                for tid in set(s.tenant_id for s in self._snapshots.values())
            },
        }

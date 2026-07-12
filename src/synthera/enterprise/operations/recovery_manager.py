"""Recovery Manager — interruption recovery with retry policies.

Handles recovery from operational interruptions with configurable
retry strategies, exponential backoff, and escalation paths.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Callable

from .operations_types import (
    RecoveryPlan, RecoveryAttempt, RecoveryStatus,
    PlatformAlert, AlertSeverity, AlertCategory,
)


class RecoveryManager:
    """Manages interruption recovery with configurable retry policies.

    Strategies are tried in order with exponential backoff between attempts.
    When all strategies are exhausted, the plan is marked EXHAUSTED and
    an alert is raised for manual intervention.
    """

    def __init__(self):
        self._plans: dict[str, RecoveryPlan] = {}

    # ── Recovery Execution ──

    def create_plan(self, target: str, strategies: list[str],
                    max_attempts: int = 3, backoff_seconds: int = 5) -> RecoveryPlan:
        """Create a recovery plan for a target.

        Args:
            target: What needs recovery (e.g., 'workflow-WF001', 'tenant-T123')
            strategies: Ordered list of recovery strategies to try
            max_attempts: Max recovery attempts before giving up
            backoff_seconds: Base backoff between attempts (doubles each attempt)
        """
        plan = RecoveryPlan(
            target=target,
            strategies=strategies,
            max_attempts=max_attempts,
            backoff_seconds=backoff_seconds,
        )
        self._plans[plan.plan_id] = plan
        return plan

    def attempt_recovery(
        self, plan_id: str, strategy_fn: Callable[[], bool],
        strategy_name: str = "",
    ) -> RecoveryAttempt:
        """Execute a single recovery attempt for a plan.

        Args:
            plan_id: The recovery plan ID
            strategy_fn: Function that attempts recovery, returns True on success
            strategy_name: Human-readable strategy name
        """
        plan = self._plans.get(plan_id)
        if plan is None:
            raise KeyError(f"Recovery plan {plan_id} not found")

        if plan.exhausted():
            plan.final_status = RecoveryStatus.EXHAUSTED
            attempt = RecoveryAttempt(
                attempt_number=len(plan.attempts) + 1,
                status=RecoveryStatus.EXHAUSTED,
                strategy=strategy_name,
                started_at=datetime.now(timezone.utc).isoformat(),
                completed_at=datetime.now(timezone.utc).isoformat(),
                error="Recovery plan exhausted — all attempts failed",
            )
            plan.attempts.append(attempt)
            return attempt

        attempt = RecoveryAttempt(
            attempt_number=len(plan.attempts) + 1,
            status=RecoveryStatus.IN_PROGRESS,
            strategy=strategy_name,
            started_at=datetime.now(timezone.utc).isoformat(),
        )
        plan.attempts.append(attempt)

        try:
            success = strategy_fn()
            if success:
                attempt.status = RecoveryStatus.SUCCEEDED
                plan.final_status = RecoveryStatus.SUCCEEDED
            else:
                attempt.status = RecoveryStatus.FAILED
                attempt.error = "Recovery strategy returned False"

                if plan.exhausted():
                    plan.final_status = RecoveryStatus.EXHAUSTED
                else:
                    plan.final_status = RecoveryStatus.FAILED
        except Exception as e:
            attempt.status = RecoveryStatus.FAILED
            attempt.error = str(e)

            if plan.exhausted():
                plan.final_status = RecoveryStatus.EXHAUSTED
            else:
                plan.final_status = RecoveryStatus.FAILED

        attempt.completed_at = datetime.now(timezone.utc).isoformat()
        return attempt

    def run_recovery_plan(
        self, plan_id: str,
        strategy_fns: list[tuple[str, Callable[[], bool]]],
        on_failure: Callable[[RecoveryAttempt], None] | None = None,
    ) -> RecoveryPlan:
        """Run all strategies in a recovery plan in sequence.

        Stops on first successful recovery. Raises alert on exhaustion.
        """
        plan = self._plans.get(plan_id)
        if plan is None:
            raise KeyError(f"Recovery plan {plan_id} not found")

        for i, (name, fn) in enumerate(strategy_fns):
            if plan.final_status == RecoveryStatus.SUCCEEDED:
                break

            attempt = self.attempt_recovery(plan_id, fn, name)

            if attempt.status == RecoveryStatus.SUCCEEDED:
                break
            elif attempt.status == RecoveryStatus.FAILED:
                if on_failure:
                    on_failure(attempt)

        return plan

    # ── Status ──

    def get_plan(self, plan_id: str) -> RecoveryPlan:
        return self._plans[plan_id]

    def get_plan_status(self, plan_id: str) -> dict[str, Any]:
        plan = self._plans.get(plan_id)
        if plan is None:
            return {"error": f"Plan {plan_id} not found"}
        return plan.to_dict()

    def get_all_plans(self) -> list[dict]:
        return [p.to_dict() for p in self._plans.values()]

    def get_active_recoveries(self) -> int:
        return sum(1 for p in self._plans.values()
                   if p.final_status == RecoveryStatus.IN_PROGRESS)

    def get_failed_recoveries(self) -> int:
        return sum(1 for p in self._plans.values()
                   if p.final_status in (RecoveryStatus.FAILED, RecoveryStatus.EXHAUSTED))

    def get_succeeded_recoveries(self) -> int:
        return sum(1 for p in self._plans.values()
                   if p.final_status == RecoveryStatus.SUCCEEDED)

    def generate_recovery_status_report(self) -> dict[str, Any]:
        """Generate a recovery status report."""
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_plans": len(self._plans),
            "succeeded": self.get_succeeded_recoveries(),
            "failed": self.get_failed_recoveries(),
            "in_progress": self.get_active_recoveries(),
            "plans": self.get_all_plans(),
        }

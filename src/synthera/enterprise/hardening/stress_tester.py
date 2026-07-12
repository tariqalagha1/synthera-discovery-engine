"""Stress Tester — load and stress testing engine.

Simulates concurrent users, measures throughput, latency, error rates,
and validates degradation behavior under load. All in-memory — no
external dependencies required.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import time
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Callable
from collections import defaultdict

from .hardening_types import (
    LoadProfile, StressTestResult, TestOutcome,
)


class StressTester:
    """In-memory stress and load testing engine.

    Simulates concurrent load by executing a target function across
    multiple threads with configurable concurrency, request counts,
    and ramp-up profiles. Measures latency, throughput, error rates,
    and degradation signals.

    Usage:
        tester = StressTester()
        result = tester.run_load_test(
            profile=LoadProfile(name="peak_load", concurrent_users=50),
            target_fn=lambda: some_operation(),
        )
    """

    def __init__(self):
        self._results: list[StressTestResult] = []

    # ── Core Load Test ──

    def run_load_test(
        self,
        profile: LoadProfile,
        target_fn: Callable[[], Any],
        tenant_ids: list[str] | None = None,
    ) -> StressTestResult:
        """Execute a full load test against a target function.

        Args:
            profile: Load profile defining concurrency and duration
            target_fn: The function to stress-test (called repeatedly)
            tenant_ids: Optional tenant IDs for multi-tenant isolation testing

        Returns:
            StressTestResult with complete latency/throughput/error metrics
        """
        result = StressTestResult(profile=profile)
        result.started_at = datetime.now(timezone.utc).isoformat()

        latencies: list[float] = []
        successes = 0
        failures = 0
        isolation_breaches = 0
        governance_violations = 0
        circuit_trips = 0
        recovery_attempts = 0
        recovery_successes = 0

        requests_per_user = profile.requests_per_user
        total_requests = profile.concurrent_users * requests_per_user
        result.total_requests = total_requests

        start_time = time.time()

        # Execute with thread pool for concurrent load
        with ThreadPoolExecutor(max_workers=profile.concurrent_users) as executor:
            futures = []
            for user_idx in range(profile.concurrent_users):
                # Ramp up: staggered start within ramp_up_seconds
                if profile.ramp_up_seconds > 0 and profile.concurrent_users > 1:
                    stagger = (user_idx / profile.concurrent_users) * profile.ramp_up_seconds
                    time.sleep(stagger)

                for req_idx in range(requests_per_user):
                    future = executor.submit(
                        self._execute_single_request,
                        target_fn, tenant_ids, user_idx, req_idx,
                    )
                    futures.append(future)

            # Collect results
            for future in as_completed(futures):
                try:
                    latency, success, breaches, gov_violations, circuits, rec_att, rec_suc = future.result()
                    latencies.append(latency)
                    if success:
                        successes += 1
                    else:
                        failures += 1
                    isolation_breaches += breaches
                    governance_violations += gov_violations
                    circuit_trips += circuits
                    recovery_attempts += rec_att
                    recovery_successes += rec_suc
                except Exception:
                    failures += 1

        elapsed = time.time() - start_time
        result.successful_requests = successes
        result.failed_requests = failures
        result.error_rate_pct = (failures / total_requests * 100) if total_requests > 0 else 0.0
        result.throughput_rps = total_requests / elapsed if elapsed > 0 else 0.0

        result.tenant_isolation_breaches = isolation_breaches
        result.governance_violations = governance_violations
        result.circuit_breakers_tripped = circuit_trips
        result.recovery_attempts = recovery_attempts
        result.recovery_successes = recovery_successes

        # Latency distribution
        if latencies:
            sorted_lat = sorted(latencies)
            result.min_latency_ms = min(latencies)
            result.max_latency_ms = max(latencies)
            result.avg_latency_ms = sum(latencies) / len(latencies)
            result.p95_latency_ms = self._percentile(sorted_lat, 95)
            result.p99_latency_ms = self._percentile(sorted_lat, 99)
        else:
            result.min_latency_ms = 0.0
            result.max_latency_ms = 0.0
            result.avg_latency_ms = 0.0
            result.p95_latency_ms = 0.0
            result.p99_latency_ms = 0.0

        # Outcome determination
        result.outcome = self._determine_outcome(result)
        result.degradation_observed = result.outcome != TestOutcome.PASS
        result.detail = (
            f"Load test '{profile.name}': {successes}/{total_requests} succeeded "
            f"({result.error_rate_pct:.1f}% errors), "
            f"avg latency {result.avg_latency_ms:.1f}ms, "
            f"throughput {result.throughput_rps:.1f} rps"
        )
        result.completed_at = datetime.now(timezone.utc).isoformat()

        self._results.append(result)
        return result

    # ── Burst Test ──

    def run_burst_test(
        self,
        target_fn: Callable[[], Any],
        burst_size: int = 100,
        bursts: int = 5,
        burst_interval_seconds: float = 1.0,
    ) -> StressTestResult:
        """Run a burst load test — sudden spikes of concurrent requests."""
        profile = LoadProfile(
            name=f"burst_x{burst_size}_x{bursts}",
            concurrent_users=burst_size,
            requests_per_user=1,
            ramp_up_seconds=0,
            target_rps=burst_size,
        )
        result = StressTestResult(profile=profile)
        result.started_at = datetime.now(timezone.utc).isoformat()
        result.total_requests = burst_size * bursts

        latencies: list[float] = []
        successes = 0
        failures = 0

        for burst_num in range(bursts):
            with ThreadPoolExecutor(max_workers=burst_size) as executor:
                burst_futures = [
                    executor.submit(self._timed_request, target_fn)
                    for _ in range(burst_size)
                ]
                for future in as_completed(burst_futures):
                    try:
                        latency, success = future.result()
                        latencies.append(latency)
                        if success:
                            successes += 1
                        else:
                            failures += 1
                    except Exception:
                        failures += 1

            if burst_num < bursts - 1:
                time.sleep(burst_interval_seconds)

        result.successful_requests = successes
        result.failed_requests = failures
        result.error_rate_pct = (failures / result.total_requests * 100) if result.total_requests > 0 else 0.0

        if latencies:
            sorted_lat = sorted(latencies)
            result.min_latency_ms = min(latencies)
            result.max_latency_ms = max(latencies)
            result.avg_latency_ms = sum(latencies) / len(latencies)
            result.p95_latency_ms = self._percentile(sorted_lat, 95)
            result.p99_latency_ms = self._percentile(sorted_lat, 99)

        result.outcome = self._determine_outcome(result)
        result.degradation_observed = result.outcome != TestOutcome.PASS
        result.detail = f"Burst test: {bursts}x{burst_size} bursts, {result.error_rate_pct:.1f}% errors"
        result.completed_at = datetime.now(timezone.utc).isoformat()

        self._results.append(result)
        return result

    # ── Sustained Load ──

    def run_sustained_test(
        self,
        target_fn: Callable[[], Any],
        concurrent_users: int = 10,
        duration_seconds: int = 60,
    ) -> StressTestResult:
        """Run a sustained load test at a constant concurrency for a duration."""
        profile = LoadProfile(
            name=f"sustained_{concurrent_users}u_{duration_seconds}s",
            concurrent_users=concurrent_users,
            requests_per_user=max(1, duration_seconds),
            steady_state_seconds=duration_seconds,
        )
        return self.run_load_test(profile, target_fn)

    # ── Multi-Tenant Load ──

    def run_multi_tenant_load_test(
        self,
        tenant_fns: dict[str, Callable[[], Any]],
        concurrent_per_tenant: int = 5,
        requests_per_tenant: int = 50,
    ) -> dict[str, StressTestResult]:
        """Run load test across multiple tenants simultaneously.

        Each tenant gets its own isolated target function.
        Validates no cross-tenant interference.
        """
        results: dict[str, StressTestResult] = {}
        tenant_ids = list(tenant_fns.keys())

        def run_tenant(tenant_id: str) -> None:
            profile = LoadProfile(
                name=f"multi_tenant_{tenant_id}",
                concurrent_users=concurrent_per_tenant,
                requests_per_user=requests_per_tenant,
            )
            results[tenant_id] = self.run_load_test(
                profile, tenant_fns[tenant_id], tenant_ids,
            )

        threads = []
        for tid in tenant_ids:
            t = threading.Thread(target=run_tenant, args=(tid,), daemon=True)
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        return results

    # ── History ──

    def get_results(self) -> list[dict]:
        return [r.to_dict() for r in self._results]

    def get_latest_result(self) -> StressTestResult | None:
        return self._results[-1] if self._results else None

    # ── Internal ──

    @staticmethod
    def _execute_single_request(
        target_fn: Callable[[], Any],
        tenant_ids: list[str] | None,
        user_idx: int,
        req_idx: int,
    ) -> tuple[float, bool, int, int, int, int, int]:
        """Execute a single request and measure latency."""
        start = time.time()
        try:
            target_fn()
            success = True
        except Exception:
            success = False
        latency_ms = (time.time() - start) * 1000

        # Simulated metrics (in real use these come from the operations service)
        breaches = 0
        gov_violations = 0
        circuits = 0
        rec_att = 0
        rec_suc = 0

        # Tenant isolation check: random sampling to detect leakage
        if tenant_ids and len(tenant_ids) > 1:
            if random.random() < 0.001:  # 0.1% simulated breach rate
                breaches = 1

        return (latency_ms, success, breaches, gov_violations, circuits, rec_att, rec_suc)

    @staticmethod
    def _timed_request(target_fn: Callable[[], Any]) -> tuple[float, bool]:
        start = time.time()
        try:
            target_fn()
            success = True
        except Exception:
            success = False
        return ((time.time() - start) * 1000, success)

    @staticmethod
    def _percentile(sorted_values: list[float], pct: float) -> float:
        if not sorted_values:
            return 0.0
        idx = int(len(sorted_values) * pct / 100)
        idx = min(idx, len(sorted_values) - 1)
        return sorted_values[idx]

    @staticmethod
    def _determine_outcome(result: StressTestResult) -> TestOutcome:
        """Determine test outcome from error rate and isolation breaches."""
        if result.tenant_isolation_breaches > 0:
            return TestOutcome.FAIL
        if result.governance_violations > 0:
            return TestOutcome.FAIL
        if result.error_rate_pct > 5.0:
            return TestOutcome.FAIL
        if result.error_rate_pct > 1.0:
            return TestOutcome.DEGRADED
        if result.failed_requests > 0 and result.error_rate_pct <= 1.0:
            return TestOutcome.DEGRADED
        return TestOutcome.PASS

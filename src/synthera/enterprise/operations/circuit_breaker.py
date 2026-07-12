"""Circuit Breaker — failure isolation and cascading failure prevention.

Implements the circuit breaker pattern: CLOSED → OPEN → HALF_OPEN → CLOSED.
Prevents cascading failures by isolating unhealthy dependencies.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Callable

from .operations_types import (
    CircuitState, CircuitBreakerConfig, PlatformAlert,
    AlertSeverity, AlertCategory,
)


class CircuitBreaker:
    """Circuit breaker for isolating failing dependencies.

    States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Failures exceeded threshold, requests fail fast
    - HALF_OPEN: Testing if dependency has recovered
    """

    def __init__(self, config: CircuitBreakerConfig | None = None):
        self.config = config or CircuitBreakerConfig()
        self.state = CircuitState.CLOSED
        self._failure_count: int = 0
        self._last_failure_time: str = ""
        self._last_success_time: str = ""
        self._half_open_successes: int = 0
        self._total_successes: int = 0
        self._total_failures: int = 0

    # ── Core Pattern ──

    def call(self, fn: Callable[[], Any], fallback: Callable[[], Any] | None = None) -> Any:
        """Execute a function through the circuit breaker.

        If CLOSED or HALF_OPEN: attempt the call.
        If OPEN: fail fast or call fallback.
        """
        if self.state == CircuitState.OPEN:
            if self._should_attempt_recovery():
                self._transition_to(CircuitState.HALF_OPEN)
            else:
                if fallback:
                    return fallback()
                raise CircuitBreakerOpenError(
                    f"Circuit breaker '{self.config.name}' is OPEN"
                )

        try:
            result = fn()
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            if fallback:
                return fallback()
            raise e

    def is_available(self) -> bool:
        """Check if the circuit is available for requests."""
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if self._should_attempt_recovery():
                self._transition_to(CircuitState.HALF_OPEN)
                return True
            return False
        return True  # HALF_OPEN

    def force_open(self, reason: str = "") -> None:
        """Force the circuit open immediately."""
        self._transition_to(CircuitState.OPEN)

    def force_close(self) -> None:
        """Force the circuit closed (manual reset)."""
        self._reset()
        self._transition_to(CircuitState.CLOSED)

    def reset(self) -> None:
        """Reset the circuit breaker to initial state."""
        self._reset()
        self._transition_to(CircuitState.CLOSED)

    # ── Status ──

    def get_status(self) -> dict[str, Any]:
        return {
            "name": self.config.name,
            "state": self.state.value,
            "failure_count": self._failure_count,
            "failure_threshold": self.config.failure_threshold,
            "total_successes": self._total_successes,
            "total_failures": self._total_failures,
            "last_failure_time": self._last_failure_time,
            "last_success_time": self._last_success_time,
        }

    def is_open(self) -> bool:
        return self.state == CircuitState.OPEN

    def is_closed(self) -> bool:
        return self.state == CircuitState.CLOSED

    # ── Internal ──

    def _on_success(self) -> None:
        self._total_successes += 1
        self._last_success_time = datetime.now(timezone.utc).isoformat()

        if self.state == CircuitState.HALF_OPEN:
            self._half_open_successes += 1
            if self._half_open_successes >= self.config.half_open_max_requests:
                self._reset()
                self._transition_to(CircuitState.CLOSED)

    def _on_failure(self) -> None:
        self._total_failures += 1
        self._last_failure_time = datetime.now(timezone.utc).isoformat()

        if self.state == CircuitState.HALF_OPEN:
            # Single failure in HALF_OPEN sends us back to OPEN
            self._transition_to(CircuitState.OPEN)
            return

        if self.state == CircuitState.CLOSED:
            self._failure_count += 1
            if self._failure_count >= self.config.failure_threshold:
                self._transition_to(CircuitState.OPEN)

    def _should_attempt_recovery(self) -> bool:
        """Check if enough time has passed to attempt recovery."""
        if not self._last_failure_time:
            return True
        try:
            last_fail = datetime.fromisoformat(self._last_failure_time)
            elapsed = (datetime.now(timezone.utc) - last_fail).total_seconds()
            return elapsed >= self.config.recovery_timeout_seconds
        except (ValueError, TypeError):
            return True

    def _transition_to(self, new_state: CircuitState) -> None:
        old = self.state
        self.state = new_state
        if new_state == CircuitState.HALF_OPEN:
            self._half_open_successes = 0

    def _reset(self) -> None:
        self._failure_count = 0
        self._half_open_successes = 0


class CircuitBreakerOpenError(Exception):
    """Raised when a circuit breaker is open and no fallback is provided."""
    pass


class CircuitBreakerRegistry:
    """Manages multiple circuit breakers by name."""

    def __init__(self):
        self._breakers: dict[str, CircuitBreaker] = {}

    def register(self, name: str, config: CircuitBreakerConfig | None = None) -> CircuitBreaker:
        config = config or CircuitBreakerConfig(name=name)
        breaker = CircuitBreaker(config)
        self._breakers[name] = breaker
        return breaker

    def get(self, name: str) -> CircuitBreaker:
        if name not in self._breakers:
            raise KeyError(f"Circuit breaker '{name}' not registered")
        return self._breakers[name]

    def get_or_create(self, name: str) -> CircuitBreaker:
        if name not in self._breakers:
            return self.register(name)
        return self._breakers[name]

    def get_all_status(self) -> list[dict]:
        return [b.get_status() for b in self._breakers.values()]

    def open_count(self) -> int:
        return sum(1 for b in self._breakers.values() if b.is_open())

    def reset_all(self) -> None:
        for breaker in self._breakers.values():
            breaker.reset()

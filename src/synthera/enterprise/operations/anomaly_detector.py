"""Anomaly Detector — usage pattern anomaly detection.

Detects abnormal patterns: usage spikes, drops, error rate changes,
and latency anomalies using statistical deviation from baselines.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta
from typing import Any

from .operations_types import (
    AnomalyResult, AnomalyType, AlertSeverity, PlatformAlert, AlertCategory,
)


class AnomalyDetector:
    """Detects anomalous usage patterns across tenants.

    Uses rolling windows and deviation thresholds to identify
    usage spikes, drops, error rate surges, and latency anomalies.
    """

    SPIKE_THRESHOLD = 3.0   # Standard deviations above mean = spike
    DROP_THRESHOLD = 0.3    # Below 30% of mean = drop
    BASELINE_WINDOW_HOURS = 24  # How far back to look for baseline

    def __init__(self):
        self._history: dict[str, list[dict]] = {}  # tenant_id → [metric_points]
        self._anomalies: list[AnomalyResult] = []

    # ── Metric Recording ──

    def record_metric(self, tenant_id: str, metric_name: str, value: float) -> None:
        """Record a metric data point for a tenant."""
        if tenant_id not in self._history:
            self._history[tenant_id] = []
        self._history[tenant_id].append({
            "metric": metric_name,
            "value": value,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    # ── Anomaly Detection ──

    def detect_anomalies(self, tenant_id: str) -> list[AnomalyResult]:
        """Detect all anomaly types for a tenant."""
        points = self._history.get(tenant_id, [])
        if len(points) < 10:
            return []  # Not enough data

        anomalies: list[AnomalyResult] = []

        # Detect by metric type
        metrics = self._group_by_metric(points)
        for metric_name, values in metrics.items():
            anomaly = self._check_metric(tenant_id, metric_name, values)
            if anomaly:
                anomalies.append(anomaly)

        self._anomalies.extend(anomalies)
        return anomalies

    def detect_all_tenants(self) -> dict[str, list[AnomalyResult]]:
        """Run anomaly detection across all tracked tenants."""
        return {
            tid: self.detect_anomalies(tid)
            for tid in self._history
        }

    # ── Anomaly Access ──

    def get_active_anomalies(self) -> list[dict]:
        return [a.to_dict() for a in self._anomalies[-50:]]

    def get_anomalies_for_tenant(self, tenant_id: str) -> list[dict]:
        return [a.to_dict() for a in self._anomalies if a.tenant_id == tenant_id]

    # ── Internal ──

    def _group_by_metric(self, points: list[dict]) -> dict[str, list[float]]:
        metrics: dict[str, list[float]] = {}
        for p in points:
            name = p["metric"]
            if name not in metrics:
                metrics[name] = []
            metrics[name].append(p["value"])
        return metrics

    def _check_metric(self, tenant_id: str, metric_name: str,
                      values: list[float]) -> AnomalyResult | None:
        """Check a single metric for anomalies."""
        if len(values) < 5:
            return None

        current = values[-1]
        historical = values[:-1]

        mean = sum(historical) / len(historical)
        variance = sum((x - mean) ** 2 for x in historical) / len(historical)
        std_dev = variance ** 0.5

        if std_dev == 0:
            return None

        deviations = abs(current - mean) / std_dev

        # Spike detection
        if deviations > self.SPIKE_THRESHOLD and current > mean:
            anomaly_type = self._map_metric_to_anomaly_type(metric_name, "spike")
            return AnomalyResult(
                tenant_id=tenant_id,
                anomaly_type=anomaly_type,
                severity=AlertSeverity.WARNING if deviations < 5 else AlertSeverity.CRITICAL,
                current_value=current,
                expected_range=(max(0, mean - std_dev), mean + std_dev),
                deviation_pct=round(((current - mean) / mean) * 100, 1) if mean > 0 else 0,
                detail=f"{metric_name} spike: {current:.1f} vs mean {mean:.1f} ({deviations:.1f}σ)",
            )

        # Drop detection
        if mean > 0 and current < mean * self.DROP_THRESHOLD:
            anomaly_type = self._map_metric_to_anomaly_type(metric_name, "drop")
            return AnomalyResult(
                tenant_id=tenant_id,
                anomaly_type=anomaly_type,
                severity=AlertSeverity.WARNING,
                current_value=current,
                expected_range=(mean * 0.5, mean * 1.5),
                deviation_pct=round(((current - mean) / mean) * 100, 1),
                detail=f"{metric_name} drop: {current:.1f} vs mean {mean:.1f} ({(1 - current/mean)*100:.0f}% below)",
            )

        return None

    def _map_metric_to_anomaly_type(self, metric_name: str,
                                     direction: str) -> AnomalyType:
        mapping: dict[str, dict[str, AnomalyType]] = {
            "workflow_count": {"spike": AnomalyType.USAGE_SPIKE, "drop": AnomalyType.USAGE_DROP},
            "api_calls": {"spike": AnomalyType.USAGE_SPIKE, "drop": AnomalyType.USAGE_DROP},
            "error_count": {"spike": AnomalyType.ERROR_RATE_SPIKE, "drop": AnomalyType.USAGE_DROP},
            "response_time": {"spike": AnomalyType.LATENCY_SPIKE, "drop": AnomalyType.USAGE_DROP},
        }
        return mapping.get(metric_name, {}).get(direction, AnomalyType.UNUSUAL_PATTERN)

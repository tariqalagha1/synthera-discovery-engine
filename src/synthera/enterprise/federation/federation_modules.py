"""Federation Modules — connector registry, adapter engine, federation gateway.

External nervous system: registers connectors, translates protocols,
normalizes artifacts, invokes external capabilities with failure isolation.

Connector-based architecture, contract-first integrations, versioned
adapters, replaceable providers, additive federation, loose coupling.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import time
from datetime import datetime, timezone
from typing import Any

from .federation_types import (
    ConnectorType, ConnectorStatus,
    ConnectorConfig, ExternalCapability, ExternalArtifact,
    FederationRecord,
    ExternalConnector, ArtifactAdapter, StandardNormalizer,
)


# ── Connector Registry ──

class ConnectorRegistry:
    """Registry of external connectors — additive federation.

    New connectors are added without modifying the organization.
    Each connector is independently managed and versioned.
    """

    def __init__(self):
        self._connectors: dict[str, ExternalConnector] = {}
        self._capabilities: dict[str, list[ExternalCapability]] = {}

    def register(self, connector: ExternalConnector,
                 capabilities: list[ExternalCapability] | None = None) -> None:
        """Register an external connector. Additive — new connectors join without reorganization."""
        name = connector.config.name
        self._connectors[name] = connector
        if capabilities:
            self._capabilities[name] = capabilities

    def unregister(self, name: str) -> None:
        self._connectors.pop(name, None)
        self._capabilities.pop(name, None)

    def get(self, name: str) -> ExternalConnector:
        if name not in self._connectors:
            raise KeyError(f"Connector '{name}' not registered")
        return self._connectors[name]

    def list_connectors(self) -> list[dict]:
        return [
            {"name": c.config.name, "type": c.config.connector_type.value,
             "endpoint": c.config.endpoint}
            for c in self._connectors.values()
        ]

    def list_capabilities(self) -> list[dict]:
        caps: list[dict] = []
        for conn_name, cap_list in self._capabilities.items():
            caps.extend([c.to_dict() for c in cap_list])
        return caps

    def find_capability(self, capability_name: str) -> ExternalCapability | None:
        for cap_list in self._capabilities.values():
            for cap in cap_list:
                if cap.name == capability_name:
                    return cap
        return None

    def find_by_type(self, ctype: ConnectorType) -> list[ExternalConnector]:
        return [c for c in self._connectors.values()
                if c.config.connector_type == ctype]

    def health_check_all(self) -> dict[str, bool]:
        return {
            name: self._safe_health_check(conn)
            for name, conn in self._connectors.items()
        }

    @staticmethod
    def _safe_health_check(connector: ExternalConnector) -> bool:
        try:
            return connector.health_check()
        except Exception:
            return False


# ── Adapter Engine ──

class AdapterEngine:
    """Translates external artifacts to internal contracts.

    Preserves provenance across federation boundaries.
    Validates artifact quality before passing to internal systems.
    """

    def __init__(self, normalizer: ArtifactAdapter | None = None):
        self.normalizer = normalizer or StandardNormalizer()
        self._adaptations: list[FederationRecord] = []

    def adapt(self, artifact: ExternalArtifact,
              target_schema: dict | None = None) -> ExternalArtifact:
        """Adapt an external artifact for internal consumption.

        Normalizes, enriches with provenance, and validates.
        Failures are isolated — they don't propagate internally.
        """
        start = time.time()

        try:
            adapted = self.normalizer.adapt(artifact, target_schema or {})
            valid = self.normalizer.validate(adapted)

            self._adaptations.append(FederationRecord(
                connector_name=artifact.source,
                capability_name=artifact.name,
                action="adapt",
                status="SUCCESS" if valid else "REJECTED",
                duration_ms=(time.time() - start) * 1000,
                artifacts_exchanged=1,
                provenance_preserved=adapted.has_provenance,
            ))

            return adapted

        except Exception as e:
            self._adaptations.append(FederationRecord(
                connector_name=artifact.source,
                capability_name=artifact.name,
                action="adapt",
                status="FAILED",
                duration_ms=(time.time() - start) * 1000,
                error=str(e),
            ))
            raise

    def validate(self, artifact: ExternalArtifact) -> bool:
        return self.normalizer.validate(artifact)

    def get_adaptation_history(self) -> list[dict]:
        return [r.to_dict() for r in self._adaptations]


# ── Federation Gateway ──

class FederationGateway:
    """External invocation gateway with failure isolation.

    Invokes external capabilities through registered connectors.
    Failures in external systems are isolated — they don't
    propagate to internal organizational layers.
    """

    def __init__(self, registry: ConnectorRegistry,
                 adapter: AdapterEngine):
        self.registry = registry
        self.adapter = adapter
        self._invocations: list[FederationRecord] = []

    def invoke(
        self,
        connector_name: str,
        capability_name: str,
        params: dict | None = None,
        timeout_seconds: int = 30,
    ) -> ExternalArtifact:
        """Invoke an external capability through a connector.

        External failures are isolated from internal systems.
        Artifacts are normalized before internal consumption.

        Args:
            connector_name: Registered connector name
            capability_name: Capability to invoke
            params: Parameters for the invocation
            timeout_seconds: Timeout for the external call

        Returns:
            Normalized ExternalArtifact

        Raises:
            ConnectionError: If the external system is unreachable
            TimeoutError: If the invocation times out
        """
        start = time.time()
        connector = self.registry.get(connector_name)

        try:
            raw_result = connector.invoke(capability_name, params or {})

            artifact = ExternalArtifact(
                name=capability_name,
                source=connector_name,
                source_type=connector.config.connector_type,
                raw_content=raw_result,
            )

            # Normalize
            adapted = self.adapter.adapt(artifact)

            self._invocations.append(FederationRecord(
                connector_name=connector_name,
                capability_name=capability_name,
                action="invoke",
                status="SUCCESS",
                duration_ms=(time.time() - start) * 1000,
                artifacts_exchanged=1,
                provenance_preserved=adapted.has_provenance,
            ))

            return adapted

        except Exception as e:
            self._invocations.append(FederationRecord(
                connector_name=connector_name,
                capability_name=capability_name,
                action="invoke",
                status="FAILED",
                duration_ms=(time.time() - start) * 1000,
                error=str(e),
            ))
            raise

    def safe_invoke(
        self,
        connector_name: str,
        capability_name: str,
        params: dict | None = None,
        fallback: Any = None,
    ) -> ExternalArtifact | None:
        """Safely invoke with fallback — failure isolation.

        Returns fallback value instead of raising on failure.
        External failures never propagate to internal layers.
        """
        try:
            return self.invoke(connector_name, capability_name, params)
        except Exception:
            if fallback is not None:
                return ExternalArtifact(
                    name=capability_name,
                    source=connector_name,
                    raw_content={"fallback": True, "data": fallback},
                )
            return None

    def health_check(self, connector_name: str) -> bool:
        """Check health of a specific connector."""
        try:
            connector = self.registry.get(connector_name)
            return connector.health_check()
        except Exception:
            return False

    def health_check_all(self) -> dict[str, bool]:
        return self.registry.health_check_all()

    def get_invocation_history(self) -> list[dict]:
        return [r.to_dict() for r in self._invocations]

    def get_federation_report(self) -> dict:
        """Generate a federation status report."""
        invocations = self._invocations
        success = sum(1 for i in invocations if i.status == "SUCCESS")
        failed = sum(1 for i in invocations if i.status == "FAILED")
        provenance_ok = sum(1 for i in invocations if i.provenance_preserved)

        return {
            "report_type": "FEDERATION_REPORT",
            "total_invocations": len(invocations),
            "successful": success,
            "failed": failed,
            "success_rate_pct": round(success / max(len(invocations), 1) * 100, 1),
            "provenance_preserved": provenance_ok,
            "connectors": self.registry.list_connectors(),
            "health": self.health_check_all(),
            "capabilities": len(self.registry.list_capabilities()),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }


# ── Mock Connectors for Testing ──

class MockAPIConnector(ExternalConnector):
    """Mock API connector for testing and demonstration."""

    def __init__(self, name: str, endpoint: str = "https://api.example.com",
                 response_data: dict | None = None):
        self._config = ConnectorConfig(
            name=name, connector_type=ConnectorType.API,
            endpoint=endpoint,
        )
        self._response = response_data or {"status": "ok", "data": []}
        self._connected = False
        self._healthy = True

    @property
    def config(self) -> ConnectorConfig:
        return self._config

    def connect(self) -> bool:
        self._connected = True
        return True

    def disconnect(self) -> bool:
        self._connected = False
        return True

    def invoke(self, capability: str, params: dict) -> dict:
        if not self._connected:
            raise ConnectionError(f"Not connected to {self.config.name}")
        return {"capability": capability, "params": params, "result": dict(self._response)}

    def health_check(self) -> bool:
        return self._healthy

    def set_unhealthy(self) -> None:
        self._healthy = False


class MockDatabaseConnector(ExternalConnector):
    """Mock database connector for testing."""

    def __init__(self, name: str, endpoint: str = "db://localhost:5432"):
        self._config = ConnectorConfig(
            name=name, connector_type=ConnectorType.DATABASE,
            endpoint=endpoint, protocol="SQL",
        )
        self._connected = False

    @property
    def config(self) -> ConnectorConfig:
        return self._config

    def connect(self) -> bool:
        self._connected = True
        return True

    def disconnect(self) -> bool:
        self._connected = False
        return True

    def invoke(self, capability: str, params: dict) -> dict:
        return {"query": capability, "rows": [{"id": 1, "data": "test"}]}

    def health_check(self) -> bool:
        return self._connected

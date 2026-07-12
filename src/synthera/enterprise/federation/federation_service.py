"""Federation Service — external integration orchestrator (Pattern I).

Orchestrates the complete federation layer:
1. Connector Registry — registers external connectors additively
2. Adapter Engine — translates external to internal with provenance
3. Federation Gateway — invokes with failure isolation

Connector-based architecture, contract-first integrations,
versioned adapters, replaceable providers, additive federation.

The federation layer extends organizational reach only.
It does NOT make decisions, govern, or create strategy.

Principle: Federated organizations evolve by adding ecosystems.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .federation_types import (
    ConnectorType, ConnectorConfig, ExternalCapability,
    ExternalArtifact, ExternalConnector, ArtifactAdapter,
)
from .federation_modules import (
    ConnectorRegistry, AdapterEngine, FederationGateway,
    MockAPIConnector, MockDatabaseConnector,
)


class FederationService:
    """External Integration and Federation Layer.

    Enables Synthera to gain new capabilities by attaching external
    systems rather than redesigning internal components.

    Manages: connector registration, protocol translation,
    artifact normalization, failure isolation, and
    provenance preservation across federation boundaries.

    Principle: Federated organizations evolve by adding ecosystems.
    """

    def __init__(self):
        self.registry = ConnectorRegistry()
        self.adapter = AdapterEngine()
        self.gateway = FederationGateway(self.registry, self.adapter)
        self._audit_log: list[dict] = []

    # ── Connector Operations ──

    def register_connector(
        self,
        connector: ExternalConnector,
        capabilities: list[ExternalCapability] | None = None,
    ) -> None:
        """Register an external connector.

        Additive — new connectors join without reorganizing the organization.
        """
        self.registry.register(connector, capabilities)
        self._audit("connector_registered", {
            "name": connector.config.name,
            "type": connector.config.connector_type.value,
        })

    def unregister_connector(self, name: str) -> None:
        self.registry.unregister(name)

    def connect(self, name: str) -> bool:
        """Establish connection to an external system."""
        connector = self.registry.get(name)
        result = connector.connect()
        self._audit("connector_connected", {"name": name, "success": result})
        return result

    def disconnect(self, name: str) -> bool:
        connector = self.registry.get(name)
        return connector.disconnect()

    def list_connectors(self) -> list[dict]:
        return self.registry.list_connectors()

    def list_capabilities(self) -> list[dict]:
        return self.registry.list_capabilities()

    # ── Invocation ──

    def invoke(
        self,
        connector_name: str,
        capability_name: str,
        params: dict | None = None,
    ) -> ExternalArtifact:
        """Invoke an external capability with provenance preservation.

        External failures are isolated — they don't propagate internally.
        """
        artifact = self.gateway.invoke(connector_name, capability_name, params)
        self._audit("external_invoked", {
            "connector": connector_name,
            "capability": capability_name,
            "status": "SUCCESS",
        })
        return artifact

    def safe_invoke(
        self,
        connector_name: str,
        capability_name: str,
        params: dict | None = None,
        fallback: Any = None,
    ) -> ExternalArtifact | None:
        """Safely invoke with fallback — external failures never propagate."""
        return self.gateway.safe_invoke(
            connector_name, capability_name, params, fallback,
        )

    # ── Health ──

    def health_check(self, connector_name: str) -> bool:
        return self.gateway.health_check(connector_name)

    def health_check_all(self) -> dict[str, bool]:
        return self.gateway.health_check_all()

    # ── Reporting ──

    def get_federation_report(self) -> dict:
        return self.gateway.get_federation_report()

    def get_invocation_history(self) -> list[dict]:
        return self.gateway.get_invocation_history()

    # ── Quick Registration ──

    def register_mock_api(
        self,
        name: str,
        endpoint: str = "https://api.example.com",
        capabilities: list[str] | None = None,
    ) -> MockAPIConnector:
        """Quick-register a mock API connector for testing/demo."""
        connector = MockAPIConnector(name, endpoint)
        caps = [
            ExternalCapability(
                name=cap,
                connector_name=name,
                connector_type=ConnectorType.API,
                description=f"Mock capability: {cap}",
            )
            for cap in (capabilities or ["search", "retrieve"])
        ]
        self.register_connector(connector, caps)
        connector.connect()
        return connector

    # ── Certification ──

    def generate_certification(self) -> dict:
        content = (
            f"FEDERATION"
            f"{datetime.now(timezone.utc).isoformat()}"
            f"{len(self.registry.list_connectors())}"
            f"{len(self.registry.list_capabilities())}"
        )
        return {
            "component": "FEDERATION_LAYER",
            "status": "CERTIFIED",
            "connectors": len(self.registry.list_connectors()),
            "capabilities": len(self.registry.list_capabilities()),
            "connector_types": [t.value for t in ConnectorType],
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "Federated organizations evolve by adding ecosystems.",
        }

    # ── Internal ──

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

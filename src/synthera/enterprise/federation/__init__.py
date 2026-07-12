"""Synthera External Integration and Federation Layer — MISSION-M11.

External nervous system: connects the organization to external systems
without modifying internal structures. New capabilities are gained by
attaching external systems, not by redesigning internal components.

Principle: Federated organizations evolve by adding ecosystems.
"""

from .federation_types import (
    ConnectorType, ConnectorStatus,
    ConnectorConfig, ExternalCapability, ExternalArtifact,
    FederationRecord,
    ExternalConnector, ArtifactAdapter, StandardNormalizer,
)
from .federation_modules import (
    ConnectorRegistry, AdapterEngine, FederationGateway,
    MockAPIConnector, MockDatabaseConnector,
)
from .federation_service import FederationService

__all__ = [
    "ConnectorType", "ConnectorStatus",
    "ConnectorConfig", "ExternalCapability", "ExternalArtifact",
    "FederationRecord",
    "ExternalConnector", "ArtifactAdapter", "StandardNormalizer",
    "ConnectorRegistry", "AdapterEngine", "FederationGateway",
    "MockAPIConnector", "MockDatabaseConnector",
    "FederationService",
]

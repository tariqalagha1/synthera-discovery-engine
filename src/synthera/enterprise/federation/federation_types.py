"""Federation Types — connectors, adapters, normalization, federation models.

External nervous system of Synthera: connects the organization to external
systems without modifying internal structures.

Connector-based architecture, contract-first integrations, versioned
adapters, replaceable providers, additive federation, loose coupling,
failure isolation.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


# ── Federation Types ──

class ConnectorType(str, Enum):
    API = "API"
    DATABASE = "DATABASE"
    MODEL = "MODEL"
    ENGINE = "ENGINE"
    SERVICE = "SERVICE"
    ORGANIZATION = "ORGANIZATION"


class ConnectorStatus(str, Enum):
    DISCOVERED = "DISCOVERED"
    REGISTERED = "REGISTERED"
    CONNECTED = "CONNECTED"
    ACTIVE = "ACTIVE"
    DEGRADED = "DEGRADED"
    DISCONNECTED = "DISCONNECTED"
    FAILED = "FAILED"


class FederationDecision(str, Enum):
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    TRANSFORM = "TRANSFORM"
    ENRICH = "ENRICH"
    QUARANTINE = "QUARANTINE"


# ── Connector ──

@dataclass
class ConnectorConfig:
    """Configuration for an external connector."""
    config_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    connector_type: ConnectorType = ConnectorType.API
    endpoint: str = ""
    protocol: str = "HTTPS"
    auth_method: str = "API_KEY"
    timeout_seconds: int = 30
    retry_max: int = 3
    rate_limit_per_minute: int = 60

    def to_dict(self) -> dict:
        return {
            "config_id": self.config_id,
            "name": self.name,
            "connector_type": self.connector_type.value,
            "endpoint": self.endpoint,
            "protocol": self.protocol,
            "auth_method": self.auth_method,
            "timeout_seconds": self.timeout_seconds,
            "retry_max": self.retry_max,
            "rate_limit_per_minute": self.rate_limit_per_minute,
        }


# ── External Capability ──

@dataclass
class ExternalCapability:
    """A capability provided by an external system."""
    capability_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    connector_name: str = ""
    connector_type: ConnectorType = ConnectorType.API
    description: str = ""
    input_schema: dict = field(default_factory=dict)
    output_schema: dict = field(default_factory=dict)
    version: str = "1.0.0"
    status: ConnectorStatus = ConnectorStatus.DISCOVERED

    def to_dict(self) -> dict:
        return {
            "capability_id": self.capability_id,
            "name": self.name,
            "connector_name": self.connector_name,
            "connector_type": self.connector_type.value,
            "description": self.description,
            "version": self.version,
            "status": self.status.value,
        }


# ── External Artifact ──

@dataclass
class ExternalArtifact:
    """An artifact retrieved from or produced by an external system."""
    artifact_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    source: str = ""
    source_type: ConnectorType = ConnectorType.API
    raw_content: dict = field(default_factory=dict)
    normalized_content: dict = field(default_factory=dict)
    normalized: bool = False
    has_provenance: bool = False
    provenance_chain: list[str] = field(default_factory=list)
    retrieved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    sha256_hash: str = ""

    def compute_hash(self) -> str:
        content = f"{self.name}{self.source}{self.retrieved_at}"
        self.sha256_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.sha256_hash

    def to_dict(self) -> dict:
        return {
            "artifact_id": self.artifact_id,
            "name": self.name,
            "source": self.source,
            "source_type": self.source_type.value,
            "normalized": self.normalized,
            "has_provenance": self.has_provenance,
            "retrieved_at": self.retrieved_at,
            "sha256_hash": self.sha256_hash,
        }


# ── Federation Record ──

@dataclass
class FederationRecord:
    """Record of an external integration event."""
    record_id: str = field(default_factory=lambda: str(uuid4()))
    connector_name: str = ""
    capability_name: str = ""
    action: str = ""  # invoke, retrieve, publish, subscribe
    status: str = "SUCCESS"
    duration_ms: float = 0.0
    error: str = ""
    artifacts_exchanged: int = 0
    provenance_preserved: bool = False
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "connector_name": self.connector_name,
            "capability_name": self.capability_name,
            "action": self.action,
            "status": self.status,
            "duration_ms": self.duration_ms,
            "error": self.error,
            "artifacts_exchanged": self.artifacts_exchanged,
            "provenance_preserved": self.provenance_preserved,
            "timestamp": self.timestamp,
        }


# ── Connector Interface (pluggable) ──

class ExternalConnector(ABC):
    """Abstract external connector — pluggable integration point.

    Implementations:
    - APIConnector: REST/GraphQL APIs
    - DatabaseConnector: SQL/NoSQL databases
    - ModelConnector: External AI models
    - ServiceConnector: External services
    - OrganizationConnector: External organizations
    """

    @property
    @abstractmethod
    def config(self) -> ConnectorConfig:
        ...

    @abstractmethod
    def connect(self) -> bool:
        """Establish connection to the external system."""
        ...

    @abstractmethod
    def disconnect(self) -> bool:
        """Close the connection."""
        ...

    @abstractmethod
    def invoke(self, capability: str, params: dict) -> dict:
        """Invoke an external capability."""
        ...

    @abstractmethod
    def health_check(self) -> bool:
        """Check if the external system is healthy."""
        ...


# ── Adapter Interface ──

class ArtifactAdapter(ABC):
    """Abstract artifact adapter — translates external to internal.

    Normalizes external artifacts to meet internal contracts.
    Preserves provenance across the federation boundary.
    """

    @abstractmethod
    def adapt(self, external_artifact: ExternalArtifact,
              target_schema: dict) -> ExternalArtifact:
        """Adapt an external artifact to meet internal schema requirements.

        Returns the adapted artifact with normalized_content populated.
        """
        ...

    @abstractmethod
    def validate(self, artifact: ExternalArtifact) -> bool:
        """Validate that an artifact meets minimum quality standards."""
        ...


# ── Normalizer ──

class StandardNormalizer(ArtifactAdapter):
    """Standard normalizer — enriches artifacts with provenance and structure."""

    def adapt(self, external_artifact: ExternalArtifact,
              target_schema: dict) -> ExternalArtifact:
        artifact = external_artifact
        artifact.normalized_content = {
            "source": artifact.source,
            "source_type": artifact.source_type.value,
            "retrieved_at": artifact.retrieved_at,
            "data": artifact.raw_content,
            "provenance": {
                "origin": artifact.source,
                "retrieval_timestamp": artifact.retrieved_at,
                "sha256_hash": artifact.compute_hash(),
            },
        }
        artifact.normalized = True
        artifact.has_provenance = True
        artifact.provenance_chain.append(f"normalized:{artifact.sha256_hash}")
        return artifact

    def validate(self, artifact: ExternalArtifact) -> bool:
        return (
            artifact.normalized
            and artifact.has_provenance
            and len(artifact.sha256_hash) > 0
        )

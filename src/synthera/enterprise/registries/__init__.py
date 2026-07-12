"""Knowledge Registries — institutional memory for evidence-governed discovery.

Infrastructure domain. No control plane changes. No schema modifications.
No architecture redesign. Tenant-isolated. Append-only. SHA-256 chained.
"""

from synthera.enterprise.registries.registry_types import (
    EntryCategory,
    EvidenceStrength,
    SourceDomain,
    RegistryEntry,
    RegistryQuery,
    RegistryQueryResult,
    RegistryAnalytics,
    RegistryAuditEvent,
    RegistryError,
    RegistryDuplicateError,
    RegistryQueryError,
)
from synthera.enterprise.registries.evidence_registry import EvidenceRegistry
from synthera.enterprise.registries.mechanism_registry import MechanismRegistry
from synthera.enterprise.registries.discovery_registry import DiscoveryRegistry
from synthera.enterprise.registries.contradiction_registry import ContradictionRegistry
from synthera.enterprise.registries.registry_service import RegistryService

__all__ = [
    "EntryCategory",
    "EvidenceStrength",
    "SourceDomain",
    "RegistryEntry",
    "RegistryQuery",
    "RegistryQueryResult",
    "RegistryAnalytics",
    "RegistryAuditEvent",
    "RegistryError",
    "RegistryDuplicateError",
    "RegistryQueryError",
    "EvidenceRegistry",
    "MechanismRegistry",
    "DiscoveryRegistry",
    "ContradictionRegistry",
    "RegistryService",
]

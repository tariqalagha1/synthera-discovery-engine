"""Mechanism Registry — mechanism-disease-target-pathway relationships.

Tracks all discovered mechanisms across candidates. Enables queries like
"what targets relate to this disease?" and "what mechanisms has this drug
shown across all evaluations?"
"""

from __future__ import annotations
from datetime import datetime, timezone

from synthera.enterprise.registries.registry_types import (
    RegistryEntry, EntryCategory, EvidenceStrength, SourceDomain,
    RegistryAuditEvent, RegistryError,
)


class MechanismRegistry:
    """Mechanism-disease-target registry with graph-style querying.

    Indexes mechanisms, their targets, and associated diseases/pathways
    across all candidate evaluations for a tenant.
    """

    def __init__(self):
        self._entries: list[RegistryEntry] = []
        self._by_target: dict[str, list[int]] = {}     # target → indices
        self._by_mechanism: dict[str, list[int]] = {}   # mechanism → indices
        self._by_disease: dict[str, list[int]] = {}     # disease → indices
        self._by_drug: dict[str, list[int]] = {}        # drug → indices
        self._audit_events: list[RegistryAuditEvent] = []

    def add_mechanism(
        self,
        tenant_id: str,
        mechanism_name: str,
        drug_name: str = "",
        disease_name: str = "",
        target: str = "",
        pathway: str = "",
        confidence: float = 0.5,
        source_domains: list[SourceDomain] | None = None,
        source_candidate: str = "",
        description: str = "",
        provenance: dict | None = None,
    ) -> RegistryEntry:
        """Register a mechanism in the registry."""
        if not tenant_id:
            raise RegistryError("tenant_id is required")
        if not mechanism_name:
            raise RegistryError("mechanism_name is required")

        entry = RegistryEntry(
            tenant_id=tenant_id,
            category=EntryCategory.MECHANISM,
            drug_name=drug_name,
            disease_name=disease_name,
            target=target,
            mechanism=mechanism_name,
            evidence_strength=EvidenceStrength.MODERATE,
            source_domains=list(source_domains or [SourceDomain.MECHANISM]),
            source_candidates=[source_candidate] if source_candidate else [],
            confidence=confidence,
            key_finding=description,
            provenance=dict(provenance or {}),
            tags=[pathway] if pathway else [],
        )

        idx = len(self._entries)
        self._entries.append(entry)

        # Index
        if target:
            tgt = target.lower()
            self._by_target.setdefault(tgt, []).append(idx)
        mech = mechanism_name.lower()
        self._by_mechanism.setdefault(mech, []).append(idx)
        if disease_name:
            dis = disease_name.lower()
            self._by_disease.setdefault(dis, []).append(idx)
        if drug_name:
            drg = drug_name.lower()
            self._by_drug.setdefault(drg, []).append(idx)

        self._audit("MECHANISM_REGISTERED", tenant_id, entry.entry_id, {})
        return entry

    def query_by_target(self, tenant_id: str, target: str) -> list[RegistryEntry]:
        """Find all mechanisms associated with a target."""
        indices = self._by_target.get(target.lower(), [])
        return [self._entries[i] for i in indices
                if self._entries[i].tenant_id == tenant_id]

    def query_by_mechanism(self, tenant_id: str, mechanism: str) -> list[RegistryEntry]:
        """Find all entries for a specific mechanism."""
        indices = self._by_mechanism.get(mechanism.lower(), [])
        return [self._entries[i] for i in indices
                if self._entries[i].tenant_id == tenant_id]

    def query_by_disease(self, tenant_id: str, disease: str) -> list[RegistryEntry]:
        """Find all mechanisms associated with a disease."""
        indices = self._by_disease.get(disease.lower(), [])
        return [self._entries[i] for i in indices
                if self._entries[i].tenant_id == tenant_id]

    def query_by_drug(self, tenant_id: str, drug: str) -> list[RegistryEntry]:
        """Find all mechanisms associated with a drug."""
        indices = self._by_drug.get(drug.lower(), [])
        return [self._entries[i] for i in indices
                if self._entries[i].tenant_id == tenant_id]

    def get_related_targets(self, tenant_id: str, mechanism: str) -> list[str]:
        """Get all targets associated with a mechanism."""
        entries = self.query_by_mechanism(tenant_id, mechanism)
        targets: set[str] = set()
        for e in entries:
            if e.target:
                targets.add(e.target)
        return sorted(targets)

    def get_related_mechanisms(self, tenant_id: str, target: str) -> list[str]:
        """Get all mechanisms associated with a target."""
        entries = self.query_by_target(tenant_id, target)
        mechanisms: set[str] = set()
        for e in entries:
            if e.mechanism:
                mechanisms.add(e.mechanism)
        return sorted(mechanisms)

    def get_mechanism_count(self, tenant_id: str) -> int:
        """Count unique mechanisms for a tenant."""
        mechanisms: set[str] = set()
        for e in self._entries:
            if e.tenant_id == tenant_id and e.mechanism:
                mechanisms.add(e.mechanism.lower())
        return len(mechanisms)

    def _audit(self, event_type: str, tenant_id: str, entry_id: str,
               detail: dict) -> RegistryAuditEvent:
        previous_hash = ""
        if self._audit_events:
            previous_hash = self._audit_events[-1].compute_hash()

        event = RegistryAuditEvent(
            tenant_id=tenant_id, event_type=event_type,
            entry_id=entry_id, entry_category="MECHANISM",
            detail=detail, previous_hash=previous_hash,
        )
        self._audit_events.append(event)
        return event

    def get_audit_trail(self, tenant_id: str = "") -> list[dict]:
        events = self._audit_events
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        return [e.to_dict() for e in events]

    def verify_audit_chain(self, tenant_id: str = "") -> bool:
        events = self._audit_events
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        for i in range(1, len(events)):
            if events[i].previous_hash != events[i - 1].compute_hash():
                return False
        return True

"""Contradiction Registry — cross-candidate contradiction patterns.

Tracks contradictory evidence across candidates. Enables queries like:
- "Does this mechanism have conflicting evidence across studies?"
- "What contradictions have we accumulated for this target?"
- "Which drug-disease pairs have the most contradictory signals?"

Contradictions are preserved per governance rules — never suppressed,
never resolved without evidence, always surfaced.
"""

from __future__ import annotations

from synthera.enterprise.registries.registry_types import (
    RegistryEntry, EntryCategory, EvidenceStrength, SourceDomain,
    RegistryAuditEvent, RegistryError,
)


class ContradictionRegistry:
    """Cross-candidate contradiction tracking.

    Accumulates contradictory signals across all candidate evaluations.
    Contradictions are additive — they accumulate, never overwrite.
    """

    def __init__(self):
        self._entries: list[RegistryEntry] = []

    def add_contradiction(
        self,
        tenant_id: str,
        drug_name: str = "",
        disease_name: str = "",
        mechanism: str = "",
        target: str = "",
        contradiction_description: str = "",
        source_candidates: list[str] | None = None,
        source_domain: SourceDomain = SourceDomain.MECHANISM,
        provenance: dict | None = None,
    ) -> RegistryEntry:
        """Register a contradiction found during evidence evaluation.

        Contradictions accumulate — the same drug/mechanism pair can
        have multiple contradictory signals from different sources.
        """
        if not tenant_id:
            raise RegistryError("tenant_id is required")

        entry = RegistryEntry(
            tenant_id=tenant_id,
            category=EntryCategory.CONTRADICTION,
            drug_name=drug_name,
            disease_name=disease_name,
            mechanism=mechanism,
            target=target,
            evidence_strength=EvidenceStrength.CONTRADICTED,
            source_domains=[source_domain],
            source_candidates=list(source_candidates or []),
            key_finding=contradiction_description,
            provenance=dict(provenance or {}),
            tags=["CONTRADICTION"],
        )
        self._entries.append(entry)
        return entry

    def get_contradictions_for_drug(self, tenant_id: str, drug: str) -> list[RegistryEntry]:
        """All accumulated contradictions for a drug."""
        return [
            e for e in self._entries
            if e.tenant_id == tenant_id
            and drug.lower() in e.drug_name.lower()
        ]

    def get_contradictions_for_mechanism(self, tenant_id: str,
                                          mechanism: str) -> list[RegistryEntry]:
        """All contradictions for a mechanism."""
        return [
            e for e in self._entries
            if e.tenant_id == tenant_id
            and mechanism.lower() in e.mechanism.lower()
        ]

    def get_contradictions_for_target(self, tenant_id: str, target: str) -> list[RegistryEntry]:
        """All contradictions for a target."""
        return [
            e for e in self._entries
            if e.tenant_id == tenant_id
            and target.lower() in e.target.lower()
        ]

    def get_contradiction_count(self, tenant_id: str) -> int:
        """Total contradictions accumulated."""
        return len([e for e in self._entries if e.tenant_id == tenant_id])

    def get_most_contradicted_drugs(self, tenant_id: str, limit: int = 10) -> list[dict]:
        """Drugs with the most accumulated contradictions."""
        counts: dict[str, int] = {}
        for e in self._entries:
            if e.tenant_id == tenant_id and e.drug_name:
                drug = e.drug_name.lower()
                counts[drug] = counts.get(drug, 0) + 1

        sorted_drugs = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:limit]
        return [{"drug": drug, "contradiction_count": count} for drug, count in sorted_drugs]

    def get_most_contradicted_mechanisms(self, tenant_id: str, limit: int = 10) -> list[dict]:
        """Mechanisms with the most accumulated contradictions."""
        counts: dict[str, int] = {}
        for e in self._entries:
            if e.tenant_id == tenant_id and e.mechanism:
                mech = e.mechanism.lower()
                counts[mech] = counts.get(mech, 0) + 1

        sorted_mechs = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:limit]
        return [{"mechanism": mech, "contradiction_count": count}
                for mech, count in sorted_mechs]

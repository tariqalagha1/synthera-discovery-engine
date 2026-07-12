"""Discovery Registry — preserves successful and failed hypotheses with provenance.

Every generated hypothesis (whether COMPLETED, KILLED, or REVISED) is
archived here. Failed hypotheses are preserved alongside successful ones
per governance rules. This is the institutional memory of what was tried,
what worked, and what didn't.
"""

from __future__ import annotations
from datetime import datetime, timezone

from synthera.enterprise.registries.registry_types import (
    RegistryEntry, EntryCategory, EvidenceStrength, SourceDomain,
    RegistryAuditEvent, RegistryError,
)


class DiscoveryRegistry:
    """Hypothesis preservation registry — success AND failure.

    Every candidate workflow produces hypotheses. This registry archives
    them with full provenance so the platform can answer:
    - "What have we tried for this disease?"
    - "What failed and why?"
    - "What hypotheses did this drug generate across all evaluations?"
    """

    def __init__(self):
        self._entries: list[RegistryEntry] = []

    def archive_hypothesis(
        self,
        tenant_id: str,
        drug_name: str,
        disease_name: str,
        hypothesis: str,
        outcome: str,                    # "SUCCESS", "FAILURE", "INCONCLUSIVE", "REVISED"
        workflow_id: str = "",
        confidence: float = 0.0,
        reason: str = "",                # Why it succeeded/failed
        evidence_summary: str = "",
        provenance: dict | None = None,
    ) -> RegistryEntry:
        """Archive a hypothesis — successful or failed.

        Failed hypotheses are preserved with the same fidelity as
        successful ones. Governance: negative evidence must never be
        suppressed.
        """
        if not tenant_id:
            raise RegistryError("tenant_id is required")

        is_failure = outcome.upper() in ("FAILURE", "KILLED", "INCONCLUSIVE")
        category = EntryCategory.FAILED_HYPOTHESIS if is_failure else EntryCategory.DISCOVERY_HYPOTHESIS

        entry = RegistryEntry(
            tenant_id=tenant_id,
            category=category,
            drug_name=drug_name,
            disease_name=disease_name,
            key_finding=hypothesis,
            evidence_strength=EvidenceStrength.WEAK if is_failure else EvidenceStrength.MODERATE,
            source_candidates=[workflow_id] if workflow_id else [],
            confidence=confidence,
            provenance=dict(provenance or {}),
            tags=[outcome.upper(), reason] if reason else [outcome.upper()],
        )
        self._entries.append(entry)
        return entry

    def get_hypotheses_for_disease(self, tenant_id: str, disease: str) -> list[RegistryEntry]:
        """All hypotheses (success + failure) for a disease."""
        return [
            e for e in self._entries
            if e.tenant_id == tenant_id
            and disease.lower() in e.disease_name.lower()
        ]

    def get_hypotheses_for_drug(self, tenant_id: str, drug: str) -> list[RegistryEntry]:
        """All hypotheses for a drug across diseases."""
        return [
            e for e in self._entries
            if e.tenant_id == tenant_id
            and drug.lower() in e.drug_name.lower()
        ]

    def get_successful(self, tenant_id: str,
                       disease: str = "", drug: str = "") -> list[RegistryEntry]:
        """Only successful hypotheses."""
        results = [
            e for e in self._entries
            if e.tenant_id == tenant_id
            and e.category == EntryCategory.DISCOVERY_HYPOTHESIS
        ]
        if disease:
            results = [e for e in results if disease.lower() in e.disease_name.lower()]
        if drug:
            results = [e for e in results if drug.lower() in e.drug_name.lower()]
        return results

    def get_failed(self, tenant_id: str,
                   disease: str = "", drug: str = "") -> list[RegistryEntry]:
        """Only failed hypotheses — negative evidence archive."""
        results = [
            e for e in self._entries
            if e.tenant_id == tenant_id
            and e.category == EntryCategory.FAILED_HYPOTHESIS
        ]
        if disease:
            results = [e for e in results if disease.lower() in e.disease_name.lower()]
        if drug:
            results = [e for e in results if drug.lower() in e.drug_name.lower()]
        return results

    def get_success_rate(self, tenant_id: str,
                         disease: str = "", drug: str = "") -> dict:
        """Compute success rate for a given scope."""
        total = self.get_hypotheses_for_disease(tenant_id, disease) if disease else \
                self.get_hypotheses_for_drug(tenant_id, drug) if drug else \
                [e for e in self._entries if e.tenant_id == tenant_id]

        successful = [e for e in total if e.category == EntryCategory.DISCOVERY_HYPOTHESIS]
        failed = [e for e in total if e.category == EntryCategory.FAILED_HYPOTHESIS]

        return {
            "total": len(total),
            "successful": len(successful),
            "failed": len(failed),
            "success_rate": round(len(successful) / max(len(total), 1), 4),
        }

    def get_hypothesis_count(self, tenant_id: str) -> int:
        """Total archived hypotheses for a tenant."""
        return len([e for e in self._entries if e.tenant_id == tenant_id])

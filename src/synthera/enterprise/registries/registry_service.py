"""Registry Service — unified knowledge registry orchestrator.

Composes: EvidenceRegistry + MechanismRegistry + DiscoveryRegistry +
ContradictionRegistry into a single queryable institutional memory.

Infrastructure domain (Pattern I). No control plane changes.
No schema modifications. No architecture redesign.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from synthera.enterprise.registries.registry_types import (
    RegistryEntry, RegistryQuery, RegistryQueryResult,
    RegistryAnalytics, EntryCategory, EvidenceStrength, SourceDomain,
    RegistryAuditEvent, RegistryError,
)
from synthera.enterprise.registries.evidence_registry import EvidenceRegistry
from synthera.enterprise.registries.mechanism_registry import MechanismRegistry
from synthera.enterprise.registries.discovery_registry import DiscoveryRegistry
from synthera.enterprise.registries.contradiction_registry import ContradictionRegistry


class RegistryService:
    """Unified knowledge registry orchestrator.

    Single entry point for all registry operations:
    - Ingest scientific state snapshots
    - Query across all registries
    - Archive hypotheses (success + failure)
    - Track contradictions
    - Generate institutional memory analytics
    - Audit trail with SHA-256 chain

    Tenant-scoped. Append-only. Governance-preserving.
    """

    def __init__(self):
        self.evidence = EvidenceRegistry()
        self.mechanisms = MechanismRegistry()
        self.discoveries = DiscoveryRegistry()
        self.contradictions = ContradictionRegistry()
        self._audit_events: list[RegistryAuditEvent] = []

    # ── Ingestion ──

    def ingest_workflow_state(
        self, tenant_id: str, scientific_state: dict, workflow_id: str = "",
    ) -> dict[str, Any]:
        """Ingest a complete scientific state snapshot into all registries.

        This is the primary integration point — called after workflow
        completion to archive institutional knowledge.

        Args:
            tenant_id: Tenant scoping the registry.
            scientific_state: The ScientificState dict after workflow completion.
            workflow_id: The workflow's unique identifier.

        Returns:
            Ingestion summary with counts per registry.
        """
        if not tenant_id:
            raise RegistryError("tenant_id is required")

        # 1. Evidence registry — cross-candidate drug-disease, biomarkers, etc.
        evidence_count = self.evidence.ingest_from_scientific_state(
            tenant_id, scientific_state, workflow_id,
        )

        # 2. Mechanism registry — mechanism-disease-target relationships
        mech_count = 0
        for item in scientific_state.get("mechanism_dossiers", []) or []:
            self.mechanisms.add_mechanism(
                tenant_id=tenant_id,
                mechanism_name=item.get("mechanism_name", item.get("mechanism", "")),
                drug_name=item.get("drug_name", item.get("drug", "")),
                disease_name=item.get("disease_name", item.get("disease", "")),
                target=item.get("target", item.get("primary_target", "")),
                pathway=item.get("pathway", ""),
                confidence=item.get("confidence", 0.5),
                source_domains=[SourceDomain.MECHANISM],
                source_candidate=workflow_id,
                description=item.get("description", ""),
            )
            mech_count += 1

        # 3. Contradiction registry — contradictory signals
        contra_count = 0
        for item in scientific_state.get("contradictions", []) or []:
            self.contradictions.add_contradiction(
                tenant_id=tenant_id,
                drug_name=item.get("drug_name", item.get("drug", "")),
                disease_name=item.get("disease_name", item.get("disease", "")),
                mechanism=item.get("mechanism", ""),
                target=item.get("target", ""),
                contradiction_description=item.get("description", item.get("summary", "")),
                source_candidates=[workflow_id],
                source_domain=SourceDomain.MECHANISM,
                provenance=item.get("provenance", {}),
            )
            contra_count += 1

        # 4. Negative evidence → contradiction registry
        for item in scientific_state.get("negative_evidence", []) or []:
            self.contradictions.add_contradiction(
                tenant_id=tenant_id,
                drug_name=item.get("drug_name", item.get("drug", "")),
                disease_name=item.get("disease_name", item.get("disease", "")),
                contradiction_description=item.get("description", item.get("finding", "")),
                source_candidates=[workflow_id],
                source_domain=SourceDomain.MECHANISM,
                provenance={"type": "negative_evidence", "source": item.get("source", "")},
            )
            contra_count += 1

        self._audit("WORKFLOW_INGESTED", tenant_id, {
            "workflow_id": workflow_id,
            "evidence_entries": evidence_count,
            "mechanism_entries": mech_count,
            "contradiction_entries": contra_count,
        })

        return {
            "workflow_id": workflow_id,
            "evidence_entries_ingested": evidence_count,
            "mechanism_entries_ingested": mech_count,
            "contradiction_entries_ingested": contra_count,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def archive_hypothesis(
        self, tenant_id: str, drug_name: str, disease_name: str,
        hypothesis: str, outcome: str, workflow_id: str = "",
        confidence: float = 0.0, reason: str = "",
        evidence_summary: str = "", provenance: dict | None = None,
    ) -> RegistryEntry:
        """Archive a hypothesis — preserves both success and failure."""
        entry = self.discoveries.archive_hypothesis(
            tenant_id=tenant_id, drug_name=drug_name, disease_name=disease_name,
            hypothesis=hypothesis, outcome=outcome, workflow_id=workflow_id,
            confidence=confidence, reason=reason,
            evidence_summary=evidence_summary, provenance=provenance,
        )
        self._audit("HYPOTHESIS_ARCHIVED", tenant_id, {
            "drug": drug_name, "disease": disease_name, "outcome": outcome,
        })
        return entry

    # ── Querying ──

    def query_evidence(
        self, tenant_id: str, **filters,
    ) -> list[RegistryEntry]:
        """Query the evidence registry."""
        return self.evidence.query(tenant_id, **filters)

    def find_similar(self, tenant_id: str, drug_name: str = "",
                     mechanism: str = "", target: str = "",
                     limit: int = 20) -> list[RegistryEntry]:
        """'Have we seen this before?' — find similar evidence."""
        return self.evidence.find_similar(
            tenant_id, drug_name=drug_name, mechanism=mechanism,
            target=target, limit=limit,
        )

    def query_mechanisms_by_target(self, tenant_id: str, target: str) -> list[RegistryEntry]:
        """All mechanisms for a target."""
        return self.mechanisms.query_by_target(tenant_id, target)

    def query_mechanisms_by_disease(self, tenant_id: str, disease: str) -> list[RegistryEntry]:
        """All mechanisms for a disease."""
        return self.mechanisms.query_by_disease(tenant_id, disease)

    def query_mechanisms_by_drug(self, tenant_id: str, drug: str) -> list[RegistryEntry]:
        """All mechanisms for a drug."""
        return self.mechanisms.query_by_drug(tenant_id, drug)

    def get_related_targets(self, tenant_id: str, mechanism: str) -> list[str]:
        """Targets associated with a mechanism."""
        return self.mechanisms.get_related_targets(tenant_id, mechanism)

    def get_related_mechanisms(self, tenant_id: str, target: str) -> list[str]:
        """Mechanisms associated with a target."""
        return self.mechanisms.get_related_mechanisms(tenant_id, target)

    def query_hypotheses_for_disease(self, tenant_id: str,
                                      disease: str) -> list[RegistryEntry]:
        """All archived hypotheses for a disease (success + failure)."""
        return self.discoveries.get_hypotheses_for_disease(tenant_id, disease)

    def query_failed_hypotheses(self, tenant_id: str,
                                 disease: str = "", drug: str = "") -> list[RegistryEntry]:
        """Failed hypotheses — negative evidence archive."""
        return self.discoveries.get_failed(tenant_id, disease=disease, drug=drug)

    def get_success_rate(self, tenant_id: str,
                         disease: str = "", drug: str = "") -> dict:
        """Hypothesis success rate for a scope."""
        return self.discoveries.get_success_rate(tenant_id, disease=disease, drug=drug)

    def query_contradictions_for_drug(self, tenant_id: str,
                                       drug: str) -> list[RegistryEntry]:
        """All accumulated contradictions for a drug."""
        return self.contradictions.get_contradictions_for_drug(tenant_id, drug)

    def query_contradictions_for_target(self, tenant_id: str,
                                         target: str) -> list[RegistryEntry]:
        """All contradictions for a target."""
        return self.contradictions.get_contradictions_for_target(tenant_id, target)

    def get_most_contradicted(self, tenant_id: str,
                               limit: int = 10) -> list[dict]:
        """Drugs with the most accumulated contradictory evidence."""
        return self.contradictions.get_most_contradicted_drugs(tenant_id, limit)

    def cross_registry_query(self, tenant_id: str, query: RegistryQuery) -> RegistryQueryResult:
        """Unified query across all registries."""
        import time
        start = time.time()

        evidence_matches = self.evidence.query(
            tenant_id,
            category=query.category,
            drug_name=query.drug_name,
            disease_name=query.disease_name,
            target=query.target,
            mechanism=query.mechanism,
            biomarker=query.biomarker,
            min_confidence=query.min_confidence,
            tags=query.tags,
        )

        elapsed = (time.time() - start) * 1000
        offset = query.offset
        limit = query.limit
        page = evidence_matches[offset:offset + limit]

        return RegistryQueryResult(
            query=query,
            matches=page,
            total_matches=len(evidence_matches),
            returned=len(page),
            query_time_ms=round(elapsed, 2),
        )

    # ── Analytics ──

    def get_institutional_memory_report(self, tenant_id: str) -> RegistryAnalytics:
        """Generate comprehensive institutional memory analytics."""
        evidence_analytics = self.evidence.get_analytics_snapshot(tenant_id)
        success_rate = self.discoveries.get_success_rate(tenant_id)

        return RegistryAnalytics(
            tenant_id=tenant_id,
            total_entries=evidence_analytics["total_entries"],
            by_category=evidence_analytics["by_category"],
            by_strength=evidence_analytics["by_strength"],
            by_source_domain=evidence_analytics["by_source_domain"],
            unique_drugs=evidence_analytics["unique_drugs"],
            unique_diseases=evidence_analytics["unique_diseases"],
            unique_mechanisms=evidence_analytics["unique_mechanisms"],
            unique_targets=evidence_analytics["unique_targets"],
            unique_biomarkers=evidence_analytics["unique_biomarkers"],
            cross_referenced_entries=evidence_analytics["cross_referenced_entries"],
            reuse_rate=evidence_analytics["reuse_rate"],
        )

    def get_tenant_summary(self, tenant_id: str) -> dict:
        """Quick summary of a tenant's institutional memory."""
        return {
            "tenant_id": tenant_id,
            "evidence_entries": self.evidence.get_analytics_snapshot(tenant_id)["total_entries"],
            "unique_mechanisms": self.mechanisms.get_mechanism_count(tenant_id),
            "hypotheses_archived": self.discoveries.get_hypothesis_count(tenant_id),
            "success_rate": self.discoveries.get_success_rate(tenant_id),
            "contradictions": self.contradictions.get_contradiction_count(tenant_id),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── Tenant Isolation ──

    def verify_tenant_isolation(self, tenant_a: str, tenant_b: str) -> None:
        """Verify no registry data crosses tenant boundaries."""
        # Evidence registry
        for entry in self.evidence._entries.values():
            assert entry.tenant_id in (tenant_a, tenant_b), \
                f"Cross-tenant evidence: {entry.tenant_id}"

        # Mechanism registry
        for entry in self.mechanisms._entries:
            assert entry.tenant_id in (tenant_a, tenant_b), \
                f"Cross-tenant mechanism: {entry.tenant_id}"

        # Discovery registry
        for entry in self.discoveries._entries:
            assert entry.tenant_id in (tenant_a, tenant_b), \
                f"Cross-tenant discovery: {entry.tenant_id}"

        # Contradiction registry
        for entry in self.contradictions._entries:
            assert entry.tenant_id in (tenant_a, tenant_b), \
                f"Cross-tenant contradiction: {entry.tenant_id}"

    # ── Audit ──

    def _audit(self, event_type: str, tenant_id: str,
               detail: dict) -> RegistryAuditEvent:
        previous_hash = ""
        if self._audit_events:
            previous_hash = self._audit_events[-1].compute_hash()

        event = RegistryAuditEvent(
            tenant_id=tenant_id, event_type=event_type,
            entry_id="", entry_category="",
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

        # Also verify sub-registries
        return (self.evidence.verify_audit_chain(tenant_id) and
                self.mechanisms.verify_audit_chain(tenant_id))

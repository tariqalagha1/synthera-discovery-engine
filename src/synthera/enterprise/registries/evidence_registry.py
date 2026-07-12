"""Evidence Registry — cross-candidate drug-disease, biomarker, and endpoint evidence.

Reads from scientific_state evidence fields and indexes entries for
cross-candidate querying. Append-only, tenant-isolated, provenance-tracked.
"""

from __future__ import annotations
from datetime import datetime, timezone

from synthera.enterprise.registries.registry_types import (
    RegistryEntry, EntryCategory, EvidenceStrength, SourceDomain,
    RegistryAuditEvent, RegistryError, RegistryDuplicateError,
)


class EvidenceRegistry:
    """Cross-candidate evidence index with deduplication and enrichment.

    Ingests evidence from scientific_state fields and builds a
    queryable registry that persists across candidate evaluations.
    """

    def __init__(self):
        self._entries: dict[str, RegistryEntry] = {}  # fingerprint → entry
        self._by_tenant: dict[str, list[str]] = {}     # tenant_id → [fingerprints]
        self._audit_events: list[RegistryAuditEvent] = []

    # ── Ingestion ──

    def ingest_evidence(
        self,
        tenant_id: str,
        category: EntryCategory,
        drug_name: str,
        disease_name: str = "",
        target: str = "",
        mechanism: str = "",
        biomarker: str = "",
        evidence_strength: EvidenceStrength = EvidenceStrength.MODERATE,
        source_domains: list[SourceDomain] | None = None,
        source_candidate: str = "",
        confidence: float = 0.0,
        supporting_count: int = 0,
        contradicting_count: int = 0,
        key_finding: str = "",
        provenance: dict | None = None,
        tags: list[str] | None = None,
    ) -> RegistryEntry:
        """Ingest a piece of evidence into the registry.

        If the evidence already exists (same tenant + category + drug +
        disease + target + mechanism + biomarker), it is enriched rather
        than duplicated — source_candidates and source_domains are merged.
        """
        if not tenant_id:
            raise RegistryError("tenant_id is required")

        entry = RegistryEntry(
            tenant_id=tenant_id,
            category=category,
            drug_name=drug_name,
            disease_name=disease_name,
            target=target,
            mechanism=mechanism,
            biomarker=biomarker,
            evidence_strength=evidence_strength,
            source_domains=list(source_domains or []),
            source_candidates=[source_candidate] if source_candidate else [],
            confidence=confidence,
            supporting_count=supporting_count,
            contradicting_count=contradicting_count,
            key_finding=key_finding,
            provenance=dict(provenance or {}),
            tags=list(tags or []),
        )

        fingerprint = entry.compute_fingerprint()

        if fingerprint in self._entries:
            # Enrich existing entry
            existing = self._entries[fingerprint]
            existing.version += 1
            existing.updated_at = datetime.now(timezone.utc).isoformat()

            # Merge source candidates (no duplicates)
            for c in entry.source_candidates:
                if c not in existing.source_candidates:
                    existing.source_candidates.append(c)

            # Merge source domains
            for d in entry.source_domains:
                if d not in existing.source_domains:
                    existing.source_domains.append(d)

            # Update confidence to best available
            if confidence > existing.confidence:
                existing.confidence = confidence

            # Accumulate counts
            existing.supporting_count += supporting_count
            existing.contradicting_count += contradicting_count

            # Upgrade evidence strength if enriched from multiple domains
            if len(existing.source_domains) >= 3:
                existing.evidence_strength = EvidenceStrength.STRONG
            elif len(existing.source_domains) >= 2:
                existing.evidence_strength = EvidenceStrength.MODERATE

            # Merge tags
            for t in (tags or []):
                if t not in existing.tags:
                    existing.tags.append(t)

            # Merge provenance
            existing.provenance.update(entry.provenance)

            self._audit("ENTRY_ENRICHED", tenant_id, existing.entry_id,
                         existing.category.value, {
                             "version": existing.version,
                             "added_candidates": entry.source_candidates,
                             "added_domains": [d.value for d in entry.source_domains],
                         })
            return existing

        # New entry
        self._entries[fingerprint] = entry
        if tenant_id not in self._by_tenant:
            self._by_tenant[tenant_id] = []
        self._by_tenant[tenant_id].append(fingerprint)

        self._audit("ENTRY_CREATED", tenant_id, entry.entry_id,
                     entry.category.value, {
                         "drug": drug_name,
                         "disease": disease_name,
                         "mechanism": mechanism,
                         "strength": evidence_strength.value,
                     })
        return entry

    def ingest_from_scientific_state(
        self, tenant_id: str, scientific_state: dict, workflow_id: str = "",
    ) -> int:
        """Batch-ingest all evidence from a scientific_state snapshot.

        Extracts drug-disease pairs, mechanisms, biomarkers, safety signals,
        and contradictions from the state and indexes them.

        Returns: number of new/enriched entries.
        """
        count = 0

        # 1. Literature evidence → drug-disease pairs, mechanisms
        for item in scientific_state.get("literature_evidence", []) or []:
            drug = item.get("drug_name", item.get("drug", ""))
            disease = item.get("disease_name", item.get("disease", ""))
            mechanism = item.get("mechanism", "")
            finding = item.get("finding", item.get("summary", ""))
            conf = item.get("confidence", 0.5)

            if drug and disease:
                self.ingest_evidence(
                    tenant_id, EntryCategory.DRUG_DISEASE_PAIR,
                    drug_name=drug, disease_name=disease,
                    source_domains=[SourceDomain.LITERATURE],
                    source_candidate=workflow_id, confidence=conf,
                    key_finding=finding,
                    provenance={"source": "literature", "item_id": item.get("id", "")},
                )
                count += 1

            if mechanism:
                self.ingest_evidence(
                    tenant_id, EntryCategory.MECHANISM,
                    drug_name=drug, mechanism=mechanism,
                    source_domains=[SourceDomain.LITERATURE],
                    source_candidate=workflow_id, confidence=conf,
                    key_finding=mechanism,
                )
                count += 1

        # 2. RWE evidence → drug-disease, population signals
        for item in scientific_state.get("rwe_evidence", []) or []:
            drug = item.get("drug_name", item.get("drug", ""))
            disease = item.get("disease_name", item.get("disease", ""))
            conf = item.get("confidence", item.get("signal_strength", 0.5))

            if drug and disease:
                self.ingest_evidence(
                    tenant_id, EntryCategory.DRUG_DISEASE_PAIR,
                    drug_name=drug, disease_name=disease,
                    source_domains=[SourceDomain.RWE],
                    source_candidate=workflow_id, confidence=conf,
                    key_finding=item.get("finding", item.get("summary", "")),
                )
                count += 1

        # 3. Mechanism dossiers → mechanisms, targets, pathways
        for item in scientific_state.get("mechanism_dossiers", []) or []:
            drug = item.get("drug_name", item.get("drug", ""))
            mechanism = item.get("mechanism_name", item.get("mechanism", ""))
            target = item.get("target", item.get("primary_target", ""))
            pathway = item.get("pathway", "")
            conf = item.get("confidence", 0.5)

            if mechanism:
                self.ingest_evidence(
                    tenant_id, EntryCategory.MECHANISM,
                    drug_name=drug, mechanism=mechanism,
                    target=target,
                    source_domains=[SourceDomain.MECHANISM],
                    source_candidate=workflow_id, confidence=conf,
                    key_finding=item.get("description", mechanism),
                    tags=[pathway] if pathway else [],
                )
                count += 1

            if target:
                self.ingest_evidence(
                    tenant_id, EntryCategory.TARGET,
                    drug_name=drug, target=target,
                    source_domains=[SourceDomain.MECHANISM],
                    source_candidate=workflow_id, confidence=conf,
                    key_finding=item.get("description", ""),
                )
                count += 1

        # 4. Serendipity signals → novel drug-disease pairs
        for item in scientific_state.get("serendipity_signals", []) or []:
            drug = item.get("drug_name", item.get("drug", ""))
            disease = item.get("disease_name", item.get("disease", ""))
            conf = item.get("confidence", item.get("signal_score", 0.3))

            if drug and disease:
                self.ingest_evidence(
                    tenant_id, EntryCategory.DRUG_DISEASE_PAIR,
                    drug_name=drug, disease_name=disease,
                    source_domains=[SourceDomain.SERENDIPITY],
                    source_candidate=workflow_id, confidence=conf,
                    evidence_strength=EvidenceStrength.WEAK,
                    key_finding=item.get("signal_description", ""),
                )
                count += 1

        # 5. Translational assessments → translational findings
        for item in scientific_state.get("translational_assessments", []) or []:
            dim = item.get("dimension", "")
            score = item.get("score", 0.0)
            gaps = item.get("gaps", [])

            if dim:
                self.ingest_evidence(
                    tenant_id, EntryCategory.TRANSLATIONAL_FINDING,
                    drug_name=item.get("drug_name", ""),
                    disease_name=item.get("disease_name", ""),
                    source_domains=[SourceDomain.TRANSLATIONAL],
                    source_candidate=workflow_id, confidence=score,
                    key_finding=dim,
                    tags=gaps,
                )
                count += 1

        return count

    # ── Querying ──

    def query(self, tenant_id: str, **filters) -> list[RegistryEntry]:
        """Query registry entries for a tenant with optional filters.

        Filter keys: category, drug_name, disease_name, target, mechanism,
                     biomarker, tags, min_confidence, limit, offset.
        """
        fps = self._by_tenant.get(tenant_id, [])
        results = [self._entries[fp] for fp in fps if fp in self._entries]

        # Apply filters
        if "category" in filters and filters["category"]:
            cat = filters["category"]
            results = [e for e in results if e.category == cat]

        if "drug_name" in filters and filters["drug_name"]:
            name = filters["drug_name"].lower()
            results = [e for e in results if name in e.drug_name.lower()]

        if "disease_name" in filters and filters["disease_name"]:
            name = filters["disease_name"].lower()
            results = [e for e in results if name in e.disease_name.lower()]

        if "target" in filters and filters["target"]:
            tgt = filters["target"].lower()
            results = [e for e in results if tgt in e.target.lower()]

        if "mechanism" in filters and filters["mechanism"]:
            mech = filters["mechanism"].lower()
            results = [e for e in results if mech in e.mechanism.lower()]

        if "biomarker" in filters and filters["biomarker"]:
            bio = filters["biomarker"].lower()
            results = [e for e in results if bio in e.biomarker.lower()]

        if "tags" in filters and filters["tags"]:
            tag_list = filters["tags"]
            results = [e for e in results if any(t in e.tags for t in tag_list)]

        if "min_confidence" in filters:
            min_c = filters["min_confidence"]
            results = [e for e in results if e.confidence >= min_c]

        if "evidence_strength" in filters and filters["evidence_strength"]:
            min_strength = filters["evidence_strength"]
            strength_order = {
                EvidenceStrength.UNKNOWN: 0, EvidenceStrength.WEAK: 1,
                EvidenceStrength.CONTRADICTED: 2, EvidenceStrength.MODERATE: 3,
                EvidenceStrength.STRONG: 4,
            }
            min_val = strength_order.get(min_strength, 0)
            results = [e for e in results
                       if strength_order.get(e.evidence_strength, 0) >= min_val]

        # Sort by confidence descending
        results.sort(key=lambda e: (len(e.source_domains), e.confidence), reverse=True)

        # Paginate
        offset = filters.get("offset", 0)
        limit = filters.get("limit", 50)
        return results[offset:offset + limit]

    def query_count(self, tenant_id: str, **filters) -> int:
        """Count matching entries (without pagination)."""
        return len(self.query(tenant_id, **filters))

    def find_similar(self, tenant_id: str, drug_name: str = "",
                     mechanism: str = "", target: str = "",
                     limit: int = 20) -> list[RegistryEntry]:
        """Find entries similar to the given parameters. Useful for
        'have we seen this before?' queries."""
        fps = self._by_tenant.get(tenant_id, [])
        scored = []

        for fp in fps:
            entry = self._entries[fp]
            score = 0
            if drug_name and drug_name.lower() in entry.drug_name.lower():
                score += 3
            if mechanism and mechanism.lower() in entry.mechanism.lower():
                score += 2
            if target and target.lower() in entry.target.lower():
                score += 2
            if score > 0:
                scored.append((score, entry))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [entry for _, entry in scored[:limit]]

    def get_by_candidate(self, tenant_id: str, workflow_id: str) -> list[RegistryEntry]:
        """Get all registry entries sourced from a specific candidate workflow."""
        fps = self._by_tenant.get(tenant_id, [])
        return [
            self._entries[fp] for fp in fps
            if fp in self._entries and workflow_id in self._entries[fp].source_candidates
        ]

    # ── Analytics ──

    def get_analytics_snapshot(self, tenant_id: str) -> dict:
        """Get registry analytics for a tenant."""
        fps = self._by_tenant.get(tenant_id, [])
        entries = [self._entries[fp] for fp in fps if fp in self._entries]

        by_category: dict[str, int] = {}
        by_strength: dict[str, int] = {}
        by_source: dict[str, int] = {}
        drugs: set[str] = set()
        diseases: set[str] = set()
        mechanisms: set[str] = set()
        targets: set[str] = set()
        biomarkers: set[str] = set()
        cross_ref = 0

        for e in entries:
            by_category[e.category.value] = by_category.get(e.category.value, 0) + 1
            by_strength[e.evidence_strength.value] = by_strength.get(e.evidence_strength.value, 0) + 1
            for d in e.source_domains:
                by_source[d.value] = by_source.get(d.value, 0) + 1
            if e.drug_name:
                drugs.add(e.drug_name.lower())
            if e.disease_name:
                diseases.add(e.disease_name.lower())
            if e.mechanism:
                mechanisms.add(e.mechanism.lower())
            if e.target:
                targets.add(e.target.lower())
            if e.biomarker:
                biomarkers.add(e.biomarker.lower())
            if len(e.source_candidates) > 1:
                cross_ref += 1

        reuse_rate = cross_ref / max(len(entries), 1)

        return {
            "tenant_id": tenant_id,
            "total_entries": len(entries),
            "by_category": by_category,
            "by_strength": by_strength,
            "by_source_domain": by_source,
            "unique_drugs": len(drugs),
            "unique_diseases": len(diseases),
            "unique_mechanisms": len(mechanisms),
            "unique_targets": len(targets),
            "unique_biomarkers": len(biomarkers),
            "cross_referenced_entries": cross_ref,
            "reuse_rate": round(reuse_rate, 4),
        }

    # ── Audit ──

    def _audit(self, event_type: str, tenant_id: str, entry_id: str,
               category: str, detail: dict) -> RegistryAuditEvent:
        previous_hash = ""
        if self._audit_events:
            previous_hash = self._audit_events[-1].compute_hash()

        event = RegistryAuditEvent(
            tenant_id=tenant_id,
            event_type=event_type,
            entry_id=entry_id,
            entry_category=category,
            detail=detail,
            previous_hash=previous_hash,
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

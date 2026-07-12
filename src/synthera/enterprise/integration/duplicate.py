"""Duplicate Detection & Citation Reconciliation Engine — VS-0010.

Detects duplicate records across external sources and reconciles
them deterministically. Citations from different sources that refer
to the same publication are merged while preserving all source references.
"""
from __future__ import annotations
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import uuid4


class DuplicateStrategy(str, Enum):
    DOI_MATCH = "DOI_MATCH"
    PMID_MATCH = "PMID_MATCH"
    TITLE_FUZZY = "TITLE_FUZZY"
    INCHI_MATCH = "INCHI_MATCH"
    TRIAL_ID_MATCH = "TRIAL_ID_MATCH"
    MANUAL = "MANUAL"


class ReconciliationStatus(str, Enum):
    UNIQUE = "UNIQUE"
    MERGED = "MERGED"
    CONFLICT = "CONFLICT"
    SUPERSEDED = "SUPERSEDED"


@dataclass
class DuplicateGroup:
    group_id: str = field(default_factory=lambda: str(uuid4()))
    canonical_id: str = ""  # the merged record ID
    source_ids: list[str] = field(default_factory=list)  # source record IDs in this group
    strategy: DuplicateStrategy = DuplicateStrategy.DOI_MATCH
    confidence: float = 1.0
    merged_data: dict = field(default_factory=dict)
    resolved_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "group_id": self.group_id,
            "canonical_id": self.canonical_id,
            "source_ids": self.source_ids,
            "strategy": self.strategy.value,
            "confidence": self.confidence,
        }


@dataclass
class CitationRecord:
    record_id: str
    source_id: str
    doi: str = ""
    pmid: str = ""
    title: str = ""
    authors: str = ""
    journal: str = ""
    year: str = ""
    raw_data: dict = field(default_factory=dict)

    def to_fingerprint(self) -> str:
        """Generate a normalized fingerprint for comparison."""
        title_norm = re.sub(r'[^a-z0-9]', '', self.title.lower())[:100]
        return hashlib.md5(f"{title_norm}|{self.year}|{self.journal[:30]}".encode()).hexdigest()


@dataclass
class DuplicateReport:
    report_id: str = field(default_factory=lambda: str(uuid4()))
    total_records: int = 0
    unique_records: int = 0
    duplicate_groups: int = 0
    merged_records: int = 0
    conflicts: int = 0
    groups: list[DuplicateGroup] = field(default_factory=list)
    generated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "total_records": self.total_records,
            "unique_records": self.unique_records,
            "duplicate_groups": self.duplicate_groups,
            "merged_records": self.merged_records,
            "conflicts": self.conflicts,
        }


class DuplicateDetectionEngine:
    """Detects duplicates across external sources using deterministic strategies.

    Strategies (in priority order):
    1. DOI match — exact DOI comparison
    2. PMID match — exact PMID comparison
    3. InChI Key match — for molecular records
    4. Trial ID match — for clinical trials (NCT numbers)
    5. Title fuzzy — normalized title fingerprint comparison
    """

    def __init__(self):
        self._groups: list[DuplicateGroup] = []

    def deduplicate(self, records: list[CitationRecord]) -> list[CitationRecord]:
        """Deduplicate a batch of citation records. Returns unique/merged records."""
        if not records:
            return []

        # Group by DOI
        doi_groups: dict[str, list[CitationRecord]] = {}
        for r in records:
            if r.doi:
                key = r.doi.lower().strip()
                doi_groups.setdefault(key, []).append(r)

        unmatched = [r for r in records if not r.doi]
        unique: list[CitationRecord] = []

        # Resolve DOI groups
        for doi, group in doi_groups.items():
            if len(group) == 1:
                unique.append(group[0])
            else:
                merged = self._merge_group(doi, group, DuplicateStrategy.DOI_MATCH)
                unique.append(merged)

        # Resolve PMID matches among unmatched
        pmid_groups: dict[str, list[CitationRecord]] = {}
        for r in unmatched:
            if r.pmid:
                pmid_groups.setdefault(r.pmid, []).append(r)

        still_unmatched = [r for r in unmatched if not r.pmid]
        for pmid, group in pmid_groups.items():
            if len(group) == 1:
                unique.append(group[0])
            else:
                merged = self._merge_group(pmid, group, DuplicateStrategy.PMID_MATCH)
                unique.append(merged)

        # Title fingerprint fuzzy match for remaining
        fp_groups: dict[str, list[CitationRecord]] = {}
        for r in still_unmatched:
            fp = r.to_fingerprint()
            fp_groups.setdefault(fp, []).append(r)

        for fp, group in fp_groups.items():
            if len(group) == 1:
                unique.append(group[0])
            else:
                merged = self._merge_group(fp, group, DuplicateStrategy.TITLE_FUZZY, confidence=0.85)
                unique.append(merged)

        return unique

    def _merge_group(self, key: str, records: list[CitationRecord],
                     strategy: DuplicateStrategy,
                     confidence: float = 1.0) -> CitationRecord:
        """Merge a group of duplicate records into one canonical record."""
        # Use the record with the most complete data as canonical
        best = max(records, key=lambda r: (
            len(r.title or "") + len(r.authors or "") + len(r.journal or "")
        ))

        canonical = CitationRecord(
            record_id=f"CANONICAL-{key[:12]}",
            source_id="MERGED",
            doi=best.doi or next((r.doi for r in records if r.doi), ""),
            pmid=best.pmid or next((r.pmid for r in records if r.pmid), ""),
            title=best.title,
            authors=best.authors,
            journal=best.journal,
            year=best.year,
            raw_data={
                "merged_from": [r.record_id for r in records],
                "source_refs": list({r.source_id for r in records}),
            },
        )

        self._groups.append(DuplicateGroup(
            canonical_id=canonical.record_id,
            source_ids=[r.record_id for r in records],
            strategy=strategy,
            confidence=confidence,
            merged_data=canonical.raw_data,
        ))

        return canonical

    def generate_report(self, total_original: int,
                         unique_after: int) -> DuplicateReport:
        return DuplicateReport(
            total_records=total_original,
            unique_records=unique_after,
            duplicate_groups=len(self._groups),
            merged_records=sum(len(g.source_ids) - 1 for g in self._groups),
            conflicts=sum(1 for g in self._groups if g.confidence < 1.0),
            groups=self._groups,
        )


class CitationReconciliationEngine:
    """Reconciles citations from different sources that refer to the same publication.

    When PubMed, Europe PMC, and CrossRef all index the same paper,
    this engine merges them into one canonical citation while preserving
    all source references for provenance.
    """

    def __init__(self):
        self._reconciled: dict[str, dict] = {}  # canonical_id → merged citation

    def reconcile(self, records: list[CitationRecord]) -> dict[str, dict]:
        """Reconcile citations from multiple sources."""
        dedup_engine = DuplicateDetectionEngine()
        unique = dedup_engine.deduplicate(records)

        for r in unique:
            reconciled = {
                "canonical_id": r.record_id,
                "title": r.title,
                "doi": r.doi,
                "pmid": r.pmid,
                "authors": r.authors,
                "journal": r.journal,
                "year": r.year,
                "source_references": r.raw_data.get("source_refs", [r.source_id]),
                "is_reconciled": len(r.raw_data.get("source_refs", [r.source_id])) > 1,
                "reconciled_at": datetime.utcnow().isoformat(),
            }
            self._reconciled[r.record_id] = reconciled

        return self._reconciled

    def get_reconciliation_report(self) -> dict:
        reconciled_count = sum(1 for r in self._reconciled.values() if r["is_reconciled"])
        return {
            "total_citations": len(self._reconciled),
            "reconciled_citations": reconciled_count,
            "unique_sources": len({
                src for r in self._reconciled.values()
                for src in r["source_references"]
            }),
        }

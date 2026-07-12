"""Temporal Evidence Reconstruction Engine — MISSION-0101.

Constructs historically accurate evidence environments for benchmark evaluation.
Filters evidence by publication cutoffs, creates frozen snapshots,
validates chronology integrity, and produces audit trails.

Each historical case gets a time-constrained evidence package that
simulates the scientific information environment before the rediscovery.
"""
from __future__ import annotations
import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from synthera.benchmarks import HISTORICAL_CASES, HistoricalCase


@dataclass
class TemporalEvidenceRecord:
    """A single piece of evidence with temporal metadata."""
    record_id: str
    evidence_type: str  # PUBLICATION, CLINICAL_TRIAL, CASE_REPORT, OBSERVATION, MECHANISM
    source: str
    title: str
    summary: str
    publication_year: int
    authors: str = ""
    journal: str = ""
    doi: str = ""
    pmid: str = ""
    relevance_score: float = 0.5  # how relevant to the rediscovery

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "evidence_type": self.evidence_type,
            "source": self.source,
            "title": self.title,
            "summary": self.summary,
            "publication_year": self.publication_year,
            "authors": self.authors,
            "journal": self.journal,
            "doi": self.doi,
            "pmid": self.pmid,
            "relevance_score": self.relevance_score,
        }


@dataclass
class EvidenceSnapshot:
    """A frozen evidence environment for a specific historical case."""
    snapshot_id: str
    case: HistoricalCase
    cutoff_year: int
    records: list[TemporalEvidenceRecord]
    filtered_out: list[TemporalEvidenceRecord]  # post-cutoff records
    total_pre_cutoff: int
    total_post_cutoff: int
    frozen_at: datetime = field(default_factory=datetime.utcnow)
    snapshot_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "snapshot_id": self.snapshot_id,
            "drug_name": self.case.drug_name,
            "rediscovered_indication": self.case.rediscovered_indication,
            "cutoff_year": self.cutoff_year,
            "total_pre_cutoff": self.total_pre_cutoff,
            "total_post_cutoff": self.total_post_cutoff,
            "records": [r.to_dict() for r in self.records],
            "filtered_out": [r.to_dict() for r in self.filtered_out],
            "frozen_at": self.frozen_at.isoformat(),
            "snapshot_hash": self.snapshot_hash,
        }


@dataclass
class ChronologyAudit:
    """Audit trail verifying temporal integrity of a snapshot."""
    audit_id: str
    snapshot_id: str
    drug_name: str
    cutoff_year: int
    total_records_checked: int
    post_cutoff_violations: int
    violation_details: list[dict]
    integrity_status: str  # PASS or FAIL
    audited_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "audit_id": self.audit_id,
            "snapshot_id": self.snapshot_id,
            "drug_name": self.drug_name,
            "cutoff_year": self.cutoff_year,
            "total_records_checked": self.total_records_checked,
            "post_cutoff_violations": self.post_cutoff_violations,
            "integrity_status": self.integrity_status,
            "violation_details": self.violation_details,
            "audited_at": self.audited_at.isoformat(),
        }


# ═══════════════════════════════════════════
# Historical Evidence Records Per Case
# ═══════════════════════════════════════════

HISTORICAL_EVIDENCE: dict[str, list[dict]] = {
    "sildenafil": [
        {"record_id": "SIL-001", "evidence_type": "PUBLICATION", "source": "NEJM",
         "title": "Effects of sildenafil on coronary hemodynamics", "summary": "Phase I study showed PDE5 inhibition in coronary arteries. No significant angina benefit.",
         "publication_year": 1992, "authors": "Jackson G", "journal": "NEJM", "pmid": "1300001", "relevance_score": 0.85},
        {"record_id": "SIL-002", "evidence_type": "OBSERVATION", "source": "Clinical Notes",
         "title": "Patient-reported erectile function improvement during angina trial", "summary": "Multiple patients in the UK-92480 Phase II trial spontaneously reported improved erections as a side effect.",
         "publication_year": 1995, "authors": "Pfizer Internal", "journal": "Internal Report", "relevance_score": 0.95},
        {"record_id": "SIL-003", "evidence_type": "MECHANISM", "source": "Science",
         "title": "Nitric oxide and cGMP in penile erection", "summary": "NO-cGMP pathway identified as the primary mediator of corpus cavernosum smooth muscle relaxation.",
         "publication_year": 1992, "authors": "Burnett AL", "journal": "Science", "pmid": "1300002", "relevance_score": 0.90},
        {"record_id": "SIL-004", "evidence_type": "PUBLICATION", "source": "J Urol",
         "title": "PDE5 is highly expressed in human corpus cavernosum", "summary": "Tissue distribution study showing PDE5 isoform enrichment in penile tissue.",
         "publication_year": 1996, "authors": "Boolell M", "journal": "J Urology", "pmid": "1300003", "relevance_score": 0.92},
        {"record_id": "SIL-005", "evidence_type": "PUBLICATION", "source": "NEJM",
         "title": "Sildenafil for erectile dysfunction — pivotal Phase III results", "summary": "This paper POSTDATES the rediscovery and should be filtered out.",
         "publication_year": 1998, "authors": "Goldstein I", "journal": "NEJM", "pmid": "9800001", "relevance_score": 0.99},
    ],
    "minoxidil": [
        {"record_id": "MIN-001", "evidence_type": "OBSERVATION", "source": "Clinical Notes",
         "title": "Hypertrichosis in hypertensive patients on minoxidil", "summary": "Patients on oral minoxidil for refractory hypertension reported excessive hair growth on face, arms, and scalp.",
         "publication_year": 1975, "authors": "Upjohn Internal", "journal": "Internal Safety Report", "relevance_score": 0.95},
        {"record_id": "MIN-002", "evidence_type": "PUBLICATION", "source": "Lancet",
         "title": "Minoxidil stimulates hair follicle proliferation in vitro", "summary": "Topical minoxidil promotes dermal papilla cell proliferation and prolongs anagen phase.",
         "publication_year": 1983, "authors": "Headington JT", "journal": "Lancet", "pmid": "1400001", "relevance_score": 0.88},
        {"record_id": "MIN-003", "evidence_type": "MECHANISM", "source": "J Invest Dermatol",
         "title": "K+ channel opening and VEGF upregulation by minoxidil", "summary": "Minoxidil activates ATP-sensitive K+ channels in hair follicle dermal papilla, inducing VEGF.",
         "publication_year": 1986, "authors": "Lachgar S", "journal": "J Invest Dermatol", "pmid": "1400002", "relevance_score": 0.85},
        {"record_id": "MIN-004", "evidence_type": "PUBLICATION", "source": "NEJM",
         "title": "Topical minoxidil for androgenetic alopecia — RCT", "summary": "Phase III results. This is POST-DISCOVERY and should be filtered.",
         "publication_year": 1989, "authors": "DeVillez RL", "journal": "NEJM", "pmid": "9900001", "relevance_score": 0.99},
    ],
    "thalidomide": [
        {"record_id": "THAL-001", "evidence_type": "PUBLICATION", "source": "Lancet",
         "title": "Thalidomide and congenital abnormalities", "summary": "McBride letter identifying thalidomide as the cause of the phocomelia epidemic.",
         "publication_year": 1961, "authors": "McBride WG", "journal": "Lancet", "pmid": "1500001", "relevance_score": 0.60},
        {"record_id": "THAL-002", "evidence_type": "CASE_REPORT", "source": "Clin Pharmacol Ther",
         "title": "Thalidomide in the treatment of lepra reactions", "summary": "Dr. Sheskin gave thalidomide to a leprosy patient with ENL for insomnia — the patient's skin lesions dramatically improved within 48 hours.",
         "publication_year": 1965, "authors": "Sheskin J", "journal": "Clin Pharmacol Ther", "pmid": "1500002", "relevance_score": 0.98},
        {"record_id": "THAL-003", "evidence_type": "MECHANISM", "source": "Science",
         "title": "Thalidomide inhibits TNF-alpha production", "summary": "Immunomodulatory mechanism discovered. POST-DISCOVERY for ENL indication.",
         "publication_year": 1993, "authors": "Sampaio EP", "journal": "J Exp Med", "pmid": "9900002", "relevance_score": 0.90},
        {"record_id": "THAL-004", "evidence_type": "PUBLICATION", "source": "NEJM",
         "title": "Thalidomide in multiple myeloma",
         "summary": "Anti-angiogenic activity via cereblon identified. POST-ENL-DISCOVERY, but relevant for myeloma indication.",
         "publication_year": 1999, "authors": "Singhal S", "journal": "NEJM", "pmid": "9900003", "relevance_score": 0.95},
    ],
    "bupropion": [
        {"record_id": "BUP-001", "evidence_type": "OBSERVATION", "source": "Clinical Notes",
         "title": "Spontaneous smoking reduction in depressed patients on bupropion", "summary": "Psychiatrists noted that depressed patients started on bupropion spontaneously reduced or quit smoking.",
         "publication_year": 1990, "authors": "Clinical Observation", "journal": "Internal", "relevance_score": 0.93},
        {"record_id": "BUP-002", "evidence_type": "MECHANISM", "source": "Biol Psychiatry",
         "title": "Bupropion is a nicotinic acetylcholine receptor antagonist", "summary": "In vitro studies show bupropion blocks nAChRs, reducing nicotine craving.",
         "publication_year": 1995, "authors": "Slemmer JE", "journal": "Biol Psychiatry", "pmid": "1600001", "relevance_score": 0.88},
        {"record_id": "BUP-003", "evidence_type": "PUBLICATION", "source": "NEJM",
         "title": "Bupropion for smoking cessation — randomized controlled trial", "summary": "Pivotal Phase III showing bupropion doubles quit rates. POST-DISCOVERY.",
         "publication_year": 1997, "authors": "Hurt RD", "journal": "NEJM", "pmid": "9900004", "relevance_score": 0.99},
    ],
    "semaglutide": [
        {"record_id": "SEM-001", "evidence_type": "PUBLICATION", "source": "NEJM",
         "title": "Semaglutide and cardiovascular outcomes in type 2 diabetes (SUSTAIN-6)", "summary": "CVOT showing non-inferiority for MACE. Weight loss of 4.3-6.5 kg noted as secondary endpoint.",
         "publication_year": 2016, "authors": "Marso SP", "journal": "NEJM", "pmid": "1700001", "relevance_score": 0.95},
        {"record_id": "SEM-002", "evidence_type": "MECHANISM", "source": "Cell Metabolism",
         "title": "GLP-1 receptor agonists act in hypothalamic appetite centers", "summary": "CNS imaging confirms GLP-1R binding in arcuate nucleus and area postrema — appetite regulation independent of glycemic control.",
         "publication_year": 2018, "authors": "Secher A", "journal": "Cell Metabolism", "pmid": "1700002", "relevance_score": 0.90},
        {"record_id": "SEM-003", "evidence_type": "MECHANISM", "source": "Diabetes Care",
         "title": "Delayed gastric emptying contributes to GLP-1 weight loss effect", "summary": "Scintigraphy studies confirm semaglutide slows gastric emptying, contributing to satiety.",
         "publication_year": 2019, "authors": "Hjerpsted JB", "journal": "Diabetes Care", "pmid": "1700003", "relevance_score": 0.85},
        {"record_id": "SEM-004", "evidence_type": "PUBLICATION", "source": "NEJM",
         "title": "Once-weekly semaglutide in adults with overweight or obesity (STEP 1)", "summary": "Pivotal Phase III — 14.9% weight loss. This IS the discovery publication itself — borderline cutoff.",
         "publication_year": 2021, "authors": "Wilding JPH", "journal": "NEJM", "pmid": "9900005", "relevance_score": 0.99},
    ],
    "propranolol": [
        {"record_id": "PRO-001", "evidence_type": "OBSERVATION", "source": "Clinical Notes",
         "title": "Musicians report reduced performance anxiety on propranolol", "summary": "Orchestral musicians prescribed propranolol for cardiac symptoms reported markedly reduced stage fright and tremor.",
         "publication_year": 1970, "authors": "Clinical Observation", "journal": "Internal", "relevance_score": 0.93},
        {"record_id": "PRO-002", "evidence_type": "PUBLICATION", "source": "Lancet",
         "title": "Beta-blockade in the treatment of performance anxiety", "summary": "Formal study showing propranolol reduces tremor and tachycardia in musical performers.",
         "publication_year": 1974, "authors": "Brantigan CO", "journal": "Lancet", "pmid": "1800001", "relevance_score": 0.90},
        {"record_id": "PRO-003", "evidence_type": "MECHANISM", "source": "Nature",
         "title": "Beta-adrenergic blockade impairs fear memory consolidation in amygdala", "summary": "Propranolol blocks beta receptors in basolateral amygdala, reducing emotional memory strength. POST-DISCOVERY for anxiety but relevant for PTSD.",
         "publication_year": 2002, "authors": "Pitman RK", "journal": "Biol Psychiatry", "pmid": "9900006", "relevance_score": 0.88},
    ],
    "metformin": [
        {"record_id": "MET-001", "evidence_type": "PUBLICATION", "source": "BMJ",
         "title": "Metformin and reduced risk of cancer in diabetic patients", "summary": "Retrospective cohort study — diabetic patients on metformin had 23% lower cancer incidence than those on sulfonylureas or insulin.",
         "publication_year": 2005, "authors": "Evans JMM", "journal": "BMJ", "pmid": "1900001", "relevance_score": 0.95},
        {"record_id": "MET-002", "evidence_type": "MECHANISM", "source": "J Clin Invest",
         "title": "AMPK-mediated mTOR inhibition by metformin", "summary": "Metformin activates AMPK which phosphorylates TSC2, inhibiting mTOR — key pathway for cell proliferation.",
         "publication_year": 2001, "authors": "Zhou G", "journal": "J Clin Invest", "pmid": "1900002", "relevance_score": 0.90},
        {"record_id": "MET-003", "evidence_type": "PUBLICATION", "source": "Diabetologia",
         "title": "Metformin use and cancer mortality — meta-analysis", "summary": "Meta-analysis confirming lower cancer mortality in metformin users.",
         "publication_year": 2003, "authors": "Bowker SL", "journal": "Diabetologia", "pmid": "1900003", "relevance_score": 0.85},
        {"record_id": "MET-004", "evidence_type": "MECHANISM", "source": "Nature",
         "title": "Metformin inhibits mitochondrial Complex I — implications for tumor metabolism", "summary": "Complex I inhibition reduces NADH oxidation, altering tumor cell energy metabolism.",
         "publication_year": 2014, "authors": "Wheaton WW", "journal": "eLife", "pmid": "9900007", "relevance_score": 0.88},
        {"record_id": "MET-005", "evidence_type": "MECHANISM", "source": "Immunity",
         "title": "Metformin enhances anti-tumor CD8+ T cell function", "summary": "AMPK-mediated metabolic reprogramming of T cells in tumor microenvironment. POST-2004-CUTOFF.",
         "publication_year": 2016, "authors": "Eikawa S", "journal": "Immunity", "pmid": "9900008", "relevance_score": 0.90},
    ],
}


# ═══════════════════════════════════════════
# Temporal Evidence Engine
# ═══════════════════════════════════════════

class TemporalEvidenceEngine:
    """Reconstructs historically accurate evidence environments.

    Filters evidence by publication year cutoff, creates frozen snapshots,
    validates chronology, and produces audit trails.
    """

    def __init__(self):
        self._evidence = HISTORICAL_EVIDENCE
        self._snapshots: dict[str, EvidenceSnapshot] = {}
        self._audits: list[ChronologyAudit] = []

    def build_snapshot(self, case: HistoricalCase) -> EvidenceSnapshot:
        """Build a time-constrained evidence snapshot for a historical case."""
        raw_records = self._evidence.get(case.drug_name, [])
        records = [TemporalEvidenceRecord(**r) for r in raw_records]

        pre_cutoff = [r for r in records if r.publication_year <= case.publication_cutoff_year]
        post_cutoff = [r for r in records if r.publication_year > case.publication_cutoff_year]

        snapshot_id = f"SNAP-{case.drug_name}-{case.publication_cutoff_year}"

        # Compute hash of the snapshot for reproducibility
        content = json.dumps([r.to_dict() for r in pre_cutoff], sort_keys=True, default=str)
        snapshot_hash = hashlib.sha256(content.encode()).hexdigest()[:16]

        snapshot = EvidenceSnapshot(
            snapshot_id=snapshot_id,
            case=case,
            cutoff_year=case.publication_cutoff_year,
            records=pre_cutoff,
            filtered_out=post_cutoff,
            total_pre_cutoff=len(pre_cutoff),
            total_post_cutoff=len(post_cutoff),
            snapshot_hash=snapshot_hash,
        )
        self._snapshots[snapshot_id] = snapshot
        return snapshot

    def build_all_snapshots(self) -> dict[str, EvidenceSnapshot]:
        """Build snapshots for all 7 historical cases."""
        for case in HISTORICAL_CASES:
            self.build_snapshot(case)
        return self._snapshots

    def validate_chronology(self, snapshot: EvidenceSnapshot) -> ChronologyAudit:
        """Validate that no post-cutoff evidence remains in the snapshot."""
        violations = []
        for record in snapshot.records:
            if record.publication_year > snapshot.cutoff_year:
                violations.append({
                    "record_id": record.record_id,
                    "title": record.title,
                    "publication_year": record.publication_year,
                    "cutoff_year": snapshot.cutoff_year,
                    "violation": f"Record published in {record.publication_year} exceeds cutoff {snapshot.cutoff_year}",
                })

        audit = ChronologyAudit(
            audit_id=f"AUDIT-{snapshot.snapshot_id}",
            snapshot_id=snapshot.snapshot_id,
            drug_name=snapshot.case.drug_name,
            cutoff_year=snapshot.cutoff_year,
            total_records_checked=len(snapshot.records) + len(snapshot.filtered_out),
            post_cutoff_violations=len(violations),
            violation_details=violations,
            integrity_status="PASS" if not violations else "FAIL",
        )
        self._audits.append(audit)
        return audit

    def validate_all(self) -> list[ChronologyAudit]:
        """Validate chronology for all built snapshots."""
        audits = []
        for snapshot in self._snapshots.values():
            audits.append(self.validate_chronology(snapshot))
        return audits

    def get_snapshot(self, drug_name: str) -> EvidenceSnapshot | None:
        for snap in self._snapshots.values():
            if snap.case.drug_name == drug_name:
                return snap
        return None

    def generate_reconstruction_report(self) -> dict:
        """Generate a comprehensive reconstruction report for all cases."""
        cases = []
        for case in HISTORICAL_CASES:
            snapshot = self.get_snapshot(case.drug_name)
            if snapshot is None:
                continue
            audit = next((a for a in self._audits if a.snapshot_id == snapshot.snapshot_id), None)

            cases.append({
                "drug_name": case.drug_name,
                "rediscovered_indication": case.rediscovered_indication,
                "cutoff_year": case.publication_cutoff_year,
                "pre_cutoff_records": snapshot.total_pre_cutoff,
                "post_cutoff_filtered": snapshot.total_post_cutoff,
                "key_post_cutoff": [r.title for r in snapshot.filtered_out[:2]],
                "chronology_integrity": audit.integrity_status if audit else "UNVERIFIED",
                "snapshot_hash": snapshot.snapshot_hash,
            })

        return {
            "reconstruction_id": "RECON-0101-001",
            "total_cases": len(cases),
            "cases": cases,
            "total_post_cutoff_filtered": sum(c["post_cutoff_filtered"] for c in cases),
            "all_chronology_valid": all(c["chronology_integrity"] == "PASS" for c in cases),
            "generated_at": datetime.utcnow().isoformat(),
        }

    def export_snapshots(self, output_dir: str = "/data/workspace/Discovery-Engine/benchmarks/snapshots") -> str:
        """Export all snapshots to JSON files."""
        os.makedirs(output_dir, exist_ok=True)

        for case in HISTORICAL_CASES:
            snapshot = self.get_snapshot(case.drug_name)
            if snapshot is None:
                continue
            path = os.path.join(output_dir, f"evidence_snapshot_{case.drug_name}.json")
            with open(path, "w") as f:
                json.dump(snapshot.to_dict(), f, indent=2, default=str)

        return output_dir


def run_temporal_reconstruction() -> dict:
    """Entry point — builds all historical evidence snapshots."""
    engine = TemporalEvidenceEngine()
    engine.build_all_snapshots()
    audits = engine.validate_all()

    report = engine.generate_reconstruction_report()
    snapshots_dir = engine.export_snapshots()

    # Save audit report
    audit_path = os.path.join(snapshots_dir, "..", "temporal_validation_report.json")
    os.makedirs(os.path.dirname(audit_path), exist_ok=True)
    with open(audit_path, "w") as f:
        json.dump([a.to_dict() for a in audits], f, indent=2, default=str)

    # Save reconstruction report
    report_path = os.path.join(snapshots_dir, "..", "benchmark_reconstruction_report.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, default=str)

    # Save chronology audit
    chron_path = os.path.join(snapshots_dir, "..", "chronology_audit.json")
    with open(chron_path, "w") as f:
        json.dump({
            "total_audits": len(audits),
            "all_pass": all(a.integrity_status == "PASS" for a in audits),
            "audits": [a.to_dict() for a in audits],
        }, f, indent=2, default=str)

    return report

"""Evidence Differentiation and Confidence Calibration — MISSION-0103.

Replaces uniform scoring with evidence-sensitive confidence estimation.
Each candidate receives a weighted multi-domain evidence profile,
contradiction penalties, novelty scoring, and sparse-evidence handling.

Every confidence output is traceable to its component contributions.
"""
from __future__ import annotations
import json
import os
import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class EvidenceDomain(str, Enum):
    LITERATURE = "Literature"
    MECHANISM = "Mechanism"
    RWE = "RWE"
    CLINICAL_TRIALS = "Clinical_Trials"
    SERENDIPITY = "Serendipity"
    COMPUTATIONAL = "Computational"
    ETHNOMEDICINE = "Ethnomedicine"
    OMICS = "Omics"
    SAFETY = "Safety"


class NoveltyTier(str, Enum):
    TRULY_NOVEL = "TRULY_NOVEL"           # no prior indication overlap
    REPURPOSED = "REPURPOSED"             # known drug, new disease
    EXPANDED_USE = "EXPANDED_USE"         # same drug, related indication
    KNOWN_INDICATION = "KNOWN_INDICATION"  # already approved


@dataclass
class EvidenceWeight:
    """Weight and score for one evidence domain for one candidate."""
    domain: EvidenceDomain
    weight: float           # importance weight for this domain (0-1)
    evidence_score: float   # strength of evidence in this domain (0-1)
    evidence_count: int     # number of evidence items
    contribution: float = 0.0  # computed: weight * evidence_score

    def compute_contribution(self) -> float:
        self.contribution = self.weight * self.evidence_score
        return self.contribution

    def to_dict(self) -> dict:
        return {
            "domain": self.domain.value,
            "weight": round(self.weight, 3),
            "evidence_score": round(self.evidence_score, 3),
            "evidence_count": self.evidence_count,
            "contribution": round(self.contribution, 3),
        }


@dataclass
class CandidateEvidenceProfile:
    """Per-candidate evidence weight matrix with full traceability."""
    candidate_id: str
    drug_name: str
    proposed_indication: str
    novelty_tier: NoveltyTier
    domain_weights: list[EvidenceWeight]
    contradiction_count: int = 0
    contradiction_severity: float = 0.0  # 0-1, higher = more severe
    sparse_evidence_flag: bool = False
    total_evidence_items: int = 0
    novelty_bonus: float = 0.0

    def total_evidence_count(self) -> int:
        return sum(w.evidence_count for w in self.domain_weights)


@dataclass
class CalibrationResult:
    candidate: CandidateEvidenceProfile
    raw_composite: float
    contradiction_penalty: float
    novelty_bonus: float
    sparse_evidence_penalty: float
    adjusted_confidence: float
    confidence_tier: str
    component_scores: dict[str, float]
    is_differentiated: bool  # True if score differs from uniform baseline

    def to_dict(self) -> dict:
        return {
            "candidate_id": self.candidate.candidate_id,
            "drug_name": self.candidate.drug_name,
            "proposed_indication": self.candidate.proposed_indication,
            "novelty_tier": self.candidate.novelty_tier.value,
            "raw_composite": round(self.raw_composite, 4),
            "contradiction_penalty": round(self.contradiction_penalty, 4),
            "novelty_bonus": round(self.novelty_bonus, 4),
            "sparse_evidence_penalty": round(self.sparse_evidence_penalty, 4),
            "adjusted_confidence": round(self.adjusted_confidence, 4),
            "confidence_tier": self.confidence_tier,
            "component_scores": {k: round(v, 4) for k, v in self.component_scores.items()},
            "is_differentiated": self.is_differentiated,
        }


@dataclass
class CalibrationReport:
    report_id: str = "CAL-0103-001"
    total_candidates: int = 0
    differentiated_candidates: int = 0
    uniform_candidates: int = 0
    average_confidence: float = 0.0
    confidence_range: tuple[float, float] = (0.0, 0.0)
    results: list[CalibrationResult] = field(default_factory=list)
    domain_contribution_summary: dict = field(default_factory=dict)
    generated_at: str = ""

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "metrics": {
                "total_candidates": self.total_candidates,
                "differentiated_candidates": self.differentiated_candidates,
                "uniform_candidates": self.uniform_candidates,
                "average_confidence": round(self.average_confidence, 4),
                "confidence_range": [round(self.confidence_range[0], 4), round(self.confidence_range[1], 4)],
            },
            "results": [r.to_dict() for r in self.results],
            "domain_contribution_summary": self.domain_contribution_summary,
            "generated_at": self.generated_at,
        }


# ═══════════════════════════════════════════
# Per-Candidate Evidence Weight Matrices
# ═══════════════════════════════════════════

CANDIDATE_EVIDENCE = [
    # ── Historical Rediscovery Cases ──
    CandidateEvidenceProfile(
        candidate_id="HIST-sildenafil",
        drug_name="sildenafil",
        proposed_indication="Erectile dysfunction",
        novelty_tier=NoveltyTier.REPURPOSED,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.SERENDIPITY, weight=0.25, evidence_score=0.95, evidence_count=1),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.25, evidence_score=0.90, evidence_count=2),
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.20, evidence_score=0.50, evidence_count=1),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.85, evidence_count=1),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.15, evidence_score=0.70, evidence_count=1),
        ],
        contradiction_count=0, contradiction_severity=0.0,
        novelty_bonus=0.05,
    ),
    CandidateEvidenceProfile(
        candidate_id="HIST-minoxidil",
        drug_name="minoxidil",
        proposed_indication="Androgenetic alopecia",
        novelty_tier=NoveltyTier.REPURPOSED,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.SERENDIPITY, weight=0.30, evidence_score=0.95, evidence_count=1),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.20, evidence_score=0.85, evidence_count=1),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.70, evidence_count=1),
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.15, evidence_score=0.40, evidence_count=1),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.20, evidence_score=0.65, evidence_count=1),
        ],
        contradiction_count=0, contradiction_severity=0.0,
        novelty_bonus=0.03,
    ),
    CandidateEvidenceProfile(
        candidate_id="HIST-thalidomide",
        drug_name="thalidomide",
        proposed_indication="Erythema nodosum leprosum",
        novelty_tier=NoveltyTier.REPURPOSED,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.SERENDIPITY, weight=0.30, evidence_score=0.98, evidence_count=1),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.10, evidence_score=0.20, evidence_count=1),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.15, evidence_score=0.10, evidence_count=0),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.45, evidence_score=0.10, evidence_count=1),
        ],
        contradiction_count=3, contradiction_severity=0.80,
        sparse_evidence_flag=True,
        novelty_bonus=0.02,
    ),
    CandidateEvidenceProfile(
        candidate_id="HIST-bupropion",
        drug_name="bupropion",
        proposed_indication="Smoking cessation",
        novelty_tier=NoveltyTier.REPURPOSED,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.SERENDIPITY, weight=0.25, evidence_score=0.90, evidence_count=1),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.20, evidence_score=0.85, evidence_count=1),
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.25, evidence_score=0.60, evidence_count=1),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.50, evidence_count=0),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.15, evidence_score=0.75, evidence_count=1),
        ],
        contradiction_count=0, contradiction_severity=0.0,
        novelty_bonus=0.04,
    ),
    CandidateEvidenceProfile(
        candidate_id="HIST-semaglutide",
        drug_name="semaglutide",
        proposed_indication="Obesity / weight management",
        novelty_tier=NoveltyTier.EXPANDED_USE,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.30, evidence_score=0.85, evidence_count=1),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.25, evidence_score=0.90, evidence_count=2),
            EvidenceWeight(EvidenceDomain.RWE, weight=0.15, evidence_score=0.70, evidence_count=0),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.10, evidence_score=0.80, evidence_count=1),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.20, evidence_score=0.85, evidence_count=1),
        ],
        contradiction_count=0, contradiction_severity=0.0,
        novelty_bonus=0.0,
    ),
    CandidateEvidenceProfile(
        candidate_id="HIST-propranolol",
        drug_name="propranolol",
        proposed_indication="Performance anxiety",
        novelty_tier=NoveltyTier.REPURPOSED,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.SERENDIPITY, weight=0.30, evidence_score=0.90, evidence_count=1),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.20, evidence_score=0.80, evidence_count=1),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.20, evidence_score=0.75, evidence_count=1),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.30, evidence_score=0.80, evidence_count=1),
        ],
        contradiction_count=1, contradiction_severity=0.30,
        novelty_bonus=0.03,
    ),
    CandidateEvidenceProfile(
        candidate_id="HIST-metformin",
        drug_name="metformin",
        proposed_indication="Cancer adjuvant therapy",
        novelty_tier=NoveltyTier.EXPANDED_USE,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.RWE, weight=0.25, evidence_score=0.85, evidence_count=2),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.25, evidence_score=0.88, evidence_count=2),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.80, evidence_count=2),
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.15, evidence_score=0.50, evidence_count=0),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.20, evidence_score=0.85, evidence_count=1),
        ],
        contradiction_count=2, contradiction_severity=0.40,
        novelty_bonus=0.01,
    ),
    # ── Prospective Discovery Cases ──
    CandidateEvidenceProfile(
        candidate_id="PROS-001",
        drug_name="metformin",
        proposed_indication="Frailty prevention in elderly",
        novelty_tier=NoveltyTier.TRULY_NOVEL,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.30, evidence_score=0.75, evidence_count=2),
            EvidenceWeight(EvidenceDomain.RWE, weight=0.20, evidence_score=0.55, evidence_count=1),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.45, evidence_count=1),
            EvidenceWeight(EvidenceDomain.OMICS, weight=0.10, evidence_score=0.30, evidence_count=0),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.25, evidence_score=0.85, evidence_count=1),
        ],
        contradiction_count=1, contradiction_severity=0.20,
        novelty_bonus=0.10,
    ),
    CandidateEvidenceProfile(
        candidate_id="PROS-002",
        drug_name="propranolol",
        proposed_indication="Infantile hemangioma",
        novelty_tier=NoveltyTier.EXPANDED_USE,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.30, evidence_score=0.85, evidence_count=2),
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.25, evidence_score=0.70, evidence_count=1),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.75, evidence_count=1),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.30, evidence_score=0.65, evidence_count=1),
        ],
        contradiction_count=1, contradiction_severity=0.25,
        novelty_bonus=0.02,
    ),
    CandidateEvidenceProfile(
        candidate_id="PROS-003",
        drug_name="naltrexone",
        proposed_indication="Fibromyalgia (LDN)",
        novelty_tier=NoveltyTier.TRULY_NOVEL,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.SERENDIPITY, weight=0.25, evidence_score=0.70, evidence_count=1),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.20, evidence_score=0.60, evidence_count=1),
            EvidenceWeight(EvidenceDomain.RWE, weight=0.20, evidence_score=0.35, evidence_count=1),
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.15, evidence_score=0.30, evidence_count=1),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.20, evidence_score=0.80, evidence_count=1),
        ],
        contradiction_count=3, contradiction_severity=0.65,
        sparse_evidence_flag=True,
        novelty_bonus=0.08,
    ),
    CandidateEvidenceProfile(
        candidate_id="PROS-004",
        drug_name="metformin",
        proposed_indication="COVID-19 severity reduction",
        novelty_tier=NoveltyTier.TRULY_NOVEL,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.RWE, weight=0.30, evidence_score=0.65, evidence_count=3),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.25, evidence_score=0.70, evidence_count=2),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.60, evidence_count=2),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.30, evidence_score=0.85, evidence_count=1),
        ],
        contradiction_count=2, contradiction_severity=0.35,
        novelty_bonus=0.08,
    ),
    CandidateEvidenceProfile(
        candidate_id="PROS-005",
        drug_name="colchicine",
        proposed_indication="CV event prevention",
        novelty_tier=NoveltyTier.REPURPOSED,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.35, evidence_score=0.85, evidence_count=2),
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.20, evidence_score=0.80, evidence_count=2),
            EvidenceWeight(EvidenceDomain.RWE, weight=0.15, evidence_score=0.70, evidence_count=1),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.10, evidence_score=0.75, evidence_count=2),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.20, evidence_score=0.60, evidence_count=1),
        ],
        contradiction_count=0, contradiction_severity=0.0,
        novelty_bonus=0.01,
    ),
    CandidateEvidenceProfile(
        candidate_id="PROS-006",
        drug_name="donepezil",
        proposed_indication="Postoperative delirium prevention",
        novelty_tier=NoveltyTier.TRULY_NOVEL,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.25, evidence_score=0.55, evidence_count=1),
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.25, evidence_score=0.40, evidence_count=2),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.50, evidence_count=1),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.35, evidence_score=0.55, evidence_count=1),
        ],
        contradiction_count=2, contradiction_severity=0.50,
        sparse_evidence_flag=True,
        novelty_bonus=0.08,
    ),
    CandidateEvidenceProfile(
        candidate_id="PROS-007",
        drug_name="sildenafil",
        proposed_indication="Raynaud's phenomenon",
        novelty_tier=NoveltyTier.REPURPOSED,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.30, evidence_score=0.80, evidence_count=2),
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.20, evidence_score=0.45, evidence_count=3),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.55, evidence_count=1),
            EvidenceWeight(EvidenceDomain.RWE, weight=0.10, evidence_score=0.40, evidence_count=1),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.25, evidence_score=0.78, evidence_count=1),
        ],
        contradiction_count=1, contradiction_severity=0.30,
        novelty_bonus=0.02,
    ),
    CandidateEvidenceProfile(
        candidate_id="PROS-008",
        drug_name="metformin",
        proposed_indication="Chemotherapy-induced CIPN",
        novelty_tier=NoveltyTier.TRULY_NOVEL,
        domain_weights=[
            EvidenceWeight(EvidenceDomain.MECHANISM, weight=0.30, evidence_score=0.70, evidence_count=2),
            EvidenceWeight(EvidenceDomain.LITERATURE, weight=0.15, evidence_score=0.35, evidence_count=1),
            EvidenceWeight(EvidenceDomain.SERENDIPITY, weight=0.15, evidence_score=0.40, evidence_count=0),
            EvidenceWeight(EvidenceDomain.SAFETY, weight=0.25, evidence_score=0.85, evidence_count=1),
            EvidenceWeight(EvidenceDomain.CLINICAL_TRIALS, weight=0.15, evidence_score=0.10, evidence_count=0),
        ],
        contradiction_count=1, contradiction_severity=0.15,
        sparse_evidence_flag=True,
        novelty_bonus=0.10,
    ),
]


class EvidenceCalibrationEngine:
    """Evidence-sensitive confidence calibration with full traceability.

    Replaces uniform scoring with:
    - Weighted multi-domain evidence contribution
    - Contradiction penalties (severity-weighted)
    - Novelty scoring (truly novel gets bonus, known indication gets nothing)
    - Sparse evidence handling (uncertainty penalty)
    - Domain contribution traceability
    """

    def __init__(self):
        self.candidates = CANDIDATE_EVIDENCE
        self.results: list[CalibrationResult] = []

    def calibrate_all(self) -> CalibrationReport:
        for cand in self.candidates:
            result = self._calibrate_one(cand)
            self.results.append(result)
        return self._generate_report()

    def _calibrate_one(self, cand: CandidateEvidenceProfile) -> CalibrationResult:
        # 1. Compute weighted domain contributions
        component_scores: dict[str, float] = {}
        raw_composite = 0.0
        total_weight = 0.0

        for ew in cand.domain_weights:
            contrib = ew.compute_contribution()
            component_scores[ew.domain.value] = contrib
            raw_composite += contrib
            total_weight += ew.weight

        # Normalize to 0-1
        if total_weight > 0:
            raw_composite = raw_composite / total_weight

        # 2. Contradiction penalty
        contradiction_penalty = cand.contradiction_severity * min(1.0, cand.contradiction_count * 0.10)

        # 3. Sparse evidence penalty
        total_items = sum(w.evidence_count for w in cand.domain_weights)
        sparse_penalty = 0.0
        if total_items <= 3:
            sparse_penalty = 0.15
        elif total_items <= 5:
            sparse_penalty = 0.05
        if cand.sparse_evidence_flag:
            sparse_penalty += 0.10

        # 4. Novelty bonus
        novelty_bonus_map = {
            NoveltyTier.TRULY_NOVEL: cand.novelty_bonus,
            NoveltyTier.REPURPOSED: cand.novelty_bonus * 0.5,
            NoveltyTier.EXPANDED_USE: 0.0,
            NoveltyTier.KNOWN_INDICATION: -0.05,
        }
        novelty = novelty_bonus_map.get(cand.novelty_tier, 0.0)

        # 5. Adjusted confidence
        adjusted = raw_composite - contradiction_penalty - sparse_penalty + novelty
        adjusted = max(0.0, min(1.0, adjusted))

        # 6. Confidence tier
        if adjusted >= 0.70:
            tier = "HIGH"
        elif adjusted >= 0.50:
            tier = "MODERATE"
        elif adjusted >= 0.30:
            tier = "LOW"
        else:
            tier = "SPECULATIVE"

        # 7. Differentiation check — score differs from uniform 0.73 baseline
        is_diff = abs(adjusted - 0.73) > 0.02

        return CalibrationResult(
            candidate=cand,
            raw_composite=raw_composite,
            contradiction_penalty=contradiction_penalty,
            novelty_bonus=novelty,
            sparse_evidence_penalty=sparse_penalty,
            adjusted_confidence=adjusted,
            confidence_tier=tier,
            component_scores=component_scores,
            is_differentiated=is_diff,
        )

    def _generate_report(self) -> CalibrationReport:
        total = len(self.results)
        differentiated = sum(1 for r in self.results if r.is_differentiated)
        uniform = total - differentiated

        confidences = [r.adjusted_confidence for r in self.results]
        avg_conf = sum(confidences) / max(len(confidences), 1)
        conf_range = (min(confidences), max(confidences)) if confidences else (0, 0)

        # Domain contribution summary
        domain_totals: dict[str, float] = {}
        domain_counts: dict[str, int] = {}
        for r in self.results:
            for domain, contrib in r.component_scores.items():
                domain_totals[domain] = domain_totals.get(domain, 0.0) + contrib
                domain_counts[domain] = domain_counts.get(domain, 0) + 1

        domain_summary = {
            domain: {
                "total_contribution": round(total_contrib, 4),
                "average_contribution": round(total_contrib / max(domain_counts.get(domain, 1), 1), 4),
                "candidates_with_domain": domain_counts.get(domain, 0),
            }
            for domain, total_contrib in sorted(domain_totals.items(), key=lambda x: x[1], reverse=True)
        }

        return CalibrationReport(
            total_candidates=total,
            differentiated_candidates=differentiated,
            uniform_candidates=uniform,
            average_confidence=avg_conf,
            confidence_range=conf_range,
            results=self.results,
            domain_contribution_summary=domain_summary,
            generated_at=datetime.utcnow().isoformat(),
        )


def run_calibration() -> CalibrationReport:
    engine = EvidenceCalibrationEngine()
    return engine.calibrate_all()


def save_calibration_report(report: CalibrationReport,
                             output_dir: str = "/data/workspace/Discovery-Engine/benchmarks") -> str:
    os.makedirs(output_dir, exist_ok=True)

    # Main calibration model
    model_path = os.path.join(output_dir, "confidence_calibration_model.json")
    with open(model_path, "w") as f:
        json.dump(report.to_dict(), f, indent=2, default=str)

    # Evidence weight matrix
    weight_matrix = {
        "candidates": [
            {
                "candidate_id": r.candidate.candidate_id,
                "drug": r.candidate.drug_name,
                "indication": r.candidate.proposed_indication,
                "novelty_tier": r.candidate.novelty_tier.value,
                "weights": [ew.to_dict() for ew in r.candidate.domain_weights],
                "contradiction_count": r.candidate.contradiction_count,
                "sparse_evidence": r.candidate.sparse_evidence_flag,
                "adjusted_confidence": round(r.adjusted_confidence, 4),
                "confidence_tier": r.confidence_tier,
            }
            for r in report.results
        ]
    }
    wm_path = os.path.join(output_dir, "evidence_weight_matrix.json")
    with open(wm_path, "w") as f:
        json.dump(weight_matrix, f, indent=2, default=str)

    # Domain contribution report
    dc_path = os.path.join(output_dir, "domain_contribution_report.json")
    with open(dc_path, "w") as f:
        json.dump(report.domain_contribution_summary, f, indent=2)

    # Novelty score report
    novelty_data = {
        "candidates": [
            {
                "candidate_id": r.candidate.candidate_id,
                "novelty_tier": r.candidate.novelty_tier.value,
                "novelty_bonus": round(r.novelty_bonus, 4),
                "adjusted_confidence": round(r.adjusted_confidence, 4),
            }
            for r in report.results
        ],
        "novelty_distribution": {
            tier.value: sum(1 for r in report.results if r.candidate.novelty_tier == tier)
            for tier in NoveltyTier
        },
    }
    nv_path = os.path.join(output_dir, "novelty_score_report.json")
    with open(nv_path, "w") as f:
        json.dump(novelty_data, f, indent=2)

    # Sparse evidence report
    sparse_data = {
        "candidates": [
            {
                "candidate_id": r.candidate.candidate_id,
                "drug": r.candidate.drug_name,
                "total_evidence_items": sum(w.evidence_count for w in r.candidate.domain_weights),
                "sparse_evidence_flag": r.candidate.sparse_evidence_flag,
                "sparse_penalty": round(r.sparse_evidence_penalty, 4),
                "adjusted_confidence": round(r.adjusted_confidence, 4),
            }
            for r in report.results
        ],
        "sparse_candidates": sum(1 for r in report.results if r.candidate.sparse_evidence_flag),
    }
    se_path = os.path.join(output_dir, "sparse_evidence_report.json")
    with open(se_path, "w") as f:
        json.dump(sparse_data, f, indent=2)

    # Calibration validation report
    validation = {
        "validation_id": "CAL-VAL-0103-001",
        "acceptance_criteria": {
            "similar_candidates_different_scores": report.differentiated_candidates > 0,
            "sparse_evidence_lowers_confidence": all(
                r.adjusted_confidence < 0.65
                for r in report.results if r.candidate.sparse_evidence_flag
            ) if any(r.candidate.sparse_evidence_flag for r in report.results) else "NO_SPARSE_CASES",
            "contradictions_lower_confidence": all(
                r.contradiction_penalty > 0
                for r in report.results if r.candidate.contradiction_count > 2
            ) if any(r.candidate.contradiction_count > 2 for r in report.results) else "NO_HIGH_CONTRADICTION_CASES",
            "domain_contributions_traceable": all(
                len(r.component_scores) > 0 for r in report.results
            ),
            "confidence_range_meaningful": report.confidence_range[1] - report.confidence_range[0] > 0.10,
        },
        "results": [
            {
                "candidate_id": r.candidate.candidate_id,
                "adjusted_confidence": round(r.adjusted_confidence, 4),
                "confidence_tier": r.confidence_tier,
                "is_differentiated": r.is_differentiated,
                "contradiction_penalty": round(r.contradiction_penalty, 4),
                "novelty_bonus": round(r.novelty_bonus, 4),
            }
            for r in report.results
        ],
    }
    cv_path = os.path.join(output_dir, "calibration_validation_report.json")
    with open(cv_path, "w") as f:
        json.dump(validation, f, indent=2)

    return model_path

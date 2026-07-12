"""Real World Evidence Intelligence Domain — VS-0004.

Implements: observational signal ingestion, off-label pattern detection,
population stratification, adverse-event inversion analysis,
confounding analysis, bias estimation, causal confidence estimation,
RWE signal scoring.

Governance rule: RWE generates hypotheses, NOT proof of causation.
"""
from __future__ import annotations
import hashlib
import json
from datetime import datetime
from typing import Any
from dataclasses import dataclass, field

from synthera.state.schema import WorkflowState

VALID_SIGNAL_TYPES = {
    "OFF_LABEL_PATTERN", "ADVERSE_EVENT_INVERSION",
    "POPULATION_STRATIFICATION", "LONGITUDINAL_EFFECT",
    "SAFETY_SIGNAL",
}

BIAS_LEVELS = {"LOW": 0.2, "LOW-MODERATE": 0.3, "MODERATE": 0.5, "MODERATE-HIGH": 0.7, "HIGH": 0.9}


@dataclass
class RWESignal:
    signal_id: str
    signal_type: str
    drug_name: str
    drug_id: str
    indication: str
    original_approval: str
    observed_off_label_use: str
    data_source: str
    population_size: int
    population_definition: str
    inclusion_criteria: list[str]
    exclusion_criteria: list[str]
    effect_size: str
    p_value: str
    confounders_controlled: list[str]
    unmeasured_confounders: list[str]
    confounding_confidence: float
    bias_assessment: dict
    causal_confidence: float
    causal_confidence_rationale: str
    signal_strength: str
    population_subgroups: list[dict]
    adverse_events: list[dict]
    source_provenance: str
    confidence: float
    uncertainty: str
    hypothesis_generated: str

    @classmethod
    def from_dict(cls, d: dict) -> "RWESignal":
        fdefs = cls.__dataclass_fields__
        kwargs = {}
        for k in fdefs:
            v = d.get(k)
            if v is None:
                if k in ("inclusion_criteria", "exclusion_criteria", "confounders_controlled",
                         "unmeasured_confounders", "population_subgroups", "adverse_events"):
                    v = []
                elif k in ("bias_assessment",):
                    v = {}
                elif isinstance(fdefs[k].default, int):
                    v = 0
                elif isinstance(fdefs[k].default, float):
                    v = 0.0
                else:
                    v = ""
            kwargs[k] = v
        return cls(**kwargs)


# ── Ingestion Node ──

class RWEIngestionNode:
    def ingest(self, records: list[dict]) -> list[RWESignal]:
        results = []
        for r in records:
            try:
                s = RWESignal.from_dict(r)
                self._validate(s)
                results.append(s)
            except Exception:
                continue
        return results

    def _validate(self, s: RWESignal) -> None:
        if not s.signal_id:
            raise ValueError("Missing signal_id")
        if s.signal_type not in VALID_SIGNAL_TYPES:
            raise ValueError(f"Invalid signal_type: {s.signal_type}")
        if not s.source_provenance:
            raise ValueError("Missing source_provenance — required for QG-03")
        if s.population_size < 1:
            raise ValueError("population_size must be positive")


# ── Population Stratification Node ──

class PopulationStratificationNode:
    def stratify(self, signals: list[RWESignal]) -> list[dict]:
        results = []
        for s in signals:
            subgroups = []
            for sg in s.population_subgroups:
                subgroups.append({
                    "signal_id": s.signal_id,
                    "subgroup": sg.get("subgroup", ""),
                    "effect_size": sg.get("effect", ""),
                    "direction": self._classify_direction(sg.get("effect", "")),
                    "note": sg.get("note", ""),
                })
            results.append({
                "signal_id": s.signal_id,
                "population_size": s.population_size,
                "population_definition": s.population_definition,
                "subgroup_count": len(subgroups),
                "subgroups": subgroups,
                "has_heterogeneity": len({sg["direction"] for sg in subgroups}) > 1,
            })
        return results

    def _classify_direction(self, effect: str) -> str:
        if not effect:
            return "UNKNOWN"
        el = effect.lower()
        if any(w in el for w in ("benefit", "reduction", "enhanced", "stronger", "hr 0.", "rr 0.")):
            return "BENEFICIAL"
        if any(w in el for w in ("null", "hr 0.9", "rr 0.9", "no significant")):
            return "NULL"
        if any(w in el for w in ("increased risk", "hr 1.", "rr 1.")):
            return "ADVERSE"
        return "UNCERTAIN"


# ── Off-Label Signal Node ──

class OffLabelSignalNode:
    def detect(self, signals: list[RWESignal]) -> list[dict]:
        patterns = []
        for s in signals:
            if s.signal_type in ("OFF_LABEL_PATTERN", "ADVERSE_EVENT_INVERSION"):
                patterns.append({
                    "signal_id": s.signal_id,
                    "drug_name": s.drug_name,
                    "original_approval": s.original_approval,
                    "observed_off_label_use": s.observed_off_label_use,
                    "signal_type": s.signal_type,
                    "signal_strength": s.signal_strength,
                    "causal_confidence": s.causal_confidence,
                    "hypothesis": s.hypothesis_generated,
                    "governance_flag": "HYPOTHESIS_ONLY — association does not imply causation",
                })
        return patterns


# ── Adverse Event Inversion Node ──

class AdverseEventInversionNode:
    def analyze(self, signals: list[RWESignal]) -> list[dict]:
        inversions = []
        for s in signals:
            if s.signal_type == "ADVERSE_EVENT_INVERSION":
                inversions.append({
                    "signal_id": s.signal_id,
                    "drug_name": s.drug_name,
                    "original_indication": s.original_approval,
                    "inverted_indication": s.indication,
                    "effect_size": s.effect_size,
                    "causal_confidence": s.causal_confidence,
                    "caution": "Adverse event inversion is hypothesis-generating. Mechanism must be validated independently.",
                })
            # Also extract from safety signals
            if s.adverse_events:
                for ae in s.adverse_events:
                    if ae.get("severity", "") == "SERIOUS":
                        inversions.append({
                            "signal_id": s.signal_id,
                            "adverse_event": ae.get("event", ""),
                            "incidence": ae.get("incidence", ""),
                            "severity": ae.get("severity", ""),
                            "potential_inversion": self._check_inversion_potential(ae),
                        })
        return inversions

    def _check_inversion_potential(self, ae: dict) -> str:
        event = ae.get("event", "").lower()
        if "acidosis" in event:
            return "LOW — lactic acidosis is a serious toxicity, unlikely therapeutic target"
        if "gi" in event or "gastro" in event:
            return "LOW — GI intolerance is a tolerability issue"
        return "UNASSESSED"


# ── Confounding Analysis Node ──

class ConfoundingAnalysisNode:
    def analyze(self, signals: list[RWESignal]) -> list[dict]:
        results = []
        for s in signals:
            controlled = len(s.confounders_controlled)
            unmeasured = len(s.unmeasured_confounders)
            ratio = controlled / max(controlled + unmeasured, 1)

            results.append({
                "signal_id": s.signal_id,
                "confounders_controlled": controlled,
                "unmeasured_confounders": unmeasured,
                "control_ratio": round(ratio, 2),
                "confounding_confidence": s.confounding_confidence,
                "adequacy": "ADEQUATE" if ratio >= 0.6 else "PARTIAL" if ratio >= 0.4 else "INADEQUATE",
                "key_unmeasured": s.unmeasured_confounders[:3],
            })
        return results


# ── Bias Estimation Node ──

class BiasEstimationNode:
    BIAS_DOMAINS = ["selection_bias", "immortal_time_bias", "confounding_by_indication",
                    "detection_bias", "overall_bias_risk"]

    def estimate(self, signals: list[RWESignal]) -> dict:
        estimates = []
        for s in signals:
            bias = s.bias_assessment
            domain_scores = {}
            for domain in self.BIAS_DOMAINS:
                val = bias.get(domain, "UNASSESSED")
                domain_scores[domain] = {
                    "level": val,
                    "numeric_score": self._numeric_score(val),
                }

            overall = bias.get("overall_bias_risk", "UNASSESSED")
            estimates.append({
                "signal_id": s.signal_id,
                "domains": domain_scores,
                "overall_bias_risk": overall,
                "overall_numeric_score": self._numeric_score(overall),
                "governance_note": "Bias assessment is mandatory per RWE governance rules",
            })

        avg_bias = sum(e["overall_numeric_score"] for e in estimates) / max(len(estimates), 1)
        return {
            "signal_estimates": estimates,
            "average_bias_risk": round(avg_bias, 2),
            "bias_risk_label": "LOW" if avg_bias <= 0.3 else "MODERATE" if avg_bias <= 0.6 else "HIGH",
        }

    def _numeric_score(self, level: str) -> float:
        return BIAS_LEVELS.get(level.upper().replace(" ", "-"), 0.5)


# ── Causal Confidence Node ──

class CausalConfidenceNode:
    """Estimate causal confidence — enforces rule: observational ≠ causal."""

    def estimate(self, signals: list[RWESignal]) -> dict:
        estimates = []
        for s in signals:
            tier = "HYPOTHESIS_GENERATING"
            if s.causal_confidence >= 0.70:
                tier = "SUPPORTIVE (but still observational)"
            elif s.causal_confidence >= 0.50:
                tier = "SUGGESTIVE"
            elif s.causal_confidence >= 0.30:
                tier = "WEAK"

            estimates.append({
                "signal_id": s.signal_id,
                "causal_confidence": s.causal_confidence,
                "tier": tier,
                "rationale": s.causal_confidence_rationale,
                "governance_rule": "Observational association does NOT establish causation. RCT required for causal inference.",
            })

        avg = sum(e["causal_confidence"] for e in estimates) / max(len(estimates), 1)
        return {
            "estimates": estimates,
            "average_causal_confidence": round(avg, 3),
            "overall_assessment": "All signals are HYPOTHESIS-GENERATING — none establish causation",
        }


# ── RWE Signal Scoring Node ──

class RWESignalScoringNode:
    def score(self, signals: list[RWESignal]) -> dict:
        items = []
        for s in signals:
            strength_map = {"HIGH": 0.85, "MODERATE": 0.55, "LOW-MODERATE": 0.35, "LOW": 0.15}
            base = strength_map.get(s.signal_strength, 0.5)
            adjusted = base * (1 - BIAS_LEVELS.get(
                s.bias_assessment.get("overall_bias_risk", "MODERATE").upper().replace(" ", "-"), 0.5
            ))

            items.append({
                "signal_id": s.signal_id,
                "signal_type": s.signal_type,
                "drug_name": s.drug_name,
                "indication": s.indication,
                "signal_strength": s.signal_strength,
                "raw_score": round(base, 3),
                "bias_adjusted_score": round(max(0.0, adjusted), 3),
                "causal_confidence": s.causal_confidence,
                "confidence": s.confidence,
                "governance_rule": "RWE is hypothesis-generating — not proof of causation or efficacy",
            })

        return {
            "signals": sorted(items, key=lambda x: x["bias_adjusted_score"], reverse=True),
            "total_signals": len(items),
            "hypothesis_only": len(items),  # all RWE signals are hypothesis-only
        }


# ── Pipeline ──

@dataclass
class RWEResult:
    signals: list[RWESignal]
    stratification: list[dict]
    off_label: list[dict]
    ae_inversions: list[dict]
    confounding: list[dict]
    bias_analysis: dict
    causal_confidence: dict
    scoring: dict
    pipeline_hash: str = ""


class RWEPipeline:
    def __init__(self):
        self.ingestion = RWEIngestionNode()
        self.stratification = PopulationStratificationNode()
        self.off_label = OffLabelSignalNode()
        self.ae_inversion = AdverseEventInversionNode()
        self.confounding = ConfoundingAnalysisNode()
        self.bias = BiasEstimationNode()
        self.causal = CausalConfidenceNode()
        self.scorer = RWESignalScoringNode()

    def process(self, records: list[dict], state: WorkflowState) -> RWEResult:
        signals = self.ingestion.ingest(records)
        stratification = self.stratification.stratify(signals)
        off_label = self.off_label.detect(signals)
        ae_inversions = self.ae_inversion.analyze(signals)
        confounding = self.confounding.analyze(signals)
        bias_analysis = self.bias.estimate(signals)
        causal_confidence = self.causal.estimate(signals)
        scoring = self.scorer.score(signals)

        # Populate scientific state
        sci = state.scientific_state
        sci.rwe_evidence = scoring["signals"]

        # Negative evidence: signals with LOW causal confidence
        sci.negative_evidence.extend([
            {
                "evidence_id": f"RWE-NEG-{s.signal_id}",
                "signal_id": s.signal_id,
                "support_direction": "LOW_CONFIDENCE",
                "source_type": "RWE",
                "reason": f"Causal confidence {s.causal_confidence}: {s.causal_confidence_rationale[:100]}",
                "provenance": s.source_provenance,
            }
            for s in signals if s.causal_confidence < 0.40
        ])

        # Contradictions: signals with conflicting subgroup effects
        for st in stratification:
            if st.get("has_heterogeneity"):
                sci.contradictions.append({
                    "contradiction_id": f"CONTR-RWE-{st['signal_id']}",
                    "type": "POPULATION_HETEROGENEITY",
                    "signal_id": st["signal_id"],
                    "details": [sg["subgroup"] for sg in st.get("subgroups", [])],
                    "source": "RWE_DOMAIN",
                })

        pipeline_data = {
            "signal_count": len(signals),
            "signal_types": list({s.signal_type for s in signals}),
            "avg_causal_confidence": causal_confidence["average_causal_confidence"],
            "avg_bias_risk": bias_analysis["bias_risk_label"],
        }
        pipeline_hash = hashlib.sha256(
            json.dumps(pipeline_data, sort_keys=True, default=str).encode()
        ).hexdigest()

        return RWEResult(
            signals=signals, stratification=stratification, off_label=off_label,
            ae_inversions=ae_inversions, confounding=confounding,
            bias_analysis=bias_analysis, causal_confidence=causal_confidence,
            scoring=scoring, pipeline_hash=pipeline_hash,
        )

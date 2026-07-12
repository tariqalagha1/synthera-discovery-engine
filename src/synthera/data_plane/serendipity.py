"""Serendipity Discovery Intelligence Domain — VS-0005.

Implements: failed trial mining, secondary endpoint mining,
unexpected responder detection, off-target discovery,
dose anomaly detection, drug-drug interaction opportunity,
cross-indication signal discovery, serendipity signal scoring.

Governance rule: Serendipity generates hypotheses, NOT proof of efficacy or causation.
Unexpected observations are scientific signals, not conclusions.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from synthera.state.schema import WorkflowState

VALID_SERENDIPITY_TYPES = {
    "FAILED_TRIAL", "SECONDARY_ENDPOINT", "UNEXPECTED_RESPONDER",
    "OFF_TARGET", "DOSE_ANOMALY", "DRUG_INTERACTION", "CROSS_INDICATION",
}

PLAUSIBILITY_LEVELS = {
    "HIGH": 0.8, "MODERATE": 0.5, "LOW": 0.2, "UNKNOWN": 0.1,
}


@dataclass
class SerendipitySignal:
    signal_id: str
    signal_type: str
    drug_name: str
    drug_id: str
    original_intent: str                  # what the trial/observation was originally investigating
    original_indication: str             # originally approved or intended indication
    unexpected_observation: str          # the serendipitous finding
    trial_name: str                      # trial or observation source name
    trial_phase: str                     # Phase I, II, III, IV, Post-Marketing, Observational
    primary_endpoint: str
    primary_outcome: str                 # MET, NOT MET, INCONCLUSIVE
    secondary_endpoint_of_interest: str  # which secondary endpoint showed unexpected benefit
    secondary_outcome: str
    effect_size_secondary: str
    p_value_secondary: str
    unexpected_responder_subgroup: str   # demographic or clinical subgroup that responded
    unexpected_responder_effect: str
    off_target_mechanism: str            # proposed off-target pharmacology
    off_target_confidence: str
    dose_anomaly_observation: str        # unexpected dose-response pattern
    dose_anomaly_hypothesis: str
    interacting_drug: str                # companion drug in interaction opportunity
    interaction_observation: str
    interaction_mechanism_hypothesis: str
    cross_indication_source: str         # where cross-indication signal came from
    cross_indication_target: str
    source_provenance: str               # QG-03 required
    competing_explanations: list[str]    # mandatory — alternative explanations
    mechanistic_plausibility: str        # HIGH, MODERATE, LOW, UNKNOWN
    reproducibility_status: str          # REPLICATED, UNREPLICATED, PENDING
    reproducibility_details: str
    bias_assessment: dict
    confidence: float
    uncertainty: str
    supporting_evidence: list[str]       # evidence supporting the signal
    contradicting_evidence: list[str]    # evidence against the signal (must preserve!)
    hypothesis_generated: str

    @classmethod
    def from_dict(cls, d: dict) -> "SerendipitySignal":
        fdefs = cls.__dataclass_fields__
        kwargs = {}
        for k in fdefs:
            v = d.get(k)
            if v is None:
                if k in ("competing_explanations", "supporting_evidence",
                         "contradicting_evidence"):
                    v = []
                elif k in ("bias_assessment",):
                    v = {}
                elif isinstance(fdefs[k].default, float):
                    v = 0.0
                else:
                    v = ""
            kwargs[k] = v
        return cls(**kwargs)


# ── Failed Trial Mining Node ──

class FailedTrialMiningNode:
    """Mine failed trials for therapeutic opportunities — secondary endpoints,
    subgroup signals, or unexpected outcomes that escaped detection."""

    def mine(self, signals: list[SerendipitySignal]) -> list[dict]:
        results = []
        for s in signals:
            if s.signal_type not in ("FAILED_TRIAL",):
                continue
            results.append({
                "signal_id": s.signal_id,
                "drug_name": s.drug_name,
                "trial_name": s.trial_name,
                "trial_phase": s.trial_phase,
                "original_intent": s.original_intent,
                "primary_endpoint": s.primary_endpoint,
                "primary_outcome": s.primary_outcome,
                "secondary_of_interest": s.secondary_endpoint_of_interest,
                "secondary_outcome": s.secondary_outcome,
                "effect_size_secondary": s.effect_size_secondary,
                "p_value_secondary": s.p_value_secondary,
                "hypothesis": s.hypothesis_generated,
                "governance_flag": "FAILED_PRIMARY — secondary signal is hypothesis-generating only",
            })
        return results


# ── Secondary Endpoint Mining Node ──

class SecondaryEndpointMiningNode:
    """Extract unexpected therapeutic signals from secondary endpoints
    regardless of primary outcome status."""

    def mine(self, signals: list[SerendipitySignal]) -> list[dict]:
        results = []
        for s in signals:
            if s.signal_type not in ("SECONDARY_ENDPOINT", "FAILED_TRIAL"):
                continue
            if not s.secondary_endpoint_of_interest:
                continue
            results.append({
                "signal_id": s.signal_id,
                "drug_name": s.drug_name,
                "original_intent": s.original_intent,
                "secondary_endpoint": s.secondary_endpoint_of_interest,
                "effect_size": s.effect_size_secondary,
                "p_value": s.p_value_secondary,
                "hypothesis": s.hypothesis_generated,
                "caution": ("Secondary endpoints are exploratory by design. "
                            "Multiplicity not controlled unless pre-specified. "
                            "Hypothesis-generating only."),
            })
        return results


# ── Unexpected Responder Node ──

class UnexpectedResponderNode:
    """Identify subpopulations that showed unexpected therapeutic response."""

    def detect(self, signals: list[SerendipitySignal]) -> list[dict]:
        results = []
        for s in signals:
            if s.signal_type not in ("UNEXPECTED_RESPONDER", "FAILED_TRIAL"):
                continue
            if not s.unexpected_responder_subgroup:
                continue
            results.append({
                "signal_id": s.signal_id,
                "drug_name": s.drug_name,
                "subgroup": s.unexpected_responder_subgroup,
                "effect": s.unexpected_responder_effect,
                "original_intent": s.original_intent,
                "hypothesis": s.hypothesis_generated,
                "governance_flag": (
                    "Subgroup finding is hypothesis-generating. "
                    "Requires prospective validation in dedicated trial."
                ),
            })
        return results


# ── Off-Target Discovery Node ──

class OffTargetDiscoveryNode:
    """Identify therapeutic opportunities from off-target pharmacology."""

    def discover(self, signals: list[SerendipitySignal]) -> list[dict]:
        results = []
        for s in signals:
            if s.signal_type not in ("OFF_TARGET",):
                continue
            plausibility_score = PLAUSIBILITY_LEVELS.get(
                s.mechanistic_plausibility.upper(), 0.1
            )
            results.append({
                "signal_id": s.signal_id,
                "drug_name": s.drug_name,
                "off_target_mechanism": s.off_target_mechanism,
                "confidence": s.off_target_confidence,
                "mechanistic_plausibility": s.mechanistic_plausibility,
                "plausibility_score": plausibility_score,
                "hypothesis": s.hypothesis_generated,
                "governance_flag": (
                    "Off-target pharmacology is hypothesis-generating. "
                    "In vitro binding does not establish in vivo efficacy."
                ),
            })
        return results


# ── Dose Anomaly Node ──

class DoseAnomalyNode:
    """Detect unexpected dose-response patterns that may indicate
    new therapeutic windows or alternative mechanisms."""

    def detect(self, signals: list[SerendipitySignal]) -> list[dict]:
        results = []
        for s in signals:
            if s.signal_type not in ("DOSE_ANOMALY",):
                continue
            results.append({
                "signal_id": s.signal_id,
                "drug_name": s.drug_name,
                "observation": s.dose_anomaly_observation,
                "hypothesis": s.dose_anomaly_hypothesis,
                "original_intent": s.original_intent,
                "governance_flag": (
                    "Dose anomaly is hypothesis-generating. "
                    "Non-linear dose-response requires independent confirmation."
                ),
            })
        return results


# ── Interaction Opportunity Node ──

class InteractionOpportunityNode:
    """Identify unexpected beneficial drug-drug interactions that may
    represent novel combination therapeutic opportunities."""

    def discover(self, signals: list[SerendipitySignal]) -> list[dict]:
        results = []
        for s in signals:
            if s.signal_type not in ("DRUG_INTERACTION",):
                continue
            results.append({
                "signal_id": s.signal_id,
                "drug_name": s.drug_name,
                "interacting_drug": s.interacting_drug,
                "observation": s.interaction_observation,
                "mechanism_hypothesis": s.interaction_mechanism_hypothesis,
                "hypothesis": s.hypothesis_generated,
                "governance_flag": (
                    "Interaction observation is hypothesis-generating. "
                    "Combination safety must be established before clinical investigation."
                ),
            })
        return results


# ── Cross-Indication Discovery Node ──

class CrossIndicationDiscoveryNode:
    """Identify cross-indication signals — a drug investigated for one condition
    showing unexpected benefit in a different therapeutic area."""

    def discover(self, signals: list[SerendipitySignal]) -> list[dict]:
        results = []
        for s in signals:
            if s.signal_type not in ("CROSS_INDICATION",):
                continue
            results.append({
                "signal_id": s.signal_id,
                "drug_name": s.drug_name,
                "source_indication": s.cross_indication_source,
                "target_indication": s.cross_indication_target,
                "observation": s.unexpected_observation,
                "hypothesis": s.hypothesis_generated,
                "governance_flag": (
                    "Cross-indication signal is hypothesis-generating. "
                    "Disease biology must be independently validated."
                ),
            })
        return results


# ── Competing Explanation Analysis Node ──

class CompetingExplanationNode:
    """Analyze competing explanations for each serendipity signal.
    Mandatory per scientific governance rules."""

    def analyze(self, signals: list[SerendipitySignal]) -> list[dict]:
        results = []
        for s in signals:
            explanation_count = len(s.competing_explanations)
            status = "ADEQUATE"
            if explanation_count == 0:
                status = "INCOMPLETE — no competing explanations documented"
            elif explanation_count < 2:
                status = "PARTIAL — at least 2 competing explanations required"
            results.append({
                "signal_id": s.signal_id,
                "competing_explanations": s.competing_explanations,
                "count": explanation_count,
                "status": status,
            })
        return results


# ── Serendipity Signal Scoring Node ──

class SerendipitySignalScoringNode:
    """Score serendipity signals for prioritization — combines
    reproducibility, mechanistic plausibility, and evidence quality."""

    def score(self, signals: list[SerendipitySignal]) -> dict:
        items = []
        for s in signals:
            rep_score = {"REPLICATED": 0.9, "UNREPLICATED": 0.3, "PENDING": 0.5}.get(
                s.reproducibility_status, 0.3
            )
            plausibility = PLAUSIBILITY_LEVELS.get(
                s.mechanistic_plausibility.upper(), 0.1
            )
            # Base score from reproducibility and plausibility
            base_score = (rep_score * 0.4) + (plausibility * 0.3) + (s.confidence * 0.3)
            # Bias penalty
            bias = s.bias_assessment.get("overall_bias_risk", "MODERATE")
            bias_penalty = {"LOW": 0.05, "MODERATE": 0.15, "HIGH": 0.30}.get(bias, 0.15)
            adjusted = max(0.0, base_score - bias_penalty)

            items.append({
                "signal_id": s.signal_id,
                "signal_type": s.signal_type,
                "drug_name": s.drug_name,
                "observation": s.unexpected_observation[:120],
                "reproducibility": s.reproducibility_status,
                "mechanistic_plausibility": s.mechanistic_plausibility,
                "raw_score": round(base_score, 3),
                "bias_adjusted_score": round(adjusted, 3),
                "confidence": s.confidence,
                "governance_rule": (
                    "Serendipity observations are scientific signals, not conclusions. "
                    "Hypothesis-generating only — do not establish efficacy or causation."
                ),
            })

        return {
            "signals": sorted(items, key=lambda x: x["bias_adjusted_score"], reverse=True),
            "total_signals": len(items),
            "hypothesis_only": len(items),
        }


# ── Pipeline Result ──

@dataclass
class SerendipityResult:
    signals: list[SerendipitySignal]
    failed_trials: list[dict]
    secondary_endpoints: list[dict]
    unexpected_responders: list[dict]
    off_targets: list[dict]
    dose_anomalies: list[dict]
    interaction_opportunities: list[dict]
    cross_indications: list[dict]
    competing_explanations: list[dict]
    scoring: dict
    pipeline_hash: str = ""


# ── Pipeline ──

class SerendipityPipeline:
    def __init__(self):
        self.failed_trial_miner = FailedTrialMiningNode()
        self.secondary_miner = SecondaryEndpointMiningNode()
        self.unexpected_responder = UnexpectedResponderNode()
        self.off_target = OffTargetDiscoveryNode()
        self.dose_anomaly = DoseAnomalyNode()
        self.interaction = InteractionOpportunityNode()
        self.cross_indication = CrossIndicationDiscoveryNode()
        self.competing = CompetingExplanationNode()
        self.scorer = SerendipitySignalScoringNode()

    def _ingest(self, records: list[dict]) -> list[SerendipitySignal]:
        results = []
        for r in records:
            try:
                s = SerendipitySignal.from_dict(r)
                self._validate(s)
                results.append(s)
            except Exception:
                continue
        return results

    def _validate(self, s: SerendipitySignal) -> None:
        if not s.signal_id:
            raise ValueError("Missing signal_id")
        if s.signal_type not in VALID_SERENDIPITY_TYPES:
            raise ValueError(f"Invalid signal_type: {s.signal_type}")
        if not s.source_provenance:
            raise ValueError("Missing source_provenance — required for QG-03")
        if not s.original_intent:
            raise ValueError("Missing original_intent — required for audit")
        if not s.unexpected_observation:
            raise ValueError("Missing unexpected_observation")

    def process(self, records: list[dict], state: WorkflowState) -> SerendipityResult:
        signals = self._ingest(records)
        failed_trials = self.failed_trial_miner.mine(signals)
        secondary_endpoints = self.secondary_miner.mine(signals)
        unexpected_responders = self.unexpected_responder.detect(signals)
        off_targets = self.off_target.discover(signals)
        dose_anomalies = self.dose_anomaly.detect(signals)
        interaction_opportunities = self.interaction.discover(signals)
        cross_indications = self.cross_indication.discover(signals)
        competing_explanations = self.competing.analyze(signals)
        scoring = self.scorer.score(signals)

        # Populate scientific state — serendipity_signals only
        sci = state.scientific_state
        sci.serendipity_signals = scoring["signals"]

        # Negative evidence: unreproducible signals
        sci.negative_evidence.extend([
            {
                "evidence_id": f"SER-NEG-{s.signal_id}",
                "signal_id": s.signal_id,
                "support_direction": "UNREPRODUCIBLE",
                "source_type": "SERENDIPITY",
                "reason": f"Reproducibility: {s.reproducibility_status}. {s.reproducibility_details[:150]}",
                "provenance": s.source_provenance,
            }
            for s in signals if s.reproducibility_status == "UNREPLICATED"
        ])

        # Negative evidence: low mechanistic plausibility
        sci.negative_evidence.extend([
            {
                "evidence_id": f"SER-MECH-NEG-{s.signal_id}",
                "signal_id": s.signal_id,
                "support_direction": "LOW_PLAUSIBILITY",
                "source_type": "SERENDIPITY",
                "reason": f"Mechanistic plausibility: {s.mechanistic_plausibility}",
                "provenance": s.source_provenance,
            }
            for s in signals if s.mechanistic_plausibility.upper() in ("LOW", "UNKNOWN")
        ])

        # Contradictions: signals with competing explanations vs. claimed hypothesis
        for ce in competing_explanations:
            if ce["status"] != "ADEQUATE":
                sci.contradictions.append({
                    "contradiction_id": f"CONTR-SER-{ce['signal_id']}",
                    "type": "COMPETING_EXPLANATION_GAP",
                    "signal_id": ce["signal_id"],
                    "details": ce["competing_explanations"],
                    "status": ce["status"],
                    "source": "SERENDIPITY_DOMAIN",
                })

        # Contradictions: signals with documented contradicting evidence (preserved!)
        for s in signals:
            if s.contradicting_evidence:
                sci.contradictions.append({
                    "contradiction_id": f"CONTR-SER-EV-{s.signal_id}",
                    "type": "SELF_DOCUMENTED_CONTRADICTION",
                    "signal_id": s.signal_id,
                    "details": s.contradicting_evidence,
                    "source": "SERENDIPITY_DOMAIN",
                })

        pipeline_data = {
            "signal_count": len(signals),
            "signal_types": list({s.signal_type for s in signals}),
            "reproducible_count": sum(1 for s in signals if s.reproducibility_status == "REPLICATED"),
        }
        pipeline_hash = hashlib.sha256(
            json.dumps(pipeline_data, sort_keys=True, default=str).encode()
        ).hexdigest()

        return SerendipityResult(
            signals=signals,
            failed_trials=failed_trials,
            secondary_endpoints=secondary_endpoints,
            unexpected_responders=unexpected_responders,
            off_targets=off_targets,
            dose_anomalies=dose_anomalies,
            interaction_opportunities=interaction_opportunities,
            cross_indications=cross_indications,
            competing_explanations=competing_explanations,
            scoring=scoring,
            pipeline_hash=pipeline_hash,
        )

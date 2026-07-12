"""POST_MARKET_MONITORING — continuous signal surveillance after workflow completion.

Pattern B fusion domain. Reads from scientific_state and triggers
re-evaluation when new evidence appears for monitored drugs.

Governance: monitoring is hypothesis-generating, not clinical decision-making.
"""

from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


class MonitorSignalType(str, Enum):
    NEW_LITERATURE = "NEW_LITERATURE"
    NEW_RWE_SIGNAL = "NEW_RWE_SIGNAL"
    NEW_SAFETY_SIGNAL = "NEW_SAFETY_SIGNAL"
    NEW_MECHANISM = "NEW_MECHANISM"
    CONTRADICTION_EMERGED = "CONTRADICTION_EMERGED"
    EVIDENCE_STRENGTHENED = "EVIDENCE_STRENGTHENED"
    EVIDENCE_WEAKENED = "EVIDENCE_WEAKENED"
    REGULATORY_UPDATE = "REGULATORY_UPDATE"
    NO_NEW_SIGNALS = "NO_NEW_SIGNALS"


class SignalSeverity(str, Enum):
    CRITICAL = "CRITICAL"     # Immediate re-evaluation needed
    HIGH = "HIGH"             # Significant new evidence
    MODERATE = "MODERATE"     # Incremental new evidence
    LOW = "LOW"               # Minor update
    INFO = "INFO"             # No action needed


GOVERNANCE_STATEMENT = (
    "POST_MARKET_MONITORING is a surveillance capability, NOT a clinical decision tool. "
    "All detected signals are hypothesis-generating only. "
    "Post-market signals do not constitute proof of efficacy or safety. "
    "Human review is mandatory before any clinical action. "
    "Negative evidence is preserved. Contradictions are preserved. "
    "Monitoring does not replace pharmacovigilance obligations."
)


@dataclass
class MonitoringSignal:
    """A signal detected during post-market monitoring."""
    signal_id: str = field(default_factory=lambda: str(uuid4()))
    signal_type: MonitorSignalType = MonitorSignalType.NO_NEW_SIGNALS
    severity: SignalSeverity = SignalSeverity.INFO
    drug_name: str = ""
    disease_name: str = ""
    description: str = ""
    source: str = ""
    confidence: float = 0.0
    prior_conclusion: str = ""     # What was concluded previously
    new_evidence_summary: str = ""  # What changed
    recommendation: str = ""        # RE-EVALUATE, MONITOR, NO_ACTION
    detected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "signal_id": self.signal_id,
            "signal_type": self.signal_type.value,
            "severity": self.severity.value,
            "drug_name": self.drug_name,
            "disease_name": self.disease_name,
            "description": self.description,
            "source": self.source,
            "confidence": self.confidence,
            "prior_conclusion": self.prior_conclusion,
            "new_evidence_summary": self.new_evidence_summary,
            "recommendation": self.recommendation,
            "detected_at": self.detected_at,
            "metadata": self.metadata,
        }


@dataclass
class PostMarketResult:
    """Result of a post-market monitoring cycle."""
    result_id: str = field(default_factory=lambda: str(uuid4()))
    monitored_drugs: list[str] = field(default_factory=list)
    signals_detected: list[MonitoringSignal] = field(default_factory=list)
    new_signals_count: int = 0
    requires_reevaluation: bool = False
    governance: str = GOVERNANCE_STATEMENT
    cycle_timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    pipeline_hash: str = ""

    def compute_hash(self) -> str:
        payload = json.dumps({
            "monitored_drugs": sorted(self.monitored_drugs),
            "signals_count": self.new_signals_count,
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    def to_dict(self) -> dict:
        return {
            "result_id": self.result_id,
            "monitored_drugs": self.monitored_drugs,
            "signals_detected": [s.to_dict() for s in self.signals_detected],
            "new_signals_count": self.new_signals_count,
            "requires_reevaluation": self.requires_reevaluation,
            "governance": self.governance,
            "cycle_timestamp": self.cycle_timestamp,
            "pipeline_hash": self.pipeline_hash,
        }


# ═══════════════════════════════════════════════════════════════
# Monitoring Pipeline
# ═══════════════════════════════════════════════════════════════

class PostMarketPipeline:
    """Continuous signal surveillance pipeline.

    After a workflow reaches COMPLETE, the monitoring loop checks
    for new evidence that might change the prior conclusion.
    """

    def process(self, state: dict) -> PostMarketResult:
        """Run a monitoring cycle against the current scientific state.

        Reads evidence domains, checks for signals that would warrant
        re-evaluation of prior conclusions.

        Args:
            state: WorkflowState (dict) with scientific_state populated.

        Returns:
            PostMarketResult with detected signals and recommendations.
        """
        sci = state.get("scientific_state", {})
        if hasattr(sci, "model_dump"):
            sci = sci.model_dump()

        result = PostMarketResult()

        # Extract monitored drugs from completed workflows
        monitored_drugs = self._extract_monitored_drugs(sci)
        result.monitored_drugs = list(monitored_drugs)

        # Safely extract items (handle nested model instances)
        def _safe_items(domain: str) -> list[dict]:
            items = sci.get(domain, []) or []
            return [
                i.model_dump() if hasattr(i, "model_dump") else i
                for i in items
            ]

        # Check each evidence domain for new signals
        signals = []

        # 1. Check literature for new publications
        lit_signals = self._check_literature_signals(_safe_items("literature_evidence"))
        signals.extend(lit_signals)

        # 2. Check RWE for new real-world signals
        rwe_signals = self._check_rwe_signals(_safe_items("rwe_evidence"))
        signals.extend(rwe_signals)

        # 3. Check for new safety signals
        safety_signals = self._check_safety_signals(_safe_items("molecular_safety_profiles"))
        signals.extend(safety_signals)

        # 4. Check contradictions against prior conclusions
        contra_signals = self._check_contradictions(_safe_items("contradictions"))
        signals.extend(contra_signals)

        # 5. Check if existing evidence strengthened or weakened
        strength_signals = self._check_evidence_strength_changes(_safe_items("mechanism_dossiers"))
        signals.extend(strength_signals)

        result.signals_detected = signals
        result.new_signals_count = len([s for s in signals
                                         if s.signal_type != MonitorSignalType.NO_NEW_SIGNALS])
        result.requires_reevaluation = any(
            s.severity in (SignalSeverity.CRITICAL, SignalSeverity.HIGH)
            for s in signals
        )
        result.pipeline_hash = result.compute_hash()

        return result

    def _extract_monitored_drugs(self, sci: dict) -> set[str]:
        """Extract unique drug names from all evidence domains."""
        drugs: set[str] = set()

        for domain in ["literature_evidence", "rwe_evidence", "serendipity_signals",
                        "mechanism_dossiers"]:
            items = sci.get(domain, []) or []
            for item in items:
                if hasattr(item, "model_dump"):
                    item = item.model_dump()
                drug = item.get("drug_name", item.get("drug", "")) if isinstance(item, dict) else ""
                if drug:
                    drugs.add(drug)

        return drugs

    def _check_literature_signals(self, items: list[dict]) -> list[MonitoringSignal]:
        """Check literature evidence for new or changed signals."""
        signals = []

        if not items:
            signals.append(MonitoringSignal(
                signal_type=MonitorSignalType.NO_NEW_SIGNALS,
                severity=SignalSeverity.INFO,
                description="No literature evidence to monitor",
                recommendation="NO_ACTION",
            ))
            return signals

        for item in items:
            conf = item.get("confidence", 0.5)
            try:
                conf = float(conf)
            except (TypeError, ValueError):
                conf = 0.5
            if conf > 0.80:
                signals.append(MonitoringSignal(
                    signal_type=MonitorSignalType.EVIDENCE_STRENGTHENED,
                    severity=SignalSeverity.MODERATE,
                    drug_name=item.get("drug_name", ""),
                    disease_name=item.get("disease_name", ""),
                    description=f"High-confidence literature evidence ({conf:.2f})",
                    source="literature",
                    confidence=conf,
                    recommendation="MONITOR" if conf < 0.90 else "RE-EVALUATE",
                ))

        return signals if signals else [MonitoringSignal(
            signal_type=MonitorSignalType.NO_NEW_SIGNALS,
            severity=SignalSeverity.INFO,
            description="No significant literature changes",
            recommendation="NO_ACTION",
        )]

    def _check_rwe_signals(self, items: list[dict]) -> list[MonitoringSignal]:
        """Check RWE for new real-world signals."""
        signals = []

        for item in items:
            conf = item.get("confidence", item.get("signal_strength", 0.5))
            try:
                conf = float(conf)
            except (TypeError, ValueError):
                conf = 0.5
            if conf > 0.70:
                signals.append(MonitoringSignal(
                    signal_type=MonitorSignalType.NEW_RWE_SIGNAL,
                    severity=SignalSeverity.MODERATE,
                    drug_name=item.get("drug_name", ""),
                    disease_name=item.get("disease_name", ""),
                    description=item.get("finding", item.get("summary", "RWE signal detected")),
                    source="rwe",
                    confidence=conf,
                    recommendation="MONITOR",
                ))

        return signals if signals else [MonitoringSignal(
            signal_type=MonitorSignalType.NO_NEW_SIGNALS,
            severity=SignalSeverity.INFO,
            description="No significant RWE changes",
            recommendation="NO_ACTION",
        )]

    def _check_safety_signals(self, profiles: list[dict]) -> list[MonitoringSignal]:
        """Check for new safety signals."""
        signals = []

        for item in profiles:
            risk_flags = item.get("risk_flags", item.get("alerts", []))
            if risk_flags:
                signals.append(MonitoringSignal(
                    signal_type=MonitorSignalType.NEW_SAFETY_SIGNAL,
                    severity=SignalSeverity.HIGH,
                    drug_name=item.get("drug_name", ""),
                    description=f"Safety risk flags: {risk_flags}",
                    source="safety",
                    confidence=item.get("confidence", 0.5),
                    recommendation="RE-EVALUATE",
                ))

        return signals if signals else [MonitoringSignal(
            signal_type=MonitorSignalType.NO_NEW_SIGNALS,
            severity=SignalSeverity.INFO,
            description="No safety concerns detected",
            recommendation="NO_ACTION",
        )]

    def _check_contradictions(self, contradictions: list[dict]) -> list[MonitoringSignal]:
        """Check contradictions that challenge prior conclusions."""
        signals = []

        for item in contradictions:
            signals.append(MonitoringSignal(
                signal_type=MonitorSignalType.CONTRADICTION_EMERGED,
                severity=SignalSeverity.HIGH,
                drug_name=item.get("drug_name", ""),
                description=item.get("description", item.get("summary", "Contradiction detected")),
                source="contradiction",
                confidence=0.5,
                prior_conclusion="Prior evidence may be challenged by new contradictory findings",
                recommendation="RE-EVALUATE",
            ))

        return signals if signals else [MonitoringSignal(
            signal_type=MonitorSignalType.NO_NEW_SIGNALS,
            severity=SignalSeverity.INFO,
            description="No new contradictions detected",
            recommendation="NO_ACTION",
        )]

    def _check_evidence_strength_changes(self, mechanisms: list[dict]) -> list[MonitoringSignal]:
        """Check if evidence confidence has changed significantly."""
        signals = []

        for item in mechanisms:
            conf = item.get("confidence", 0.5)
            try:
                conf = float(conf)
            except (TypeError, ValueError):
                conf = 0.5
            if conf > 0.85:
                signals.append(MonitoringSignal(
                    signal_type=MonitorSignalType.EVIDENCE_STRENGTHENED,
                    severity=SignalSeverity.LOW,
                    drug_name=item.get("drug_name", ""),
                    description=f"Strong mechanistic evidence ({conf:.2f})",
                    source="mechanism",
                    confidence=conf,
                    recommendation="MONITOR",
                ))

        return signals if signals else [MonitoringSignal(
            signal_type=MonitorSignalType.NO_NEW_SIGNALS,
            severity=SignalSeverity.INFO,
            description="No significant evidence strength changes",
            recommendation="NO_ACTION",
        )]


# Singleton for workflow integration
_pipeline: PostMarketPipeline | None = None


def get_pipeline() -> PostMarketPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = PostMarketPipeline()
    return _pipeline

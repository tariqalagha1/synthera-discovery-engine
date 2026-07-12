"""Prospective Discovery Validation — MISSION-0102.

Evaluates Synthera's ability to generate NOVEL therapeutic hypotheses
that are not currently approved indications. Generates 8 prospective
candidates across multiple therapeutic areas, runs them through the
governed pipeline, and produces confidence distributions and review queues.

All outputs are hypotheses only — do not imply efficacy or causation.
"""
from __future__ import annotations
import json
import os
import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from synthera.state.schema import WorkflowState, LifecycleStage
from synthera.workflow import build_workflow, create_checkpointer


class HypothesisConfidence(str, Enum):
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"
    SPECULATIVE = "SPECULATIVE"


@dataclass
class ProspectiveCandidate:
    candidate_id: str
    drug_name: str
    drug_id: str
    proposed_indication: str
    hypothesis: str
    mechanism_rationale: str
    evidence_domains_expected: list[str]
    safety_notes: str
    is_approved: bool = False  # must be False for prospective

    def to_dict(self) -> dict:
        return {
            "candidate_id": self.candidate_id,
            "drug_name": self.drug_name,
            "proposed_indication": self.proposed_indication,
            "hypothesis": self.hypothesis,
            "mechanism_rationale": self.mechanism_rationale,
            "evidence_domains_expected": self.evidence_domains_expected,
        }


@dataclass
class ProspectiveResult:
    candidate: ProspectiveCandidate
    passed_governance: bool
    lifecycle_stage: str
    confidence: float
    evidence_domains_found: list[str]
    mechanism_plausibility: str
    safety_score: float
    contradictions_count: int
    recommendation: str
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "candidate_id": self.candidate.candidate_id,
            "drug_name": self.candidate.drug_name,
            "proposed_indication": self.candidate.proposed_indication,
            "passed_governance": self.passed_governance,
            "lifecycle_stage": self.lifecycle_stage,
            "confidence": round(self.confidence, 3),
            "evidence_domains_found": self.evidence_domains_found,
            "mechanism_plausibility": self.mechanism_plausibility,
            "safety_score": round(self.safety_score, 3),
            "contradictions_count": self.contradictions_count,
            "recommendation": self.recommendation,
            "error": self.error,
        }


@dataclass
class ProspectiveReport:
    report_id: str = "PROS-0102-001"
    total_candidates: int = 0
    governance_passed: int = 0
    governance_failed: int = 0
    high_confidence: int = 0
    moderate_confidence: int = 0
    low_confidence: int = 0
    speculative: int = 0
    average_evidence_domains: float = 0.0
    results: list[ProspectiveResult] = field(default_factory=list)
    generated_at: str = ""

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "metrics": {
                "total_candidates": self.total_candidates,
                "governance_passed": self.governance_passed,
                "governance_failed": self.governance_failed,
                "high_confidence": self.high_confidence,
                "moderate_confidence": self.moderate_confidence,
                "low_confidence": self.low_confidence,
                "speculative": self.speculative,
                "average_evidence_domains": round(self.average_evidence_domains, 1),
            },
            "results": [r.to_dict() for r in self.results],
            "generated_at": self.generated_at,
        }


# ── Prospective Candidates ──

PROSPECTIVE_CANDIDATES = [
    ProspectiveCandidate(
        candidate_id="PROS-001",
        drug_name="metformin",
        drug_id="DB00331",
        proposed_indication="Frailty prevention in elderly",
        hypothesis="Metformin may delay onset of physical frailty through AMPK-mediated improvement in mitochondrial function and reduction of senescent cell burden in aging muscle tissue.",
        mechanism_rationale="AMPK activation → mitochondrial biogenesis; mTOR inhibition → reduced senescence; Complex I inhibition → metabolic reprogramming in aged tissues",
        evidence_domains_expected=["Literature", "RWE", "Mechanism"],
        safety_notes="Well-established safety profile. Lactic acidosis risk rare (<10/100,000 patient-years). Monitor renal function in elderly.",
    ),
    ProspectiveCandidate(
        candidate_id="PROS-002",
        drug_name="propranolol",
        drug_id="DB00571",
        proposed_indication="Infantile hemangioma — expanded use",
        hypothesis="Oral and topical beta-blockade induces regression of infantile hemangiomas through vasoconstriction, inhibition of VEGF, and induction of apoptosis in proliferating endothelial cells.",
        mechanism_rationale="Beta-2 adrenergic receptor blockade → reduced cAMP → decreased VEGF expression; RAF-MEK-ERK pathway inhibition in hemangioma stem cells",
        evidence_domains_expected=["Literature", "Mechanism", "RWE"],
        safety_notes="Oral propranolol already approved for IH (Hemangeol 2014). This evaluates expanded indications: earlier treatment initiation, topical formulations.",
    ),
    ProspectiveCandidate(
        candidate_id="PROS-003",
        drug_name="naltrexone",
        drug_id="DB00704",
        proposed_indication="Low-dose naltrexone (LDN) for fibromyalgia",
        hypothesis="Transient opioid receptor blockade at 1.5-4.5 mg/day triggers compensatory upregulation of endogenous opioids (beta-endorphin) and reduces microglial TLR4-mediated neuroinflammation.",
        mechanism_rationale="Biphasic dose-response: low-dose transient blockade → endogenous opioid rebound; TLR4 antagonism on microglia → reduced neuroinflammation; paradoxical immunomodulation",
        evidence_domains_expected=["Mechanism", "RWE", "Serendipity"],
        safety_notes="Low-dose naltrexone has favorable safety profile. Evidence base mixed — largest RCT for fibromyalgia was negative. Hypothesis-generating only.",
    ),
    ProspectiveCandidate(
        candidate_id="PROS-004",
        drug_name="metformin",
        drug_id="DB00331",
        proposed_indication="COVID-19 severity reduction in high-risk patients",
        hypothesis="Metformin may reduce COVID-19 severity through AMPK-mediated reduction of ACE2 expression, inhibition of viral replication via mTOR suppression, and attenuation of cytokine storm through NF-kB inhibition.",
        mechanism_rationale="AMPK activation → reduced ACE2 expression (SARS-CoV-2 entry receptor); mTOR inhibition → reduced viral protein translation; anti-inflammatory effects via NF-kB/IL-6 pathway",
        evidence_domains_expected=["Literature", "RWE", "Mechanism"],
        safety_notes="Multiple observational studies show reduced mortality in metformin users with COVID-19. RCTs ongoing. Not a substitute for vaccination or antivirals.",
    ),
    ProspectiveCandidate(
        candidate_id="PROS-005",
        drug_name="colchicine",
        drug_id="DB01394",
        proposed_indication="Secondary prevention of cardiovascular events",
        hypothesis="Low-dose colchicine (0.5 mg/day) reduces residual inflammatory risk in patients with established cardiovascular disease by inhibiting NLRP3 inflammasome-mediated IL-1beta/IL-6 production.",
        mechanism_rationale="NLRP3 inflammasome inhibition → reduced IL-1beta and IL-6; tubulin polymerization inhibition → reduced neutrophil chemotaxis to atherosclerotic plaques",
        evidence_domains_expected=["RWE", "Mechanism", "Literature"],
        safety_notes="COLCOT and LoDoCo2 RCTs positive. FDA-approved for CV risk reduction (Lodoco 2023). This evaluates broader secondary prevention populations.",
    ),
    ProspectiveCandidate(
        candidate_id="PROS-006",
        drug_name="donepezil",
        drug_id="DB00843",
        proposed_indication="Prevention of postoperative delirium in elderly",
        hypothesis="Cholinesterase inhibition with donepezil may reduce incidence and severity of postoperative delirium by maintaining cholinergic tone during the perioperative period, counteracting anticholinergic effects of anesthetics.",
        mechanism_rationale="Acetylcholinesterase inhibition → preserved cholinergic signaling; anti-inflammatory effects via alpha-7 nAChR pathway; prevention of perioperative cognitive decline",
        evidence_domains_expected=["Literature", "Mechanism", "RWE"],
        safety_notes="Mixed clinical evidence — some studies show benefit, others null. No FDA approval for delirium. Perioperative use requires careful cardiac monitoring.",
    ),
    ProspectiveCandidate(
        candidate_id="PROS-007",
        drug_name="sildenafil",
        drug_id="DB00203",
        proposed_indication="Raynaud's phenomenon — severe, refractory",
        hypothesis="PDE5 inhibition with sildenafil improves digital blood flow and reduces severity/frequency of Raynaud's attacks through cGMP-mediated vasodilation in peripheral digital arterioles.",
        mechanism_rationale="PDE5 inhibition → increased cGMP → vascular smooth muscle relaxation; improved endothelial function; reduced platelet aggregation in microvasculature",
        evidence_domains_expected=["Literature", "Mechanism", "RWE"],
        safety_notes="Multiple small RCTs show mixed results. Not FDA-approved for Raynaud's. Off-label use documented. Evaluate for severe/refractory cases only.",
    ),
    ProspectiveCandidate(
        candidate_id="PROS-008",
        drug_name="metformin",
        drug_id="DB00331",
        proposed_indication="Chemotherapy-induced peripheral neuropathy prevention",
        hypothesis="Metformin may prevent chemotherapy-induced peripheral neuropathy (CIPN) through AMPK-mediated neuroprotection, reduction of mitochondrial oxidative stress in dorsal root ganglia, and suppression of neuroinflammation.",
        mechanism_rationale="AMPK activation → mitochondrial protection in neurons; mTOR inhibition → reduced neurotoxic protein accumulation; anti-inflammatory effects on Schwann cells and DRG neurons",
        evidence_domains_expected=["Mechanism", "Literature", "Serendipity"],
        safety_notes="Preclinical evidence strong (mouse models of CIPN). No human RCTs yet. Metformin's known safety profile supports investigation in cancer patients receiving neurotoxic chemotherapy.",
    ),
]


class ProspectiveDiscoveryHarness:
    """Generates and evaluates novel prospective therapeutic hypotheses."""

    def __init__(self):
        self.candidates = PROSPECTIVE_CANDIDATES
        self.results: list[ProspectiveResult] = []

    def run(self) -> ProspectiveReport:
        """Run all prospective candidates through the governed pipeline."""
        for cand in self.candidates:
            try:
                result = self._evaluate_candidate(cand)
                self.results.append(result)
            except Exception as e:
                self.results.append(ProspectiveResult(
                    candidate=cand,
                    passed_governance=False,
                    lifecycle_stage="ERROR",
                    confidence=0.0,
                    evidence_domains_found=[],
                    mechanism_plausibility="UNKNOWN",
                    safety_score=0.0,
                    contradictions_count=0,
                    recommendation="EVALUATION_FAILED",
                    error=str(e),
                ))
        return self._generate_report()

    def _evaluate_candidate(self, cand: ProspectiveCandidate) -> ProspectiveResult:
        graph = build_workflow().compile(checkpointer=create_checkpointer())

        initial = WorkflowState()
        sci = initial.scientific_state
        sci.input_context = {
            "drug_name": cand.drug_name,
            "disease_name": cand.proposed_indication,
            "rationale": cand.hypothesis,
            "source": f"PROSPECTIVE-{cand.candidate_id}",
            "owner": "prospective-discovery-harness",
        }
        sci.normalized_entities = {
            "drug_name": cand.drug_name,
            "drug_id": cand.drug_id,
            "disease_name": cand.proposed_indication,
        }

        config = {"configurable": {"thread_id": f"pros-{cand.candidate_id}"}}
        result = graph.invoke(initial, config)
        fs = WorkflowState(**result) if isinstance(result, dict) else result

        passed = fs.control_state.stage == LifecycleStage.COMPLETE
        confidence = self._extract_confidence(fs)
        domains = self._extract_domains(fs)
        mech_plausibility = self._extract_mech_plausibility(fs)
        safety = self._extract_safety(fs)
        contradictions = len(fs.scientific_state.contradictions)

        # Classify confidence tier
        if confidence >= 0.70:
            tier = HypothesisConfidence.HIGH
        elif confidence >= 0.50:
            tier = HypothesisConfidence.MODERATE
        elif confidence >= 0.30:
            tier = HypothesisConfidence.LOW
        else:
            tier = HypothesisConfidence.SPECULATIVE

        # Recommendation
        if passed and tier == HypothesisConfidence.HIGH:
            rec = "EXPERT_REVIEW_RECOMMENDED"
        elif passed and tier == HypothesisConfidence.MODERATE:
            rec = "EXPERT_REVIEW_SUGGESTED"
        elif passed:
            rec = "EVIDENCE_ENRICHMENT_NEEDED"
        else:
            rec = "GOVERNANCE_BLOCKED"

        return ProspectiveResult(
            candidate=cand,
            passed_governance=passed,
            lifecycle_stage=fs.control_state.stage.value,
            confidence=confidence,
            evidence_domains_found=domains,
            mechanism_plausibility=mech_plausibility,
            safety_score=safety,
            contradictions_count=contradictions,
            recommendation=rec,
        )

    def _extract_confidence(self, state: WorkflowState) -> float:
        ps = state.portfolio_state
        if ps.scientific_value > 0:
            return ps.scientific_value
        sci = state.scientific_state
        if sci.mechanism_dossiers:
            conf = sci.mechanism_dossiers[0].get("confidence", {})
            return conf.get("adjusted_score", 0.0)
        return 0.0

    def _extract_domains(self, state: WorkflowState) -> list[str]:
        domains = []
        sci = state.scientific_state
        if sci.literature_evidence:
            domains.append("Literature")
        if sci.traditional_evidence:
            domains.append("Ethnomedicine")
        if sci.rwe_evidence:
            domains.append("RWE")
        if sci.serendipity_signals:
            domains.append("Serendipity")
        if sci.mechanism_dossiers:
            domains.append("Mechanism")
        if sci.graph_predictions:
            domains.append("TxGNN")
        if sci.molecular_safety_profiles:
            domains.append("DeepChem")
        return domains

    def _extract_mech_plausibility(self, state: WorkflowState) -> str:
        sci = state.scientific_state
        if sci.mechanism_dossiers:
            conf = sci.mechanism_dossiers[0].get("confidence", {})
            tier = conf.get("confidence_tier", "UNKNOWN")
            return str(tier)
        return "UNASSESSED"

    def _extract_safety(self, state: WorkflowState) -> float:
        sci = state.scientific_state
        for profile in sci.molecular_safety_profiles:
            return profile.get("safety_score", 0.5)
        return 0.5

    def _generate_report(self) -> ProspectiveReport:
        total = len(self.results)
        passed = sum(1 for r in self.results if r.passed_governance)
        failed = total - passed
        high = sum(1 for r in self.results if r.confidence >= 0.70)
        moderate = sum(1 for r in self.results if 0.50 <= r.confidence < 0.70)
        low = sum(1 for r in self.results if 0.30 <= r.confidence < 0.50)
        speculative = sum(1 for r in self.results if r.confidence < 0.30)
        avg_domains = sum(len(r.evidence_domains_found) for r in self.results) / max(total, 1)

        return ProspectiveReport(
            total_candidates=total,
            governance_passed=passed,
            governance_failed=failed,
            high_confidence=high,
            moderate_confidence=moderate,
            low_confidence=low,
            speculative=speculative,
            average_evidence_domains=avg_domains,
            results=self.results,
            generated_at=datetime.utcnow().isoformat(),
        )


def run_prospective_discovery() -> ProspectiveReport:
    """Entry point — runs all 8 prospective candidate evaluations."""
    harness = ProspectiveDiscoveryHarness()
    return harness.run()


def save_prospective_report(report: ProspectiveReport,
                             output_dir: str = "/data/workspace/Discovery-Engine/benchmarks") -> str:
    os.makedirs(output_dir, exist_ok=True)

    # Main report
    report_path = os.path.join(output_dir, "prospective_hypotheses.json")
    with open(report_path, "w") as f:
        json.dump(report.to_dict(), f, indent=2, default=str)

    # Confidence distribution
    conf_dist = {
        "HIGH": report.high_confidence,
        "MODERATE": report.moderate_confidence,
        "LOW": report.low_confidence,
        "SPECULATIVE": report.speculative,
        "distribution": {
            r.candidate.candidate_id: round(r.confidence, 3)
            for r in report.results
        },
    }
    conf_path = os.path.join(output_dir, "confidence_distribution.json")
    with open(conf_path, "w") as f:
        json.dump(conf_dist, f, indent=2)

    # Evidence diversity
    ev_div = {
        "average_evidence_domains_per_hypothesis": report.average_evidence_domains,
        "hypotheses": [
            {
                "candidate_id": r.candidate.candidate_id,
                "drug": r.candidate.drug_name,
                "indication": r.candidate.proposed_indication,
                "domains_found": r.evidence_domains_found,
                "domain_count": len(r.evidence_domains_found),
            }
            for r in report.results
        ],
    }
    ev_path = os.path.join(output_dir, "evidence_diversity_report.json")
    with open(ev_path, "w") as f:
        json.dump(ev_div, f, indent=2)

    # Contradiction summary
    contra = {
        "total_contradictions": sum(r.contradictions_count for r in report.results),
        "hypotheses": [
            {"candidate_id": r.candidate.candidate_id, "contradictions": r.contradictions_count}
            for r in report.results
        ],
    }
    c_path = os.path.join(output_dir, "contradiction_summary.json")
    with open(c_path, "w") as f:
        json.dump(contra, f, indent=2)

    # Expert review queue (sorted by confidence)
    queue = sorted(
        [r for r in report.results if r.passed_governance],
        key=lambda r: r.confidence, reverse=True,
    )
    queue_data = {
        "queue_size": len(queue),
        "review_order": [
            {
                "priority": i + 1,
                "candidate_id": r.candidate.candidate_id,
                "drug_name": r.candidate.drug_name,
                "proposed_indication": r.candidate.proposed_indication,
                "hypothesis": r.candidate.hypothesis[:200],
                "confidence": round(r.confidence, 3),
                "mechanism_plausibility": r.mechanism_plausibility,
                "safety_score": round(r.safety_score, 3),
                "recommendation": r.recommendation,
            }
            for i, r in enumerate(queue)
        ],
    }
    q_path = os.path.join(output_dir, "expert_review_queue.json")
    with open(q_path, "w") as f:
        json.dump(queue_data, f, indent=2)

    # Validation report
    validation = [
        "# Prospective Discovery Validation Report",
        f"Generated: {report.generated_at}",
        "",
        "## Summary",
        f"- Total candidates evaluated: {report.total_candidates}",
        f"- Governance passed: {report.governance_passed}",
        f"- Governance failed: {report.governance_failed}",
        f"- Average evidence domains: {report.average_evidence_domains:.1f}",
        "",
        "## Confidence Distribution",
        f"- HIGH: {report.high_confidence}",
        f"- MODERATE: {report.moderate_confidence}",
        f"- LOW: {report.low_confidence}",
        f"- SPECULATIVE: {report.speculative}",
        "",
        "## Candidates",
    ]
    for r in report.results:
        icon = "✅" if r.passed_governance else "❌"
        validation.append(f"- {icon} **{r.candidate.drug_name}** → {r.candidate.proposed_indication}")
        validation.append(f"  Confidence: {r.confidence:.3f} | Mechanism: {r.mechanism_plausibility} | Safety: {r.safety_score:.3f}")
        validation.append(f"  Domains: {r.evidence_domains_found} | Contradictions: {r.contradictions_count} | → {r.recommendation}")
        validation.append("")

    validation.extend([
        "## Governance Notes",
        "- All hypotheses are RESEARCH HYPOTHESES ONLY",
        "- Do not imply efficacy or causation",
        "- Require human expert review before any action",
        "- Contradictions documented and preserved",
        "- Evidence provenance maintained throughout pipeline",
    ])

    v_path = os.path.join(output_dir, "validation_report.md")
    with open(v_path, "w") as f:
        f.write("\n".join(validation))

    return report_path

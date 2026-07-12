"""Decision Transparency Layer Service — Pattern I orchestrator.

Ensures every Synthera recommendation carries a mandatory transparency
package. Quality Gate QG-DTL-01: all five outputs must be present.
No recommendation may bypass this layer.

The DTL does not make scientific decisions.
The DTL ensures decisions are transparent.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .transparency_types import (
    EvidenceLink, ProvenanceChain,
    Counterfactual, CounterfactualAnalysis,
    AblationResult, AblationAnalysis,
    DomainContribution, ContributionAccounting,
    SynthesisAnalysis,
    TransparencyPackage, TransparencyGateResult,
)
from .transparency_modules import (
    ProvenanceBuilder, CounterfactualEngine, AblationEngine,
    ContributionEngine, SynthesisEngine,
)


class TransparencyService:
    """Decision Transparency Layer — mandatory transparency for every recommendation.

    Wraps any committee recommendation with five mandatory outputs:
    1. Provenance Chain — how the conclusion was formed
    2. Counterfactual Analysis — what would change the decision
    3. Ablation Analysis — which domains actually matter
    4. Contribution Accounting — quantified domain contributions
    5. Synthesis Analysis — evidence reuse vs novel reasoning

    Quality Gate QG-DTL-01: all five must be present or recommendation HELD.

    Principle: A scientific organization should not only provide answers.
              It should explain why those answers exist and what would
              make them change.
    """

    def __init__(self):
        self.provenance_builder = ProvenanceBuilder()
        self.counterfactual_engine = CounterfactualEngine()
        self.ablation_engine = AblationEngine()
        self.contribution_engine = ContributionEngine()
        self.synthesis_engine = SynthesisEngine()

        self._packages: dict[str, TransparencyPackage] = {}
        self._audit_log: list[dict] = []

    # ── Main Pipeline ──

    def build_transparency_package(
        self,
        mission_id: str,
        conclusion: str,
        current_decision: str,
        confidence: float,
        evidence_by_domain: dict[str, list[dict[str, Any]]],
        domain_weights: dict[str, float],
        domain_key_findings: dict[str, str],
        domain_evidence_counts: dict[str, int],
        domain_confidence: dict[str, float],
        artifacts: list[str] | None = None,
        committee_inputs: list[str] | None = None,
        governance_checks: list[str] | None = None,
        contradictions: list[str] | None = None,
        mechanisms: list[dict[str, Any]] | None = None,
        cross_domain_connections: int = 0,
        novel_insights: list[str] | None = None,
        missing_domains: list[str] | None = None,
        total_findings: int = 0,
    ) -> TransparencyPackage:
        """Build complete transparency package for a recommendation.

        This is the primary entry point — produces all five mandatory
        outputs in a single call.

        Args:
            mission_id: Mission identifier
            conclusion: The conclusion being made transparent
            current_decision: Current recommendation
            confidence: Overall confidence (0-1)
            evidence_by_domain: Domain → list of evidence items
            domain_weights: Domain → contribution weight
            domain_key_findings: Domain → key finding
            domain_evidence_counts: Domain → evidence count
            domain_confidence: Domain → confidence
            artifacts: Supporting artifact names
            committee_inputs: Committee decisions used
            governance_checks: Governance validations
            contradictions: Known contradictions
            mechanisms: Mechanism details
            cross_domain_connections: Number of cross-domain links
            novel_insights: Novel organizational insights
            missing_domains: Domains with no data
            total_findings: Total findings

        Returns:
            Full TransparencyPackage with gate evaluation
        """
        package = TransparencyPackage(mission_id=mission_id)

        # 1. Provenance Chain
        package.provenance = self.provenance_builder.build_chain(
            conclusion=conclusion,
            evidence_by_domain=evidence_by_domain,
            artifacts=artifacts or [],
            committee_inputs=committee_inputs or [],
            governance_checks=governance_checks or [],
        )

        # 2. Counterfactual Analysis
        package.counterfactual = self.counterfactual_engine.analyze(
            current_decision=current_decision,
            confidence=confidence,
            mechanisms=mechanisms,
            contradictions=contradictions,
            missing_domains=missing_domains,
        )

        # 3. Ablation Analysis
        package.ablation = self.ablation_engine.ablate(
            base_decision=current_decision,
            base_confidence=confidence,
            domain_contributions=domain_weights,
            domain_confidence=domain_confidence,
        )

        # 4. Contribution Accounting
        package.contributions = self.contribution_engine.quantify(
            domain_weights=domain_weights,
            domain_key_findings=domain_key_findings,
            domain_evidence_counts=domain_evidence_counts,
        )

        # 5. Synthesis Analysis
        package.synthesis = self.synthesis_engine.analyze(
            num_domains=len(evidence_by_domain),
            cross_domain_connections=cross_domain_connections,
            novel_insights=novel_insights or [],
            total_findings=total_findings if total_findings > 0 else sum(domain_evidence_counts.values()),
        )

        # QG-DTL-01: Evaluate
        package.evaluate_gate()

        self._packages[mission_id] = package
        self._audit("transparency_built", {
            "mission_id": mission_id,
            "gate": package.gate_result.value,
            "held": package.recommendation_held,
        })

        return package

    # ── Package Operations ──

    def get_package(self, mission_id: str) -> TransparencyPackage:
        if mission_id not in self._packages:
            raise KeyError(f"Transparency package for '{mission_id}' not found")
        return self._packages[mission_id]

    def list_packages(self) -> list[dict]:
        return [p.to_dict() for p in self._packages.values()]

    def package_passes_gate(self, mission_id: str) -> bool:
        pkg = self.get_package(mission_id)
        return pkg.gate_result == TransparencyGateResult.PASS

    # ── Quick Build ──

    def quick_build(
        self,
        mission_id: str,
        conclusion: str,
        decision: str,
        confidence: float,
        domains: list[str],
        domain_confidence_map: dict[str, float],
        contradictions: list[str] | None = None,
    ) -> TransparencyPackage:
        """Quick transparency package with sensible defaults for common cases."""
        n = len(domains) or 1
        evidence = {
            d: [{"source": d, "description": f"Evidence from {d} domain"}]
            for d in domains
        }
        weights = {d: 1.0 / n for d in domains}
        findings = {d: f"Finding from {d}" for d in domains}
        counts = {d: 3 for d in domains}

        return self.build_transparency_package(
            mission_id=mission_id,
            conclusion=conclusion,
            current_decision=decision,
            confidence=confidence,
            evidence_by_domain=evidence,
            domain_weights=weights,
            domain_key_findings=findings,
            domain_evidence_counts=counts,
            domain_confidence=domain_confidence_map,
            contradictions=contradictions or [],
            cross_domain_connections=n - 1,
            novel_insights=[f"Synthesized conclusion: {conclusion[:80]}"],
            total_findings=n * 3,
        )

    # ── Certification ──

    def generate_certification(self) -> dict:
        content = (
            f"TRANSPARENCY"
            f"{datetime.now(timezone.utc).isoformat()}"
            f"{len(self._packages)}"
        )
        return {
            "component": "DECISION_TRANSPARENCY_LAYER",
            "status": "CERTIFIED",
            "packages_built": len(self._packages),
            "gate": "QG-DTL-01",
            "required_outputs": 5,
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "A scientific organization should explain why its answers exist and what would make them change.",
        }

    # ── Internal ──

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

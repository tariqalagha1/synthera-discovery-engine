"""Decision Transparency Layer (DTL).

Ensures every Synthera recommendation carries a mandatory
transparency package with five outputs:
1. Provenance Chain
2. Counterfactual Analysis
3. Ablation Analysis
4. Contribution Accounting
5. Synthesis Analysis

Quality Gate QG-DTL-01: all five must be present or recommendation HELD.

No architecture redesign. No schema modifications. No control plane changes.

Principle: A scientific organization should explain why its answers exist
          and what would make them change.
"""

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
from .transparency_service import TransparencyService

__all__ = [
    # Types
    "EvidenceLink", "ProvenanceChain",
    "Counterfactual", "CounterfactualAnalysis",
    "AblationResult", "AblationAnalysis",
    "DomainContribution", "ContributionAccounting",
    "SynthesisAnalysis",
    "TransparencyPackage", "TransparencyGateResult",
    # Modules
    "ProvenanceBuilder", "CounterfactualEngine", "AblationEngine",
    "ContributionEngine", "SynthesisEngine",
    # Service
    "TransparencyService",
]

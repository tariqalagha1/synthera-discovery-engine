"""Data Plane — Scientific engine adapters and processing nodes.

Per 18_ENGINE_ADAPTER_SPEC.md: engines perform scientific work only.
Adapters normalize input/output. No routing, retry, loop, or escalation.
"""
from __future__ import annotations
import hashlib
import json
from datetime import datetime
from typing import Any
from dataclasses import dataclass

from synthera.state.schema import WorkflowState, FailureClass


# ── Adapter Base (18A) ──

@dataclass
class AdapterResult:
    success: bool
    data: dict[str, Any] | None = None
    failure_class: FailureClass | None = None
    error_message: str = ""
    confidence: float = 0.0
    engine_version: str = "1.0.0"
    adapter_version: str = "1.0.0"


class EngineAdapter:
    """Base adapter per 18A — 18_ENGINE_ADAPTER_SPEC.md."""
    engine_name: str = "base"

    def execute(self, state: WorkflowState) -> AdapterResult:
        raise NotImplementedError

    def input_hash(self, data: dict) -> str:
        canonical = json.dumps(data, sort_keys=True, default=str)
        return hashlib.sha256(canonical.encode()).hexdigest()

    def output_hash(self, data: dict) -> str:
        return self.input_hash(data)


# ── Intake Node ──

def intake_node(state: WorkflowState, drug_name: str, disease_name: str,
                rationale: str, source: str = "manual", owner: str = "researcher") -> WorkflowState:
    """INTAKE: create hypothesis record, validate minimum input (QG-01)."""
    sci = state.scientific_state
    sci.input_context = {
        "drug_name": drug_name,
        "disease_name": disease_name,
        "rationale": rationale,
        "source": source,
        "owner": owner,
    }
    state.control_state.stage = __import__("synthera.state.schema", fromlist=["LifecycleStage"]).LifecycleStage.INTAKE
    return state


# ── Normalization Node ──

def normalization_node(state: WorkflowState) -> WorkflowState:
    """NORMALIZATION: normalize disease and drug identifiers (QG-02)."""
    sci = state.scientific_state
    ctx = sci.input_context
    drug_name = ctx.get("drug_name", "")
    disease_name = ctx.get("disease_name", "")

    sci.normalized_entities = {
        "drug_id": f"DRUG:{drug_name.upper().replace(' ', '_')}",
        "drug_name": drug_name,
        "disease_id": f"DISEASE:{disease_name.upper().replace(' ', '_')}",
        "disease_name": disease_name,
        "ontology_ids": [f"MONDO:{hash(disease_name) % 10000000:07d}"],
        "normalized_at": datetime.utcnow().isoformat(),
    }
    return state


# ── TDC Adapter Stub ──

class TDCAdapter(EngineAdapter):
    """TDC (Therapeutics Data Commons) adapter stub — VS-0001 simulation."""
    engine_name = "TDC"

    def execute(self, state: WorkflowState) -> AdapterResult:
        drug_id = state.scientific_state.normalized_entities.get("drug_id", "UNKNOWN")
        disease_id = state.scientific_state.normalized_entities.get("disease_id", "UNKNOWN")

        # Simulate candidate generation
        candidates = [{
            "candidate_id": f"CAND-{hash(drug_id + disease_id) % 10000:04d}",
            "drug_id": drug_id,
            "disease_id": disease_id,
            "hypothesis_type": "drug_repurposing",
            "proposed_mechanism": "Simulated TDC candidate: molecular docking score 0.78",
            "confidence": 0.78,
            "generated_at": datetime.utcnow().isoformat(),
        }]
        state.scientific_state.candidate_pool = candidates
        return AdapterResult(success=True, data={"candidates": candidates}, confidence=0.78)


# ── TxGNN Adapter Stub ──

class TxGNNAdapter(EngineAdapter):
    """TxGNN Graph Reasoner adapter stub — VS-0001 simulation."""
    engine_name = "TxGNN"

    def execute(self, state: WorkflowState) -> AdapterResult:
        candidates = state.scientific_state.candidate_pool
        drug_id = state.scientific_state.normalized_entities.get("drug_id", "UNKNOWN")
        disease_id = state.scientific_state.normalized_entities.get("disease_id", "UNKNOWN")

        predictions = [{
            "drug_id": drug_id,
            "disease_id": disease_id,
            "prediction_score": 0.82,
            "indication_probability": 0.76,
            "contraindication_probability": 0.05,
            "pathway": "Simulated TxGNN: graph traversal complete",
            "explanation": "Drug-disease association via shared target pathway",
            "confidence": 0.82,
        }]
        state.scientific_state.graph_predictions = predictions
        return AdapterResult(success=True, data={"predictions": predictions}, confidence=0.82)


# ── DeepChem Adapter Stub ──

class DeepChemAdapter(EngineAdapter):
    """DeepChem Molecular Safety adapter stub — VS-0001 simulation."""
    engine_name = "DeepChem"

    def execute(self, state: WorkflowState) -> AdapterResult:
        drug_id = state.scientific_state.normalized_entities.get("drug_id", "UNKNOWN")

        safety = [{
            "drug_id": drug_id,
            "admet": {
                "absorption": "high",
                "distribution": "moderate",
                "metabolism": "CYP3A4 substrate",
                "excretion": "renal",
                "toxicity": "low",
            },
            "toxicity_flags": [],
            "safety_score": 0.85,
            "risk_assessment": "No significant toxicity alerts",
            "confidence": 0.85,
        }]
        state.scientific_state.molecular_safety_profiles = safety

        # Simulated mechanism dossier
        state.scientific_state.mechanism_dossiers = [{
            "mechanism_id": f"MECH-{hash(drug_id) % 10000:04d}",
            "targets": [f"TARGET-{drug_id}"],
            "pathways": ["Simulated pathway"],
            "confidence": 0.72,
        }]

        return AdapterResult(success=True, data={"safety": safety}, confidence=0.85)


# ── Aggregation Node ──

def aggregation_node(state: WorkflowState) -> WorkflowState:
    """RANKING: aggregate evidence and rank candidates."""
    candidates = state.scientific_state.candidate_pool
    predictions = state.scientific_state.graph_predictions
    safety = state.scientific_state.molecular_safety_profiles

    ranking = []
    for i, cand in enumerate(candidates):
        pred_score = predictions[i]["prediction_score"] if i < len(predictions) else 0.5
        safety_score = safety[i]["safety_score"] if i < len(safety) else 0.5
        overall = (cand.get("confidence", 0.5) * 0.3 + pred_score * 0.4 + safety_score * 0.3)

        ranking.append({
            "rank": i + 1,
            "candidate_id": cand.get("candidate_id", ""),
            "drug_id": cand.get("drug_id", ""),
            "disease_id": cand.get("disease_id", ""),
            "overall_score": round(overall, 3),
            "components": {
                "tdc_confidence": cand.get("confidence", 0.5),
                "txgnn_prediction": pred_score,
                "deepchem_safety": safety_score,
            },
            "uncertainty": "Simulated ranking — VS-0001",
        })

    state.scientific_state.rankings = sorted(ranking, key=lambda r: r["overall_score"], reverse=True)
    return state

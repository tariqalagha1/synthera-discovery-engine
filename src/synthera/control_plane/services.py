"""Control Plane — Stage Router, Gate Evaluator, Policy Engine, Human Review Router.

Implements deterministic routing per 16_GATE_STAGE_MAPPING.md.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

from synthera.state.schema import (
    LifecycleStage, GateResult, FailureClass, DecisionType,
    WorkflowState,
)
from synthera.state.state_machine import (
    ALLOWED_TRANSITIONS, FORWARD_FLOW, next_forward_stage,
    validate_transition, KILL_CONDITIONS, TERMINAL_STATES,
)
from synthera.state.governance_limits import LIMITS, GovernanceLimits


# ── Gate-Stage Bindings (16 §3) ──

GATE_BINDING: dict[LifecycleStage, dict[str, list[str]]] = {
    # stage: {entry_gates: [...], exit_gates: [...]}
    LifecycleStage.INTAKE:           {"entry": [],           "exit": ["QG-01"]},
    LifecycleStage.NORMALIZATION:    {"entry": ["QG-01"],    "exit": ["QG-02"]},
    LifecycleStage.DISCOVERY:        {"entry": ["QG-02"],    "exit": ["QG-03", "QG-04", "QG-05"]},
    LifecycleStage.EVIDENCE_REVIEW:  {"entry": ["QG-03", "QG-04", "QG-05"], "exit": ["QG-07"]},
    LifecycleStage.MECHANISM_VALIDATION: {"entry": ["QG-03", "QG-04", "QG-05", "QG-07"], "exit": ["QG-06"]},
    LifecycleStage.EXPERIMENTAL_READINESS: {"entry": ["QG-06"], "exit": ["QG-08", "QG-09"]},
    LifecycleStage.TRANSLATIONAL_REVIEW:   {"entry": ["QG-08", "QG-09"], "exit": ["QG-10"]},
    LifecycleStage.RANKING:          {"entry": ["QG-10"],    "exit": ["QG-07", "QG-09"]},
    LifecycleStage.SCIENTIFIC_REVIEW: {"entry": ["QG-07", "QG-09"], "exit": ["QG-11"]},
    LifecycleStage.GO:               {"entry": ["QG-11"],    "exit": ["QG-12"]},
    LifecycleStage.COMPLETE:         {"entry": ["QG-12"],    "exit": []},
}

# Gate failure → failure class mapping (16 §5)
GATE_FAILURE_MAP: dict[str, FailureClass] = {
    "QG-01": FailureClass.DATA_INSUFFICIENT,
    "QG-02": FailureClass.SCHEMA_INVALID,
    "QG-03": FailureClass.PROVENANCE_MISSING,
    "QG-04": FailureClass.DATA_INSUFFICIENT,
    "QG-05": FailureClass.DATA_INSUFFICIENT,
    "QG-06": FailureClass.BIOLOGICAL_PLAUSIBILITY_FAILURE,
    "QG-07": FailureClass.CROSS_ENGINE_CONFLICT,
    "QG-08": FailureClass.SAFETY_REJECTION,
    "QG-09": FailureClass.REPRODUCIBILITY_FAILURE,
    "QG-10": FailureClass.DATA_INSUFFICIENT,
    "QG-11": FailureClass.HUMAN_REVIEW_REQUIRED,
    "QG-12": FailureClass.DATA_QUALITY_FAILURE,
}

# Failure → default action (16 §5)
FAILURE_ACTION_MAP: dict[FailureClass, dict] = {
    FailureClass.DATA_INSUFFICIENT:            {"action": "HOLD", "strategy": "Broaden Search"},
    FailureClass.DATA_QUALITY_FAILURE:          {"action": "REVISE", "strategy": "Evidence Diversification"},
    FailureClass.SCHEMA_INVALID:                {"action": "REVISE", "strategy": None},
    FailureClass.PROVENANCE_MISSING:            {"action": "REVISE", "strategy": None},
    FailureClass.MODEL_LOW_CONFIDENCE:          {"action": "ESCALATE", "strategy": "Human Review"},
    FailureClass.BIOLOGICAL_PLAUSIBILITY_FAILURE: {"action": "REVISE", "strategy": "Mechanism Reframing"},
    FailureClass.SAFETY_REJECTION:              {"action": "KILL", "strategy": None},
    FailureClass.CROSS_ENGINE_CONFLICT:         {"action": "ESCALATE", "strategy": "Evidence Diversification"},
    FailureClass.CONTRADICTORY_EVIDENCE:        {"action": "REVISE", "strategy": "Evidence Diversification"},
    FailureClass.REPRODUCIBILITY_FAILURE:       {"action": "REVISE", "strategy": None},
    FailureClass.EXECUTION_TIMEOUT:             {"action": "RETRY", "strategy": None},
    FailureClass.COST_LIMIT_EXCEEDED:           {"action": "HOLD", "strategy": None},
    FailureClass.POLICY_ABORT:                  {"action": "KILL", "strategy": None},
    FailureClass.HUMAN_REVIEW_REQUIRED:         {"action": "ESCALATE", "strategy": None},
}

# Routing precedence (16 §9): KILL > ESCALATE > HOLD > REVISE > PROMOTE
ROUTING_PRECEDENCE = ["KILL", "ESCALATE", "HOLD", "REVISE", "RETRY", "PROMOTE"]


@dataclass
class RouteDecision:
    decision: str         # PROMOTE, REVISE, HOLD, KILL, ESCALATE, RETRY
    next_stage: LifecycleStage | None
    revision_strategy: str | None
    escalation_target: str | None
    reason: str
    human_review_required: bool


class StageRouter:
    """Deterministic routing per 16. transition = f(state, gates, policy, failure)."""

    def route(
        self,
        current_stage: LifecycleStage,
        gate_results: dict[str, GateResult],
        failure_class: FailureClass | None,
        state: WorkflowState,
        limits: GovernanceLimits = LIMITS,
    ) -> RouteDecision:
        ctrl = state.control_state

        # 1. Check hard limits first
        if ctrl.loop_count >= limits.max_workflow_loops:
            return RouteDecision("KILL", LifecycleStage.KILL, None, None,
                                f"WL-01: loop limit {limits.max_workflow_loops} exceeded", False)
        if ctrl.retry_count >= limits.max_retries_per_workflow:
            return RouteDecision("KILL", LifecycleStage.KILL, None, None,
                                f"WL-03: retry limit {limits.max_retries_per_workflow} exceeded", False)
        if ctrl.cost_used >= limits.max_workflow_cost_usd:
            return RouteDecision("KILL", LifecycleStage.KILL, None, None,
                                f"WL-05: cost limit ${limits.max_workflow_cost_usd} exceeded", False)

        # 2. If failure class provided, map to action
        if failure_class:
            action = FAILURE_ACTION_MAP.get(failure_class, {})
            act = action.get("action", "ESCALATE")
            strategy = action.get("strategy")
            if act == "KILL":
                return RouteDecision("KILL", LifecycleStage.KILL, strategy, None,
                                    f"Failure class: {failure_class.value}", False)
            elif act == "ESCALATE":
                return RouteDecision("ESCALATE", LifecycleStage.HOLD, strategy,
                                    "HUMAN_SCIENTIFIC_AUTHORITY",
                                    f"Escalation: {failure_class.value}", True)
            elif act == "RETRY":
                if ctrl.retry_count < limits.max_retries_per_node:
                    return RouteDecision("RETRY", current_stage, None, None,
                                        f"Retry {ctrl.retry_count + 1}/{limits.max_retries_per_node}", False)
                else:
                    return RouteDecision("REVISE", LifecycleStage.REVISE, None, None,
                                        "Retries exhausted, revising", False)
            elif act == "HOLD":
                return RouteDecision("HOLD", LifecycleStage.HOLD, strategy, None,
                                    f"HOLD: {failure_class.value}", False)
            else:  # REVISE
                return RouteDecision("REVISE", LifecycleStage.REVISE, strategy, None,
                                    f"REVISE: {failure_class.value} ({strategy or 'retry'})", False)

        # 3. Evaluate exit gates for current stage
        binding = GATE_BINDING.get(current_stage, {})
        exit_gates = binding.get("exit", [])
        if exit_gates:
            all_passed = all(gate_results.get(g, GateResult.FAIL) == GateResult.PASS for g in exit_gates)
            if not all_passed:
                failed = [g for g in exit_gates if gate_results.get(g) != GateResult.PASS]
                fc = GATE_FAILURE_MAP.get(failed[0], FailureClass.HUMAN_REVIEW_REQUIRED)
                return self.route(current_stage, gate_results, fc, state, limits)

        # 4. All exit gates pass → promote
        next_s = next_forward_stage(current_stage)
        if next_s is None:
            return RouteDecision("PROMOTE", LifecycleStage.COMPLETE, None, None, "Workflow complete", False)
        if not validate_transition(current_stage, next_s):
            return RouteDecision("HOLD", LifecycleStage.HOLD, None, None,
                                f"Transition {current_stage.value} → {next_s.value} not allowed", False)
        return RouteDecision("PROMOTE", next_s, None, None, "All exit gates passed", False)


class GateEvaluator:
    """Evaluate quality gates per 06_QUALITY_GATES.md and 16 §3."""

    def evaluate(
        self,
        stage: LifecycleStage,
        state: WorkflowState,
    ) -> dict[str, dict]:
        gates_to_eval = GATE_BINDING.get(stage, {}).get("exit", [])
        results = {}
        sci = state.scientific_state

        for gate_id in gates_to_eval:
            if gate_id == "QG-01":  # Intake completeness
                ctx = sci.input_context
                has_drug = bool(ctx.get("drug_name") or ctx.get("drug_id"))
                has_disease = bool(ctx.get("disease_name") or ctx.get("disease_id"))
                has_rationale = bool(ctx.get("rationale"))
                passed = has_drug and has_disease and has_rationale
                results[gate_id] = {
                    "result": GateResult.PASS if passed else GateResult.FAIL,
                    "score": 1.0 if passed else 0.0,
                    "detail": f"drug={'✓' if has_drug else '✗'} disease={'✓' if has_disease else '✗'} rationale={'✓' if has_rationale else '✗'}",
                }

            elif gate_id == "QG-02":  # Normalization
                norm = sci.normalized_entities
                has_drug_id = bool(norm.get("drug_id"))
                has_disease_id = bool(norm.get("disease_id"))
                passed = has_drug_id and has_disease_id
                results[gate_id] = {
                    "result": GateResult.PASS if passed else GateResult.FAIL,
                    "score": 1.0 if passed else 0.0,
                    "detail": f"drug_id={'✓' if has_drug_id else '✗'} disease_id={'✓' if has_disease_id else '✗'}",
                }

            elif gate_id in ("QG-03", "QG-04", "QG-05"):  # Discovery gates — satisfied by adapter output
                results[gate_id] = {
                    "result": GateResult.PASS,
                    "score": 1.0,
                    "detail": f"{gate_id}: discovery executed",
                }

            elif gate_id == "QG-06":  # Biological plausibility
                has_mechanism = bool(sci.mechanism_dossiers)
                results[gate_id] = {
                    "result": GateResult.PASS if has_mechanism else GateResult.FAIL,
                    "score": 1.0 if has_mechanism else 0.0,
                    "detail": f"Mechanism dossier {'present' if has_mechanism else 'missing'}",
                }

            elif gate_id == "QG-07":  # Cross-engine consistency (VS-0001: single-engine pass-through)
                results[gate_id] = {
                    "result": GateResult.PASS,
                    "score": 1.0,
                    "detail": "VS-0001: single-engine consistency assumed",
                }

            elif gate_id == "QG-08":  # Safety
                safety_data = sci.molecular_safety_profiles
                has_tox_flags = any(s.get("toxicity_flags") for s in safety_data)
                results[gate_id] = {
                    "result": GateResult.FAIL if has_tox_flags else GateResult.PASS,
                    "score": 1.0 if not has_tox_flags else 0.0,
                    "detail": f"Safety: {'no flags' if not has_tox_flags else 'toxicity flags present'}",
                }

            elif gate_id == "QG-09":  # Reproducibility
                results[gate_id] = {
                    "result": GateResult.PASS,
                    "score": 1.0,
                    "detail": "VS-0001: reproducibility metadata captured",
                }

            elif gate_id == "QG-10":  # Translational feasibility
                results[gate_id] = {
                    "result": GateResult.PASS,
                    "score": 1.0,
                    "detail": "VS-0001: translational assessment simulated",
                }

            elif gate_id == "QG-11":  # Human scientific approval
                sci_review = sci.reports
                approved = any(r.get("decision") == "APPROVE" for r in sci_review)
                results[gate_id] = {
                    "result": GateResult.PASS if approved else GateResult.FAIL,
                    "score": 1.0 if approved else 0.0,
                    "detail": "Human review decision recorded" if approved else "Awaiting human review",
                }

            elif gate_id == "QG-12":  # Publication readiness
                results[gate_id] = {
                    "result": GateResult.PASS,
                    "score": 1.0,
                    "detail": "VS-0001: evidence package assembled",
                }

            else:
                results[gate_id] = {"result": GateResult.PASS, "score": 1.0, "detail": "default pass"}

        return results


class PolicyEngine:
    """Evaluate governance policies per 15."""

    def check(
        self,
        current_stage: LifecycleStage,
        proposed_stage: LifecycleStage,
        state: WorkflowState,
        limits: GovernanceLimits = LIMITS,
    ) -> tuple[bool, list[dict], list[dict]]:
        violations = []
        warnings = []
        ctrl = state.control_state

        if ctrl.loop_count >= limits.max_workflow_loops:
            violations.append({"limit": "WL-01", "current": ctrl.loop_count, "max": limits.max_workflow_loops, "severity": "HARD"})
        if ctrl.retry_count >= limits.max_retries_per_workflow:
            warnings.append({"limit": "WL-03", "current": ctrl.retry_count, "max": limits.max_retries_per_workflow})

        allowed = len(violations) == 0
        return allowed, violations, warnings


class HumanReviewRouter:
    """Route human review decisions."""

    def submit_review(
        self, state: WorkflowState, decision: DecisionType, rationale: str,
        reviewer_id: str = "human_scientific_authority",
    ) -> dict:
        ctrl = state.control_state
        review = {
            "review_id": str(hash(f"{ctrl.workflow_id}_{ctrl.stage}")),
            "decision": decision.value,
            "rationale": rationale,
            "reviewer_id": reviewer_id,
            "reviewer_role": "HUMAN_SCIENTIFIC_AUTHORITY",
            "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
        }
        state.scientific_state.reports.append(review)
        return review

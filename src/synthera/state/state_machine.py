"""State Machine — deterministic transitions per 05_WORKFLOW_STATE_MACHINE.md."""
from synthera.state.schema import LifecycleStage, DecisionType

# Allowed transitions (05 §"Allowed Transitions")
ALLOWED_TRANSITIONS: dict[LifecycleStage, list[LifecycleStage]] = {
    LifecycleStage.INTAKE: [LifecycleStage.NORMALIZATION],
    LifecycleStage.NORMALIZATION: [LifecycleStage.DISCOVERY],
    LifecycleStage.DISCOVERY: [LifecycleStage.EVIDENCE_REVIEW],
    LifecycleStage.EVIDENCE_REVIEW: [
        LifecycleStage.MECHANISM_VALIDATION,
        LifecycleStage.REVISE,
        LifecycleStage.HOLD,
    ],
    LifecycleStage.MECHANISM_VALIDATION: [
        LifecycleStage.EXPERIMENTAL_READINESS,
        LifecycleStage.REVISE,
        LifecycleStage.HOLD,
        LifecycleStage.KILL,
    ],
    LifecycleStage.EXPERIMENTAL_READINESS: [
        LifecycleStage.TRANSLATIONAL_REVIEW,
        LifecycleStage.REVISE,
        LifecycleStage.KILL,
    ],
    LifecycleStage.TRANSLATIONAL_REVIEW: [
        LifecycleStage.RANKING,
        LifecycleStage.REVISE,
        LifecycleStage.HOLD,
        LifecycleStage.KILL,
    ],
    LifecycleStage.RANKING: [LifecycleStage.SCIENTIFIC_REVIEW],
    LifecycleStage.SCIENTIFIC_REVIEW: [
        LifecycleStage.GO,
        LifecycleStage.REVISE,
        LifecycleStage.HOLD,
        LifecycleStage.KILL,
    ],
    LifecycleStage.GO: [LifecycleStage.COMPLETE],
    LifecycleStage.REVISE: [
        LifecycleStage.NORMALIZATION,
        LifecycleStage.DISCOVERY,
        LifecycleStage.EVIDENCE_REVIEW,
        LifecycleStage.MECHANISM_VALIDATION,
        LifecycleStage.EXPERIMENTAL_READINESS,
        LifecycleStage.TRANSLATIONAL_REVIEW,
        LifecycleStage.RANKING,
        LifecycleStage.SCIENTIFIC_REVIEW,
    ],
    LifecycleStage.HOLD: [
        LifecycleStage.NORMALIZATION,
        LifecycleStage.DISCOVERY,
        LifecycleStage.EVIDENCE_REVIEW,
        LifecycleStage.MECHANISM_VALIDATION,
        LifecycleStage.EXPERIMENTAL_READINESS,
        LifecycleStage.TRANSLATIONAL_REVIEW,
        LifecycleStage.RANKING,
        LifecycleStage.SCIENTIFIC_REVIEW,
    ],
    LifecycleStage.KILL: [],  # terminal
    LifecycleStage.COMPLETE: [LifecycleStage.POST_MARKET_MONITORING],
    LifecycleStage.POST_MARKET_MONITORING: [LifecycleStage.INTAKE],
}

# Normal forward flow
FORWARD_FLOW: list[LifecycleStage] = [
    LifecycleStage.INTAKE,
    LifecycleStage.NORMALIZATION,
    LifecycleStage.DISCOVERY,
    LifecycleStage.EVIDENCE_REVIEW,
    LifecycleStage.MECHANISM_VALIDATION,
    LifecycleStage.EXPERIMENTAL_READINESS,
    LifecycleStage.TRANSLATIONAL_REVIEW,
    LifecycleStage.RANKING,
    LifecycleStage.SCIENTIFIC_REVIEW,
    LifecycleStage.GO,
    LifecycleStage.COMPLETE,
]

# Terminal states
TERMINAL_STATES: set[LifecycleStage] = {
    LifecycleStage.KILL,
    LifecycleStage.COMPLETE,
}

# Stages that can REVISE
REVISABLE_STAGES: set[LifecycleStage] = {
    LifecycleStage.NORMALIZATION,
    LifecycleStage.DISCOVERY,
    LifecycleStage.EVIDENCE_REVIEW,
    LifecycleStage.MECHANISM_VALIDATION,
    LifecycleStage.EXPERIMENTAL_READINESS,
    LifecycleStage.TRANSLATIONAL_REVIEW,
    LifecycleStage.RANKING,
    LifecycleStage.SCIENTIFIC_REVIEW,
}

# Kill conditions (05 §"Kill Conditions")
KILL_CONDITIONS = [
    "unacceptable_safety",
    "no_plausible_exposure",
    "irreproducible_signal",
    "strong_contradictory_evidence",
    "no_meaningful_unmet_need",
    "policy_violation",
    "cost_exceeds_value",
    "repeated_revision_without_information_gain",
]


def validate_transition(current: LifecycleStage, proposed: LifecycleStage) -> bool:
    """Check if a transition is allowed per 05."""
    return proposed in ALLOWED_TRANSITIONS.get(current, [])


def next_forward_stage(current: LifecycleStage) -> LifecycleStage | None:
    """Get the next stage in the normal forward flow."""
    try:
        idx = FORWARD_FLOW.index(current)
        if idx + 1 < len(FORWARD_FLOW):
            return FORWARD_FLOW[idx + 1]
    except ValueError:
        pass
    return None


def is_terminal(stage: LifecycleStage) -> bool:
    return stage in TERMINAL_STATES

"""Synthera Multi-Agent Orchestration Engine — MISSION-M5.

The execution nervous system. Transforms mission manifests into
coordinated execution across a distributed specialist workforce.

Plugin-based specialists, contract-based communication,
versioned interfaces, event-driven coordination.

Principle: The orchestrator coordinates work — it does not perform work.
"""

from .orchestration_types import (
    PackageState, MissionExecutionState, FailureClass, EscalationLevel,
    ArtifactRef, ArtifactBus,
    SpecialistCapability, SpecialistPlugin,
    PackageExecutionRecord, MissionExecutionRecord,
    ExecutionCheckpoint,
    OrchestrationEventType, OrchestrationEvent,
    SchedulerStrategy, ExecutionObserver,
)
from .specialist_registry import SpecialistRegistry
from .scheduler import WaveScheduler
from .executor import WaveExecutor
from .artifact_router import ArtifactRouter
from .execution_support import (
    StateTracker, RetryManager, FailureIsolator,
    CheckpointManager, ProgressReporter, EscalationTrigger,
)
from .orchestration_engine import OrchestrationEngine

__all__ = [
    # Types
    "PackageState", "MissionExecutionState", "FailureClass", "EscalationLevel",
    "ArtifactRef", "ArtifactBus",
    "SpecialistCapability", "SpecialistPlugin",
    "PackageExecutionRecord", "MissionExecutionRecord",
    "ExecutionCheckpoint",
    "OrchestrationEventType", "OrchestrationEvent",
    "SchedulerStrategy", "ExecutionObserver",
    # Components
    "SpecialistRegistry",
    "WaveScheduler",
    "WaveExecutor",
    "ArtifactRouter",
    "StateTracker", "RetryManager", "FailureIsolator",
    "CheckpointManager", "ProgressReporter", "EscalationTrigger",
    # Engine
    "OrchestrationEngine",
]

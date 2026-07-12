"""Synthera Mission Intake and Planning Engine.

The organizational front door — transforms scientific questions into
governed, executable mission manifests suitable for direct execution
by the Hermes orchestration layer.

All Pattern I: no control plane changes, no schema modifications,
no governance modifications.

Principle: The planner creates work — it does not perform work.
"""

from .planning_types import (
    MissionClass, MissionPriority, MissionStatus,
    SpecialistDomain, ExecutionMode, CommitteeType, RiskSeverity,
    WorkPackage, InputContract, OutputContract,
    DependencyEdge, DependencyGraph,
    Risk, RiskRegister,
    ResourceEstimate, ExecutionPlan,
    MissionManifest,
)
from .mission_classifier import MissionClassifier
from .scope_definer import ScopeDefiner
from .specialist_selector import SpecialistSelector
from .work_package_generator import WorkPackageGenerator
from .dependency_discoverer import DependencyDiscoverer
from .risk_identifier import RiskIdentifier
from .resource_estimator import ResourceEstimator
from .execution_strategist import ExecutionStrategist
from .planning_service import PlanningService

__all__ = [
    # Types
    "MissionClass", "MissionPriority", "MissionStatus",
    "SpecialistDomain", "ExecutionMode", "CommitteeType", "RiskSeverity",
    "WorkPackage", "InputContract", "OutputContract",
    "DependencyEdge", "DependencyGraph",
    "Risk", "RiskRegister",
    "ResourceEstimate", "ExecutionPlan",
    "MissionManifest",
    # Engines
    "MissionClassifier",
    "ScopeDefiner",
    "SpecialistSelector",
    "WorkPackageGenerator",
    "DependencyDiscoverer",
    "RiskIdentifier",
    "ResourceEstimator",
    "ExecutionStrategist",
    # Service
    "PlanningService",
]

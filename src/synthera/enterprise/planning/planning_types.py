"""Planning Types — mission manifest, work packages, dependency graphs, specialists.

Domain model for the Synthera Mission Intake and Planning Engine.
Transforms scientific questions into governed, executable mission manifests.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


# ── Mission Classification ──

class MissionClass(str, Enum):
    DRUG_REPURPOSING = "DRUG_REPURPOSING"
    MECHANISM_DISCOVERY = "MECHANISM_DISCOVERY"
    PORTFOLIO_PRIORITIZATION = "PORTFOLIO_PRIORITIZATION"
    EVIDENCE_SYNTHESIS = "EVIDENCE_SYNTHESIS"
    REGULATORY_STRATEGY = "REGULATORY_STRATEGY"
    COMPETITIVE_INTELLIGENCE = "COMPETITIVE_INTELLIGENCE"
    TARGET_IDENTIFICATION = "TARGET_IDENTIFICATION"
    BIOMARKER_DISCOVERY = "BIOMARKER_DISCOVERY"
    SAFETY_ASSESSMENT = "SAFETY_ASSESSMENT"
    CUSTOM_INVESTIGATION = "CUSTOM_INVESTIGATION"


class MissionPriority(str, Enum):
    P0_CRITICAL = "P0_CRITICAL"
    P1_HIGH = "P1_HIGH"
    P2_MEDIUM = "P2_MEDIUM"
    P3_LOW = "P3_LOW"


class MissionStatus(str, Enum):
    DRAFT = "DRAFT"
    PLANNED = "PLANNED"
    APPROVED = "APPROVED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


# ── Specialist Domains ──

class SpecialistDomain(str, Enum):
    LITERATURE = "LITERATURE"
    ETHNOMEDICINE = "ETHNOMEDICINE"
    REAL_WORLD_EVIDENCE = "REAL_WORLD_EVIDENCE"
    SERENDIPITY = "SERENDIPITY"
    MECHANISM = "MECHANISM"
    OMICS = "OMICS"
    TRANSLATIONAL = "TRANSLATIONAL"
    PORTFOLIO = "PORTFOLIO"
    REGULATORY = "REGULATORY"
    POST_MARKET = "POST_MARKET"
    MOLECULAR_DOCKING = "MOLECULAR_DOCKING"
    GRAPH_PREDICTION = "GRAPH_PREDICTION"
    DEEP_LEARNING = "DEEP_LEARNING"
    COMMITTEE_REVIEW = "COMMITTEE_REVIEW"
    AUDIT = "AUDIT"


class ExecutionMode(str, Enum):
    SEQUENTIAL = "SEQUENTIAL"
    PARALLEL = "PARALLEL"
    CONDITIONAL = "CONDITIONAL"


class CommitteeType(str, Enum):
    SCIENTIFIC_REVIEW = "SCIENTIFIC_REVIEW"
    REGULATORY_REVIEW = "REGULATORY_REVIEW"
    PORTFOLIO_REVIEW = "PORTFOLIO_REVIEW"
    SAFETY_REVIEW = "SAFETY_REVIEW"


class RiskSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


# ── Work Package ──

@dataclass
class InputContract:
    """Required inputs for a work package."""
    data_sources: list[str] = field(default_factory=list)
    upstream_packages: list[str] = field(default_factory=list)
    parameters: dict = field(default_factory=dict)
    min_confidence_threshold: float = 0.60

    def to_dict(self) -> dict:
        return {
            "data_sources": self.data_sources,
            "upstream_packages": self.upstream_packages,
            "parameters": self.parameters,
            "min_confidence_threshold": self.min_confidence_threshold,
        }


@dataclass
class OutputContract:
    """Expected outputs from a work package."""
    artifacts: list[str] = field(default_factory=list)
    evidence_classes: list[str] = field(default_factory=list)
    confidence_required: bool = True
    provenance_required: bool = True
    uncertainty_statement_required: bool = True

    def to_dict(self) -> dict:
        return {
            "artifacts": self.artifacts,
            "evidence_classes": self.evidence_classes,
            "confidence_required": self.confidence_required,
            "provenance_required": self.provenance_required,
            "uncertainty_statement_required": self.uncertainty_statement_required,
        }


@dataclass
class WorkPackage:
    """A discrete unit of work for a specialist domain."""
    package_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    domain: SpecialistDomain = SpecialistDomain.LITERATURE
    description: str = ""
    inputs: InputContract = field(default_factory=InputContract)
    outputs: OutputContract = field(default_factory=OutputContract)
    estimated_duration_minutes: int = 15
    estimated_compute_units: int = 1
    governance_gates: list[str] = field(default_factory=list)
    retry_max: int = 3
    depends_on: list[str] = field(default_factory=list)
    parallel_group: int = 0  # 0 = sequential, 1+ = parallel group number
    priority: int = 0  # Execution order within group

    def to_dict(self) -> dict:
        return {
            "package_id": self.package_id,
            "name": self.name,
            "domain": self.domain.value,
            "description": self.description,
            "inputs": self.inputs.to_dict(),
            "outputs": self.outputs.to_dict(),
            "estimated_duration_minutes": self.estimated_duration_minutes,
            "estimated_compute_units": self.estimated_compute_units,
            "governance_gates": self.governance_gates,
            "retry_max": self.retry_max,
            "depends_on": self.depends_on,
            "parallel_group": self.parallel_group,
            "priority": self.priority,
        }


# ── Dependency Graph ──

@dataclass
class DependencyEdge:
    """A directed edge in the dependency graph."""
    from_package: str = ""
    to_package: str = ""
    dependency_type: str = "DATA"  # DATA, GATE, REVIEW
    description: str = ""

    def to_dict(self) -> dict:
        return {
            "from": self.from_package,
            "to": self.to_package,
            "type": self.dependency_type,
            "description": self.description,
        }


@dataclass
class DependencyGraph:
    """Directed dependency graph for mission work packages."""
    graph_id: str = field(default_factory=lambda: str(uuid4()))
    packages: dict[str, WorkPackage] = field(default_factory=dict)
    edges: list[DependencyEdge] = field(default_factory=list)
    parallel_groups: dict[int, list[str]] = field(default_factory=dict)

    def add_package(self, pkg: WorkPackage) -> None:
        self.packages[pkg.package_id] = pkg
        group = pkg.parallel_group
        if group > 0:
            if group not in self.parallel_groups:
                self.parallel_groups[group] = []
            self.parallel_groups[group].append(pkg.package_id)

    def add_edge(self, from_id: str, to_id: str, dep_type: str = "DATA",
                 description: str = "") -> None:
        self.edges.append(DependencyEdge(
            from_package=from_id, to_package=to_id,
            dependency_type=dep_type, description=description,
        ))

    def execution_order(self) -> list[list[str]]:
        """Compute topological execution order (waves)."""
        in_degree: dict[str, int] = {pid: 0 for pid in self.packages}
        graph: dict[str, list[str]] = {pid: [] for pid in self.packages}

        for edge in self.edges:
            if edge.to_package in in_degree:
                in_degree[edge.to_package] = in_degree.get(edge.to_package, 0) + 1
            if edge.from_package in graph:
                graph[edge.from_package].append(edge.to_package)

        waves: list[list[str]] = []
        remaining = set(self.packages.keys())

        while remaining:
            wave = [pid for pid in remaining if in_degree.get(pid, 0) == 0]
            if not wave:
                break  # Cycle or disconnected
            waves.append(sorted(wave))
            for pid in wave:
                remaining.discard(pid)
                for neighbor in graph.get(pid, []):
                    if neighbor in in_degree:
                        in_degree[neighbor] -= 1

        return waves

    def max_parallelism(self) -> int:
        """Maximum number of packages that can run in parallel."""
        waves = self.execution_order()
        if not waves:
            return 0
        return max(len(w) for w in waves)

    def critical_path_length(self) -> int:
        """Number of sequential waves (critical path)."""
        return len(self.execution_order())

    def to_dict(self) -> dict:
        return {
            "graph_id": self.graph_id,
            "package_count": len(self.packages),
            "edge_count": len(self.edges),
            "parallel_groups": {
                str(k): v for k, v in self.parallel_groups.items()
            },
            "execution_order": self.execution_order(),
            "max_parallelism": self.max_parallelism(),
            "critical_path_length": self.critical_path_length(),
            "packages": [p.to_dict() for p in self.packages.values()],
            "edges": [e.to_dict() for e in self.edges],
        }


# ── Risk Register ──

@dataclass
class Risk:
    """A single identified risk."""
    risk_id: str = field(default_factory=lambda: str(uuid4()))
    description: str = ""
    category: str = ""
    severity: RiskSeverity = RiskSeverity.MEDIUM
    likelihood_pct: float = 50.0
    impact: str = ""
    mitigation: str = ""
    affected_packages: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "risk_id": self.risk_id,
            "description": self.description,
            "category": self.category,
            "severity": self.severity.value,
            "likelihood_pct": self.likelihood_pct,
            "impact": self.impact,
            "mitigation": self.mitigation,
            "affected_packages": self.affected_packages,
        }


@dataclass
class RiskRegister:
    """Complete risk register for a mission."""
    register_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    risks: list[Risk] = field(default_factory=list)
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0

    def add_risk(self, risk: Risk) -> None:
        self.risks.append(risk)
        counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for r in self.risks:
            counts[r.severity.value] = counts.get(r.severity.value, 0) + 1
        self.critical_count = counts["CRITICAL"]
        self.high_count = counts["HIGH"]
        self.medium_count = counts["MEDIUM"]
        self.low_count = counts["LOW"]

    def to_dict(self) -> dict:
        return {
            "register_id": self.register_id,
            "mission_id": self.mission_id,
            "risks": [r.to_dict() for r in self.risks],
            "summary": {
                "total": len(self.risks),
                "critical": self.critical_count,
                "high": self.high_count,
                "medium": self.medium_count,
                "low": self.low_count,
            },
        }


# ── Resource Estimate ──

@dataclass
class ResourceEstimate:
    """Resource estimation for a mission."""
    estimate_id: str = field(default_factory=lambda: str(uuid4()))
    total_duration_minutes: int = 0
    total_compute_units: int = 0
    estimated_cost_usd: float = 0.0
    data_volume_estimate_gb: float = 0.0
    peak_memory_gb: float = 2.0
    peak_concurrent_packages: int = 1
    specialist_count: int = 0
    committee_reviews: int = 0
    governance_gates: int = 0

    def to_dict(self) -> dict:
        return {
            "estimate_id": self.estimate_id,
            "total_duration_minutes": self.total_duration_minutes,
            "total_compute_units": self.total_compute_units,
            "estimated_cost_usd": round(self.estimated_cost_usd, 2),
            "data_volume_estimate_gb": self.data_volume_estimate_gb,
            "peak_memory_gb": self.peak_memory_gb,
            "peak_concurrent_packages": self.peak_concurrent_packages,
            "specialist_count": self.specialist_count,
            "committee_reviews": self.committee_reviews,
            "governance_gates": self.governance_gates,
        }


# ── Execution Plan ──

@dataclass
class ExecutionPlan:
    """The complete parallel execution plan for a mission."""
    plan_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    waves: list[list[str]] = field(default_factory=list)
    total_waves: int = 0
    max_parallelism: int = 0
    estimated_total_minutes: int = 0
    committee_gates: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "plan_id": self.plan_id,
            "mission_id": self.mission_id,
            "waves": self.waves,
            "total_waves": self.total_waves,
            "max_parallelism": self.max_parallelism,
            "estimated_total_minutes": self.estimated_total_minutes,
            "committee_gates": self.committee_gates,
        }


# ── Mission Manifest ──

@dataclass
class MissionManifest:
    """Complete mission manifest — the output of the planning engine.

    This is the single deliverable that captures the full plan:
    what to do, who does it, in what order, with what risks,
    and what success looks like.
    """
    manifest_id: str = field(default_factory=lambda: str(uuid4()))
    title: str = ""
    mission_class: MissionClass = MissionClass.CUSTOM_INVESTIGATION
    priority: MissionPriority = MissionPriority.P2_MEDIUM
    status: MissionStatus = MissionStatus.DRAFT

    # Input
    original_query: str = ""
    target_molecule: str = ""
    target_indication: str = ""

    # Scope
    objectives: list[str] = field(default_factory=list)
    scope_boundaries: list[str] = field(default_factory=list)
    success_criteria: list[str] = field(default_factory=list)

    # Specialists
    required_domains: list[SpecialistDomain] = field(default_factory=list)
    specialist_count: int = 0

    # Work packages and dependencies
    work_packages: list[WorkPackage] = field(default_factory=list)
    dependency_graph: DependencyGraph | None = None

    # Execution
    execution_plan: ExecutionPlan | None = None

    # Risk
    risk_register: RiskRegister | None = None

    # Resources
    resource_estimate: ResourceEstimate | None = None

    # Artifacts
    expected_artifacts: list[str] = field(default_factory=list)
    committee_reviews: list[CommitteeType] = field(default_factory=list)
    governance_gates: list[str] = field(default_factory=list)

    # Metadata
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    tenant_id: str = ""
    provenance_hash: str = ""

    def compute_provenance(self) -> str:
        """SHA-256 hash of the manifest for provenance."""
        content = (
            f"{self.manifest_id}{self.title}{self.mission_class.value}"
            f"{self.original_query}{self.created_at}"
            f"{len(self.work_packages)}{len(self.required_domains)}"
        )
        self.provenance_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.provenance_hash

    def executable(self) -> bool:
        """Check if the manifest is ready for execution."""
        return (
            self.status == MissionStatus.APPROVED
            and len(self.work_packages) > 0
            and len(self.required_domains) > 0
            and self.dependency_graph is not None
            and self.execution_plan is not None
        )

    def to_dict(self) -> dict:
        return {
            "manifest_id": self.manifest_id,
            "title": self.title,
            "mission_class": self.mission_class.value,
            "priority": self.priority.value,
            "status": self.status.value,
            "original_query": self.original_query,
            "target_molecule": self.target_molecule,
            "target_indication": self.target_indication,
            "objectives": self.objectives,
            "scope_boundaries": self.scope_boundaries,
            "success_criteria": self.success_criteria,
            "required_domains": [d.value for d in self.required_domains],
            "specialist_count": self.specialist_count,
            "work_packages": [p.to_dict() for p in self.work_packages],
            "dependency_graph": self.dependency_graph.to_dict() if self.dependency_graph else None,
            "execution_plan": self.execution_plan.to_dict() if self.execution_plan else None,
            "risk_register": self.risk_register.to_dict() if self.risk_register else None,
            "resource_estimate": self.resource_estimate.to_dict() if self.resource_estimate else None,
            "expected_artifacts": self.expected_artifacts,
            "committee_reviews": [c.value for c in self.committee_reviews],
            "governance_gates": self.governance_gates,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "tenant_id": self.tenant_id,
            "provenance_hash": self.provenance_hash,
            "executable": self.executable(),
        }

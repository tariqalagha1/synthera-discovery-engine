"""Provenance Versioning Engine — VS-0010.

Ensures every piece of external evidence has a complete, immutable
provenance chain. Every sync, normalization, and enrichment is versioned.

Historical evidence is preserved — updates are additive and traceable.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4


@dataclass
class ProvenanceVersion:
    version_id: str = field(default_factory=lambda: str(uuid4()))
    artifact_id: str = ""
    source_id: str = ""
    version_number: int = 1
    created_at: datetime = field(default_factory=datetime.utcnow)
    previous_version_id: str = ""
    content_hash: str = ""
    metadata: dict = field(default_factory=dict)
    is_current: bool = True
    superseded_by: str = ""

    def to_dict(self) -> dict:
        return {
            "version_id": self.version_id,
            "artifact_id": self.artifact_id,
            "source_id": self.source_id,
            "version_number": self.version_number,
            "created_at": self.created_at.isoformat(),
            "is_current": self.is_current,
        }


@dataclass
class ProvenanceChain:
    chain_id: str = field(default_factory=lambda: str(uuid4()))
    artifact_id: str = ""
    source_id: str = ""
    versions: list[ProvenanceVersion] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)

    def current_version(self) -> ProvenanceVersion | None:
        for v in self.versions:
            if v.is_current:
                return v
        return self.versions[-1] if self.versions else None

    def version_history(self) -> list[dict]:
        return [v.to_dict() for v in sorted(self.versions, key=lambda x: x.version_number)]


class ProvenanceError(Exception):
    pass


class ProvenanceVersioningEngine:
    """Manages versioned provenance chains for all external evidence.

    Every artifact from an external source gets a provenance chain.
    Updates create new versions — previous versions are never deleted.
    """

    def __init__(self):
        self._chains: dict[str, ProvenanceChain] = {}  # artifact_id → chain
        self._all_versions: list[ProvenanceVersion] = []

    def create_artifact(self, artifact_id: str, source_id: str,
                        content: dict) -> ProvenanceVersion:
        """Create the first version of an artifact."""
        content_hash = hashlib.sha256(
            json.dumps(content, sort_keys=True, default=str).encode()
        ).hexdigest()

        v = ProvenanceVersion(
            artifact_id=artifact_id,
            source_id=source_id,
            version_number=1,
            content_hash=content_hash,
            metadata={
                "origin": "external_source",
                "source_id": source_id,
            },
        )

        chain = ProvenanceChain(
            artifact_id=artifact_id,
            source_id=source_id,
            versions=[v],
        )
        self._chains[artifact_id] = chain
        self._all_versions.append(v)
        return v

    def update_artifact(self, artifact_id: str, new_content: dict) -> ProvenanceVersion:
        """Create a new version of an existing artifact. Old version is preserved."""
        chain = self._chains.get(artifact_id)
        if chain is None:
            raise ProvenanceError(f"No provenance chain for artifact {artifact_id}")

        current = chain.current_version()
        if current is None:
            raise ProvenanceError(f"No current version for artifact {artifact_id}")

        # Mark old version as superseded
        new_content_hash = hashlib.sha256(
            json.dumps(new_content, sort_keys=True, default=str).encode()
        ).hexdigest()

        if new_content_hash == current.content_hash:
            return current  # no change

        new_version = ProvenanceVersion(
            artifact_id=artifact_id,
            source_id=chain.source_id,
            version_number=current.version_number + 1,
            previous_version_id=current.version_id,
            content_hash=new_content_hash,
            metadata={
                "origin": "synchronization_update",
                "updated_from_hash": current.content_hash[:16],
            },
        )
        current.is_current = False
        current.superseded_by = new_version.version_id

        chain.versions.append(new_version)
        self._all_versions.append(new_version)
        return new_version

    def get_chain(self, artifact_id: str) -> ProvenanceChain:
        chain = self._chains.get(artifact_id)
        if chain is None:
            raise ProvenanceError(f"No provenance chain for artifact {artifact_id}")
        return chain

    def get_version(self, version_id: str) -> ProvenanceVersion:
        for v in self._all_versions:
            if v.version_id == version_id:
                return v
        raise ProvenanceError(f"Version {version_id} not found")

    def verify_chain_integrity(self, artifact_id: str) -> dict:
        """Verify the version chain is intact (no missing versions)."""
        chain = self.get_chain(artifact_id)
        versions = sorted(chain.versions, key=lambda x: x.version_number)

        gaps = []
        for i in range(1, len(versions)):
            if versions[i].version_number != versions[i-1].version_number + 1:
                gaps.append(f"Gap between v{versions[i-1].version_number} and v{versions[i].version_number}")

        return {
            "artifact_id": artifact_id,
            "total_versions": len(versions),
            "current_version": versions[-1].version_number,
            "version_gaps": gaps,
            "integrity": "PASS" if not gaps else "FAIL",
        }

    def get_all_versions_for_source(self, source_id: str) -> list[ProvenanceVersion]:
        return [v for v in self._all_versions if v.source_id == source_id]

    def get_version_diff(self, artifact_id: str,
                          version_a: int, version_b: int) -> dict:
        """Return metadata about what changed between two versions."""
        chain = self.get_chain(artifact_id)
        va = next((v for v in chain.versions if v.version_number == version_a), None)
        vb = next((v for v in chain.versions if v.version_number == version_b), None)

        if va is None or vb is None:
            raise ProvenanceError(f"Version {version_a} or {version_b} not found")

        return {
            "artifact_id": artifact_id,
            "from_version": va.version_number,
            "to_version": vb.version_number,
            "from_hash": va.content_hash,
            "to_hash": vb.content_hash,
            "changed": va.content_hash != vb.content_hash,
            "from_timestamp": va.created_at.isoformat(),
            "to_timestamp": vb.created_at.isoformat(),
        }

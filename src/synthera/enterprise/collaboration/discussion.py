"""Collaboration Discussion Service — VS-0009.

Threaded scientific discussions attached to evidence artifacts.
Supports threaded replies, moderation, and researcher-to-reviewer
dialogue — all tenant-scoped and auditable.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4

from synthera.enterprise.rbac import RBACEngine, Permission


@dataclass
class DiscussionPost:
    post_id: str = field(default_factory=lambda: str(uuid4()))
    thread_id: str = ""
    author_user_id: str = ""
    tenant_id: str = ""
    project_id: str = ""
    content: str = ""
    parent_post_id: str = ""  # for threading
    created_at: datetime = field(default_factory=datetime.utcnow)
    edited: bool = False
    edited_at: datetime | None = None
    is_moderator_note: bool = False

    def to_dict(self) -> dict:
        return {
            "post_id": self.post_id,
            "thread_id": self.thread_id,
            "author_user_id": self.author_user_id,
            "content": self.content[:200],
            "created_at": self.created_at.isoformat(),
            "is_moderator_note": self.is_moderator_note,
        }


@dataclass
class DiscussionThread:
    thread_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    project_id: str = ""
    target_artifact_id: str = ""
    title: str = ""
    created_by: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    posts: list[DiscussionPost] = field(default_factory=list)
    is_locked: bool = False
    is_resolved: bool = False
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "thread_id": self.thread_id,
            "title": self.title,
            "target_artifact_id": self.target_artifact_id,
            "post_count": len(self.posts),
            "created_at": self.created_at.isoformat(),
            "is_locked": self.is_locked,
            "is_resolved": self.is_resolved,
            "tags": self.tags,
        }


class DiscussionError(Exception):
    pass


class DiscussionService:
    """Threaded scientific discussions — attached to evidence artifacts.

    Discussions do not modify evidence. They capture the dialogue
    between researchers and reviewers during scientific evaluation.
    """

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._threads: dict[str, DiscussionThread] = {}

    def create_thread(self, tenant_id: str, project_id: str,
                      target_artifact_id: str, title: str,
                      created_by: str, tags: list[str] | None = None) -> DiscussionThread:
        """Create a discussion thread. Enforces RBAC."""
        self._rbac.enforce(created_by, Permission.READ_ARTIFACTS)

        thread = DiscussionThread(
            tenant_id=tenant_id,
            project_id=project_id,
            target_artifact_id=target_artifact_id,
            title=title,
            created_by=created_by,
            tags=tags or [],
        )
        self._threads[thread.thread_id] = thread
        return thread

    def post(self, thread_id: str, tenant_id: str, author_user_id: str,
             content: str, parent_post_id: str = "",
             is_moderator_note: bool = False) -> DiscussionPost:
        """Add a post to a discussion thread."""
        thread = self._threads.get(thread_id)
        if thread is None:
            raise DiscussionError(f"Thread {thread_id} not found")
        if thread.tenant_id != tenant_id:
            raise DiscussionError("Cross-tenant discussion access denied")
        if thread.is_locked:
            raise DiscussionError("Thread is locked")

        self._rbac.enforce(author_user_id, Permission.READ_ARTIFACTS)

        post = DiscussionPost(
            thread_id=thread_id,
            author_user_id=author_user_id,
            tenant_id=tenant_id,
            project_id=thread.project_id,
            content=content,
            parent_post_id=parent_post_id,
            is_moderator_note=is_moderator_note,
        )
        thread.posts.append(post)
        return post

    def lock_thread(self, thread_id: str, tenant_id: str,
                    locked_by: str) -> DiscussionThread:
        """Lock a thread — prevents new posts. Requires REVIEW_HYPOTHESIS permission."""
        thread = self._threads.get(thread_id)
        if thread is None:
            raise DiscussionError(f"Thread {thread_id} not found")
        self._rbac.enforce(locked_by, Permission.REVIEW_HYPOTHESIS)
        thread.is_locked = True
        return thread

    def resolve_thread(self, thread_id: str, tenant_id: str,
                       resolved_by: str) -> DiscussionThread:
        thread = self._threads.get(thread_id)
        if thread is None:
            raise DiscussionError(f"Thread {thread_id} not found")
        self._rbac.enforce(resolved_by, Permission.REVIEW_HYPOTHESIS)
        thread.is_resolved = True
        thread.is_locked = True
        return thread

    def get_thread(self, thread_id: str, tenant_id: str) -> DiscussionThread:
        t = self._threads.get(thread_id)
        if t is None:
            raise DiscussionError(f"Thread {thread_id} not found")
        if t.tenant_id != tenant_id:
            raise DiscussionError("Cross-tenant discussion access denied")
        return t

    def list_for_artifact(self, artifact_id: str, tenant_id: str) -> list[DiscussionThread]:
        return [t for t in self._threads.values()
                if t.target_artifact_id == artifact_id and t.tenant_id == tenant_id]

    def list_for_project(self, project_id: str, tenant_id: str) -> list[DiscussionThread]:
        return [t for t in self._threads.values()
                if t.project_id == project_id and t.tenant_id == tenant_id]

    def get_post_count(self, project_id: str, tenant_id: str) -> int:
        return sum(len(t.posts) for t in self._threads.values()
                   if t.project_id == project_id and t.tenant_id == tenant_id)

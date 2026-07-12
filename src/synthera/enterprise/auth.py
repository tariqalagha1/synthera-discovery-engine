"""Enterprise Authentication & Authorization — VS-0008.

Authentication service with API key management, session handling,
JWT token issuance, and authorization middleware for all API endpoints.
"""
from __future__ import annotations
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from uuid import uuid4

from synthera.enterprise.rbac import RBACEngine, RBACError, Permission, Role


class AuthMethod(str, Enum):
    API_KEY = "API_KEY"
    JWT = "JWT"
    SESSION = "SESSION"


@dataclass
class AuthSession:
    session_id: str = field(default_factory=lambda: str(uuid4()))
    user_id: str = ""
    tenant_id: str = ""
    auth_method: AuthMethod = AuthMethod.JWT
    created_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: datetime = field(default_factory=lambda: datetime.utcnow() + timedelta(hours=8))
    last_activity: datetime = field(default_factory=datetime.utcnow)
    is_active: bool = True

    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at

    def touch(self) -> None:
        self.last_activity = datetime.utcnow()


class AuthenticationError(Exception):
    pass


class AuthorizationError(Exception):
    pass


class AuthenticationService:
    """Manages user authentication and session lifecycle."""

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._sessions: dict[str, AuthSession] = {}
        # token_hash → api_key_info
        self._api_keys: dict[str, dict] = {}
        # Revocation list (immediate)
        self._revoked_keys: set[str] = set()

    # ── API Key Management ──

    def create_api_key(self, user_id: str, tenant_id: str, name: str = "",
                       expires_days: int = 365) -> dict:
        """Generate a new API key. Returns key info — the raw key is only shown once."""
        user = self._rbac._users.get(user_id)
        if user is None:
            raise AuthenticationError(f"User {user_id} not found")
        if user.tenant_id != tenant_id:
            raise AuthenticationError("Cannot create API key for cross-tenant user")

        raw_key = f"synthera_{secrets.token_hex(32)}"
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

        key_info = {
            "key_hash": key_hash,
            "user_id": user_id,
            "tenant_id": tenant_id,
            "name": name,
            "created_at": datetime.utcnow().isoformat(),
            "expires_at": (datetime.utcnow() + timedelta(days=expires_days)).isoformat(),
            "is_active": True,
        }
        self._api_keys[key_hash] = key_info

        # Return raw key — this is the ONLY time the raw key is available
        return {
            "api_key": raw_key,
            "key_hash": key_hash,
            "name": name,
            "expires_at": key_info["expires_at"],
        }

    def authenticate_api_key(self, raw_key: str) -> AuthSession:
        """Authenticate via API key. Returns a session on success."""
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

        if key_hash in self._revoked_keys:
            raise AuthenticationError("API key has been revoked")

        key_info = self._api_keys.get(key_hash)
        if key_info is None:
            raise AuthenticationError("Invalid API key")

        if not key_info["is_active"]:
            raise AuthenticationError("API key is inactive")

        if datetime.utcnow().isoformat() > key_info["expires_at"]:
            raise AuthenticationError("API key has expired")

        session = AuthSession(
            user_id=key_info["user_id"],
            tenant_id=key_info["tenant_id"],
            auth_method=AuthMethod.API_KEY,
        )
        self._sessions[session.session_id] = session
        return session

    def revoke_api_key(self, raw_key: str) -> None:
        """Immediately revoke an API key."""
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        self._revoked_keys.add(key_hash)
        if key_hash in self._api_keys:
            self._api_keys[key_hash]["is_active"] = False

    def rotate_api_key(self, old_raw_key: str, name: str = "") -> dict:
        """Rotate an API key — revoke old, create new for same user/tenant."""
        old_hash = hashlib.sha256(old_raw_key.encode()).hexdigest()
        key_info = self._api_keys.get(old_hash)
        if key_info is None:
            raise AuthenticationError("Old API key not found")

        # Revoke old key
        self.revoke_api_key(old_raw_key)

        # Create new key
        return self.create_api_key(
            user_id=key_info["user_id"],
            tenant_id=key_info["tenant_id"],
            name=name or f"Rotated from {key_info.get('name', 'unknown')}",
        )

    # ── Session Management ──

    def get_session(self, session_id: str) -> AuthSession:
        session = self._sessions.get(session_id)
        if session is None:
            raise AuthenticationError("Session not found")
        if not session.is_active:
            raise AuthenticationError("Session is inactive")
        if session.is_expired():
            session.is_active = False
            raise AuthenticationError("Session expired")
        return session

    def revoke_session(self, session_id: str) -> None:
        session = self._sessions.get(session_id)
        if session:
            session.is_active = False

    def revoke_all_user_sessions(self, user_id: str) -> None:
        for sid, session in list(self._sessions.items()):
            if session.user_id == user_id:
                session.is_active = False

    # ── Access Revocation ──

    def revoke_access(self, user_id: str) -> None:
        """Immediately revoke all access for a user (sessions + API keys)."""
        self.revoke_all_user_sessions(user_id)
        for key_hash, key_info in list(self._api_keys.items()):
            if key_info["user_id"] == user_id:
                self._revoked_keys.add(key_hash)
                key_info["is_active"] = False


class AuthorizationMiddleware:
    """Per-request authorization middleware.

    Enforces RBAC at four layers:
    1. API layer — permission check before endpoint execution
    2. Artifact layer — permission check on artifact Read/Write
    3. Workflow layer — permission check on workflow operations
    4. Registry layer — permission check on registry access
    """

    def __init__(self, auth_service: AuthenticationService, rbac: RBACEngine):
        self._auth = auth_service
        self._rbac = rbac

    def authorize(self, session_id: str, permission: Permission,
                  workspace_id: str | None = None) -> AuthSession:
        """Authorize a request. Returns the valid session on success."""
        session = self._auth.get_session(session_id)
        self._rbac.enforce(session.user_id, permission, workspace_id)
        session.touch()
        return session

    def authorize_api_layer(self, session_id: str, permission: Permission) -> AuthSession:
        """API layer enforcement."""
        return self.authorize(session_id, permission)

    def authorize_artifact_layer(self, session_id: str, permission: Permission,
                                  workspace_id: str) -> AuthSession:
        """Artifact layer enforcement — requires workspace scope."""
        if permission not in (Permission.READ_ARTIFACTS, Permission.WRITE_ARTIFACTS,
                              Permission.DELETE_ARTIFACTS):
            raise AuthorizationError(f"Invalid artifact permission: {permission}")
        return self.authorize(session_id, permission, workspace_id)

    def authorize_workflow_layer(self, session_id: str, permission: Permission,
                                  workspace_id: str) -> AuthSession:
        """Workflow layer enforcement."""
        if permission not in (Permission.CREATE_WORKFLOW, Permission.EXECUTE_WORKFLOW,
                              Permission.CANCEL_WORKFLOW, Permission.READ_WORKFLOW):
            raise AuthorizationError(f"Invalid workflow permission: {permission}")
        return self.authorize(session_id, permission, workspace_id)

    def authorize_registry_layer(self, session_id: str) -> AuthSession:
        """Registry layer enforcement."""
        return self.authorize(session_id, Permission.VIEW_REGISTRY)

    def verify_tenant_isolation(self, tenant_a: str, tenant_b: str) -> None:
        """Verify no cross-tenant authentication leakage."""
        self._rbac.verify_tenant_isolation(tenant_a, tenant_b)

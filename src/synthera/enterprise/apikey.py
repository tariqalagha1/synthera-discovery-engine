"""Enterprise API Key Service — VS-0008.

Dedicated API key lifecycle management: generation, rotation,
revocation, expiration enforcement, and usage tracking.
"""
from __future__ import annotations
import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import uuid4

from synthera.enterprise.rbac import RBACEngine, RBACError


@dataclass
class APIKey:
    key_id: str = field(default_factory=lambda: str(uuid4()))
    key_hash: str = ""
    user_id: str = ""
    tenant_id: str = ""
    name: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: datetime = field(default_factory=lambda: datetime.utcnow() + timedelta(days=365))
    last_used_at: datetime | None = None
    is_active: bool = True
    request_count: int = 0


class APIKeyError(Exception):
    pass


class APIKeyService:
    """Manages API key lifecycle with rotation, expiration, and tracking."""

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._keys: dict[str, APIKey] = {}  # key_hash → APIKey
        self._revoked: set[str] = set()

    def generate(self, user_id: str, tenant_id: str, name: str = "",
                 expires_days: int = 365) -> dict:
        """Generate a new API key. The raw key is returned ONLY ONCE."""
        user = self._rbac._users.get(user_id)
        if user is None:
            raise APIKeyError(f"User {user_id} not found")
        if user.tenant_id != tenant_id:
            raise APIKeyError("Cross-tenant API key generation denied")

        raw_key = f"sk-synthera-{secrets.token_hex(32)}"
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

        api_key = APIKey(
            key_hash=key_hash,
            user_id=user_id,
            tenant_id=tenant_id,
            name=name,
            expires_at=datetime.utcnow() + timedelta(days=expires_days),
        )
        self._keys[key_hash] = api_key

        return {
            "api_key": raw_key,
            "key_id": api_key.key_id,
            "name": name,
            "expires_at": api_key.expires_at.isoformat(),
        }

    def validate(self, raw_key: str) -> APIKey:
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        if key_hash in self._revoked:
            raise APIKeyError("API key has been revoked")

        api_key = self._keys.get(key_hash)
        if api_key is None:
            raise APIKeyError("Invalid API key")
        if not api_key.is_active:
            raise APIKeyError("API key is inactive")
        if datetime.utcnow() > api_key.expires_at:
            api_key.is_active = False
            raise APIKeyError("API key has expired")

        api_key.last_used_at = datetime.utcnow()
        api_key.request_count += 1
        return api_key

    def rotate(self, old_raw_key: str, name: str = "") -> dict:
        """Rotate an API key — revoke old, generate new."""
        old_hash = hashlib.sha256(old_raw_key.encode()).hexdigest()
        old_key = self._keys.get(old_hash)
        if old_key is None:
            raise APIKeyError("Old API key not found")

        self._revoked.add(old_hash)
        old_key.is_active = False

        return self.generate(
            user_id=old_key.user_id,
            tenant_id=old_key.tenant_id,
            name=name or f"Rotated from {old_key.name}",
        )

    def revoke(self, raw_key: str) -> None:
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        self._revoked.add(key_hash)
        if key_hash in self._keys:
            self._keys[key_hash].is_active = False

    def revoke_all_for_user(self, user_id: str) -> None:
        for k_hash, api_key in list(self._keys.items()):
            if api_key.user_id == user_id:
                self._revoked.add(k_hash)
                api_key.is_active = False

    def list_for_tenant(self, tenant_id: str) -> list[dict]:
        return [
            {
                "key_id": k.key_id,
                "name": k.name,
                "user_id": k.user_id,
                "created_at": k.created_at.isoformat(),
                "expires_at": k.expires_at.isoformat(),
                "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
                "is_active": k.is_active,
                "request_count": k.request_count,
            }
            for k in self._keys.values()
            if k.tenant_id == tenant_id and k.key_hash not in self._revoked
        ]

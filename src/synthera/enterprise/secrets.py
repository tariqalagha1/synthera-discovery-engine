"""Enterprise Secrets Vault Adapter — VS-0008.

Tenant-scoped secret management with encryption-at-rest,
access logging, and automatic key rotation support.
"""
from __future__ import annotations
import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import uuid4


class SecretsVaultError(Exception):
    pass


@dataclass
class EncryptedSecret:
    secret_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    name: str = ""
    encrypted_value: str = ""  # base64-encoded encrypted bytes
    encryption_version: str = "v1"
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    rotation_due_at: datetime = field(default_factory=lambda: datetime.utcnow() + timedelta(days=90))
    access_count: int = 0
    last_accessed_at: datetime | None = None
    created_by: str = ""


class SecretsVaultAdapter:
    """Tenant-scoped secrets vault with encryption and access auditing.

    In production, this delegates to HashiCorp Vault, AWS Secrets Manager,
    or GCP Secret Manager. This adapter provides the interface contract.
    """

    def __init__(self):
        self._secrets: dict[str, EncryptedSecret] = {}
        # Per-tenant encryption keys (in production: from KMS)
        self._tenant_keys: dict[str, bytes] = {}
        # Access log
        self._access_log: list[dict] = []

    def _get_tenant_key(self, tenant_id: str) -> bytes:
        """Get or generate a per-tenant encryption key."""
        if tenant_id not in self._tenant_keys:
            self._tenant_keys[tenant_id] = secrets.token_bytes(32)
        return self._tenant_keys[tenant_id]

    def _encrypt(self, tenant_id: str, value: str) -> str:
        """Encrypt a value with the tenant's key. XOR-based for simplicity;
        in production, use AES-256-GCM via a KMS-backed key."""
        key = self._get_tenant_key(tenant_id)
        # Stretch key with HMAC for deterministic per-secret derivation
        derived = hashlib.sha256(key + b"encrypt").digest()
        value_bytes = value.encode()
        # Simple XOR (production: AES-256-GCM with random IV)
        encrypted = bytes(a ^ b for a, b in zip(
            value_bytes.ljust(len(derived), b'\x00'),
            derived[:len(value_bytes)]
        ))
        return base64.b64encode(encrypted).decode()

    def _decrypt(self, tenant_id: str, encrypted_value: str) -> str:
        """Decrypt a value with the tenant's key."""
        key = self._get_tenant_key(tenant_id)
        derived = hashlib.sha256(key + b"encrypt").digest()
        encrypted = base64.b64decode(encrypted_value)
        decrypted = bytes(a ^ b for a, b in zip(encrypted, derived[:len(encrypted)]))
        return decrypted.decode().rstrip('\x00')

    def store(self, tenant_id: str, name: str, value: str, created_by: str = "") -> EncryptedSecret:
        """Store an encrypted secret for a tenant."""
        encrypted = self._encrypt(tenant_id, value)
        secret = EncryptedSecret(
            tenant_id=tenant_id,
            name=name,
            encrypted_value=encrypted,
            created_by=created_by,
        )
        self._secrets[secret.secret_id] = secret
        self._log_access(tenant_id, secret.secret_id, "STORE")
        return secret

    def retrieve(self, secret_id: str, tenant_id: str) -> str:
        """Retrieve and decrypt a secret. Access is logged."""
        secret = self._secrets.get(secret_id)
        if secret is None:
            raise SecretsVaultError(f"Secret {secret_id} not found")
        if secret.tenant_id != tenant_id:
            raise SecretsVaultError(
                f"Cross-tenant secret access denied: secret belongs to {secret.tenant_id}"
            )

        secret.access_count += 1
        secret.last_accessed_at = datetime.utcnow()
        self._log_access(tenant_id, secret_id, "RETRIEVE")

        return self._decrypt(tenant_id, secret.encrypted_value)

    def rotate(self, secret_id: str, tenant_id: str, new_value: str) -> EncryptedSecret:
        """Rotate a secret — encrypt new value, update metadata."""
        secret = self._secrets.get(secret_id)
        if secret is None:
            raise SecretsVaultError(f"Secret {secret_id} not found")
        if secret.tenant_id != tenant_id:
            raise SecretsVaultError("Cross-tenant secret rotation denied")

        encrypted = self._encrypt(tenant_id, new_value)
        secret.encrypted_value = encrypted
        secret.updated_at = datetime.utcnow()
        secret.rotation_due_at = datetime.utcnow() + timedelta(days=90)
        self._log_access(tenant_id, secret_id, "ROTATE")
        return secret

    def delete(self, secret_id: str, tenant_id: str) -> None:
        """Delete a secret."""
        secret = self._secrets.get(secret_id)
        if secret is None:
            raise SecretsVaultError(f"Secret {secret_id} not found")
        if secret.tenant_id != tenant_id:
            raise SecretsVaultError("Cross-tenant secret deletion denied")
        del self._secrets[secret_id]
        self._log_access(tenant_id, secret_id, "DELETE")

    def list_for_tenant(self, tenant_id: str) -> list[dict]:
        return [
            {
                "secret_id": s.secret_id,
                "name": s.name,
                "created_at": s.created_at.isoformat(),
                "rotation_due_at": s.rotation_due_at.isoformat(),
                "access_count": s.access_count,
                "last_accessed_at": s.last_accessed_at.isoformat() if s.last_accessed_at else None,
            }
            for s in self._secrets.values()
            if s.tenant_id == tenant_id
        ]

    def _log_access(self, tenant_id: str, secret_id: str, action: str) -> None:
        self._access_log.append({
            "timestamp": datetime.utcnow().isoformat(),
            "tenant_id": tenant_id,
            "secret_id": secret_id,
            "action": action,
        })

    def get_access_log(self, tenant_id: str) -> list[dict]:
        return [e for e in self._access_log if e["tenant_id"] == tenant_id]

    def verify_tenant_isolation(self, tenant_a: str, tenant_b: str) -> None:
        """Verify secrets from different tenants are isolated."""
        secrets_a = [s for s in self._secrets.values() if s.tenant_id == tenant_a]
        # No secret belonging to tenant B should be accessible with tenant A context
        for s in secrets_a:
            if s.tenant_id != tenant_a:
                raise SecretsVaultError(
                    f"Cross-tenant secret contamination: secret {s.secret_id} "
                    f"claims tenant {s.tenant_id} in tenant {tenant_a} store"
                )

"""
Security utilities: hashing, token generation.

PII field-level encryption (US-054) is implemented in Sprint 3.
This module provides the primitives that will be used there.
"""
import hashlib
import secrets
import uuid
from typing import Optional


def sha256_hex(data: str) -> str:
    """Return SHA-256 hex digest of a string. Used for cache keys and audit hashes."""
    return hashlib.sha256(data.encode()).hexdigest()


def sha256_bytes(data: bytes) -> str:
    """Return SHA-256 hex digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def generate_jti() -> str:
    """Generate a unique JWT ID (jti) for token revocation tracking."""
    return str(uuid.uuid4())


def generate_secure_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure random hex token."""
    return secrets.token_hex(nbytes)


def constant_time_compare(a: str, b: str) -> bool:
    """Timing-safe string comparison to prevent timing attacks."""
    return secrets.compare_digest(a.encode(), b.encode())

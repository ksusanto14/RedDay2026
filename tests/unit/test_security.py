"""
Tests for packages/shared/security utilities.
"""
from packages.shared.security import (
    constant_time_compare,
    generate_jti,
    generate_secure_token,
    sha256_bytes,
    sha256_hex,
)


def test_sha256_hex_deterministic() -> None:
    assert sha256_hex("hello") == sha256_hex("hello")


def test_sha256_hex_differs_for_different_input() -> None:
    assert sha256_hex("hello") != sha256_hex("world")


def test_sha256_bytes_returns_hex_string() -> None:
    result = sha256_bytes(b"test data")
    assert len(result) == 64
    assert all(c in "0123456789abcdef" for c in result)


def test_generate_jti_is_unique() -> None:
    a = generate_jti()
    b = generate_jti()
    assert a != b
    assert len(a) == 36  # UUID format


def test_generate_secure_token_length() -> None:
    token = generate_secure_token(16)
    assert len(token) == 32  # 16 bytes = 32 hex chars


def test_constant_time_compare_equal() -> None:
    assert constant_time_compare("secret", "secret") is True


def test_constant_time_compare_unequal() -> None:
    assert constant_time_compare("secret", "wrong") is False

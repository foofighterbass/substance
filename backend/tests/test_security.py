import pytest

from src.api.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_roundtrip() -> None:
    h = hash_password("hunter2")
    assert verify_password("hunter2", h)
    assert not verify_password("wrong", h)


def test_jwt_roundtrip() -> None:
    token = create_access_token(subject="admin@example.com", extra_claims={"role": "admin"})
    claims = decode_access_token(token)
    assert claims["sub"] == "admin@example.com"
    assert claims["role"] == "admin"


def test_jwt_invalid_signature_rejected() -> None:
    token = create_access_token(subject="admin@example.com")
    tampered = token[:-4] + "AAAA"
    with pytest.raises(ValueError):
        decode_access_token(tampered)

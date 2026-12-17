from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_is_not_plain_password():
    assert hash_password("secret123") != "secret123"


def test_same_password_gives_different_hashes():
    assert hash_password("secret123") != hash_password("secret123")


def test_verify_correct_password():
    assert verify_password("secret123", hash_password("secret123")) is True


def test_verify_wrong_password():
    assert verify_password("wrong123", hash_password("secret123")) is False


def test_verify_password_longer_than_72_bytes():
    assert verify_password("a" * 73, hash_password("secret123")) is False


def test_token_returns_user_id():
    token = create_access_token(5)
    assert decode_access_token(token) == 5


def test_invalid_token():
    assert decode_access_token("invalid") is None


def test_token_with_wrong_secret():
    token = jwt.encode(
        {"sub": "5", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        "another-secret-key-that-is-32-bytes",
        algorithm="HS256",
    )
    assert decode_access_token(token) is None


def test_expired_token():
    token = jwt.encode(
        {"sub": "5", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    assert decode_access_token(token) is None


def test_token_without_expiry():
    token = jwt.encode({"sub": "5"}, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    assert decode_access_token(token) is None

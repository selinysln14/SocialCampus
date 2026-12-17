import pytest
from pydantic import ValidationError
from jwt.exceptions import InvalidTokenError, ExpiredSignatureError

from app.config import settings
from app.schemas.auth import RegisterRequest
from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)


def test_valid_registration_schema():
    user = RegisterRequest(
        first_name="Test",
        last_name="User",
        email="student@std.yeditepe.edu.tr",
        password="test12345"
    )

    assert user.email == "student@std.yeditepe.edu.tr"


def test_invalid_email():
    with pytest.raises(ValidationError):
        RegisterRequest(
            first_name="Test",
            last_name="User",
            email="invalidemail",
            password="test12345"
        )


def test_short_password():
    with pytest.raises(ValidationError):
        RegisterRequest(
            first_name="Test",
            last_name="User",
            email="student@std.yeditepe.edu.tr",
            password="123"
        )


def test_password_hashing():
    password = "test12345"
    hashed_password = hash_password(password)

    assert hashed_password != password
    assert verify_password(password, hashed_password)
    assert not verify_password("wrongpassword", hashed_password)


def test_create_and_decode_token():
    token = create_access_token(1)
    payload = decode_access_token(token)

    assert payload["sub"] == "1"
    assert "exp" in payload


def test_invalid_token():
    with pytest.raises(InvalidTokenError):
        decode_access_token("invalid_token")


def test_expired_token(monkeypatch):
    monkeypatch.setattr(
        settings,
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        -1
    )

    token = create_access_token(1)

    with pytest.raises(ExpiredSignatureError):
        decode_access_token(token)


@pytest.mark.parametrize("email", [
    "student@gmail.com",
    "student@itu.edu.tr",
    "student@yeditepe.edu.tr",
    "student@std.yeditepe.edu.tr.com",
    "student@fakestd.yeditepe.edu.tr"
])
def test_invalid_email_domain(email):
    with pytest.raises(
        ValidationError,
        match="Only Yeditepe University"
    ):
        RegisterRequest(
            first_name="Test",
            last_name="User",
            email=email,
            password="test12345"
        )


def test_uppercase_email_domain():
    user = RegisterRequest(
        first_name="Test",
        last_name="User",
        email="student@STD.YEDITEPE.EDU.TR",
        password="test12345"
    )

    assert user.email.lower().endswith("@std.yeditepe.edu.tr")
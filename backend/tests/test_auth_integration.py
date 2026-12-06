from uuid import uuid4

import pytest
import pytest_asyncio

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine
)

from app.config import settings
from app.database import get_db
from app.main import app


pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def client():
    engine = create_async_engine(settings.DATABASE_URL)

    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()

            async def override_get_db():
                async with AsyncSession(
                    bind=connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint"
                ) as session:
                    yield session

            app.dependency_overrides[get_db] = override_get_db

            try:
                async with AsyncClient(
                    transport=ASGITransport(app=app),
                    base_url="http://test"
                ) as test_client:
                    yield test_client

            finally:
                app.dependency_overrides.pop(get_db, None)
                await transaction.rollback()

    finally:
        await engine.dispose()


def create_user_data():
    return {
        "first_name": "Test",
        "last_name": "User",
        "email": f"test_{uuid4().hex}@yeditepe.edu.tr",
        "password": "test12345"
    }


async def register_test_user(client):
    data = create_user_data()

    response = await client.post(
        "/auth/register",
        json=data
    )

    assert response.status_code == 201

    return data


async def login_test_user(client, data):
    response = await client.post(
        "/auth/login",
        json={
            "email": data["email"],
            "password": data["password"]
        }
    )

    assert response.status_code == 200

    return response.json()["access_token"]


async def test_register_success(client):
    data = create_user_data()

    response = await client.post(
        "/auth/register",
        json=data
    )

    assert response.status_code == 201

    body = response.json()

    assert body["email"] == data["email"]
    assert body["first_name"] == data["first_name"]
    assert "id" in body
    assert "password" not in body
    assert "password_hash" not in body


async def test_duplicate_registration(client):
    data = await register_test_user(client)

    response = await client.post(
        "/auth/register",
        json=data
    )

    assert response.status_code == 409


async def test_invalid_registration(client):
    data = create_user_data()
    data["email"] = "invalidemail"
    data["password"] = "123"

    response = await client.post(
        "/auth/register",
        json=data
    )

    assert response.status_code == 422


async def test_login_success(client):
    data = await register_test_user(client)

    response = await client.post(
        "/auth/login",
        json={
            "email": data["email"],
            "password": data["password"]
        }
    )

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"


async def test_login_wrong_password(client):
    data = await register_test_user(client)

    response = await client.post(
        "/auth/login",
        json={
            "email": data["email"],
            "password": "wrongpassword"
        }
    )

    assert response.status_code == 401


async def test_login_unknown_user(client):
    data = create_user_data()

    response = await client.post(
        "/auth/login",
        json={
            "email": data["email"],
            "password": data["password"]
        }
    )

    assert response.status_code == 401


async def test_get_current_user(client):
    data = await register_test_user(client)
    token = await login_test_user(client, data)

    response = await client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200
    assert response.json()["email"] == data["email"]
    assert "password_hash" not in response.json()


async def test_get_current_user_without_token(client):
    response = await client.get("/auth/me")

    assert response.status_code == 401


async def test_get_current_user_invalid_token(client):
    response = await client.get(
        "/auth/me",
        headers={
            "Authorization": "Bearer invalid_token"
        }
    )

    assert response.status_code == 401


async def test_register_invalid_email_domain(client):
    data = create_user_data()
    data["email"] = "student@gmail.com"

    response = await client.post(
        "/auth/register",
        json=data
    )

    assert response.status_code == 422
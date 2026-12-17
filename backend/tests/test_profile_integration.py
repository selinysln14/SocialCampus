from uuid import uuid4

import pytest


pytestmark = pytest.mark.asyncio


async def create_test_user(client):
    data = {
        "first_name": "Test",
        "last_name": "User",
        "email": f"test_{uuid4().hex}@std.yeditepe.edu.tr",
        "password": "test12345"
    }

    response = await client.post(
        "/auth/register",
        json=data
    )

    assert response.status_code == 201

    user_id = response.json()["id"]

    response = await client.post(
        "/auth/login",
        json={
            "email": data["email"],
            "password": data["password"]
        }
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    headers = {
        "Authorization": f"Bearer {token}"
    }

    return user_id, headers


async def test_get_my_profile(client):
    user_id, headers = await create_test_user(client)

    response = await client.get(
        "/users/me/profile",
        headers=headers
    )

    assert response.status_code == 200

    body = response.json()

    assert body["id"] == user_id
    assert body["interests"] == []
    assert body["is_profile_public"] is False
    assert "email" in body
    assert "password_hash" not in body


async def test_update_profile(client):
    _, headers = await create_test_user(client)

    data = {
        "department": "Software Development",
        "year_of_study": 3,
        "birth_date": "2005-05-15",
        "bio": "I love programming!",
        "interests": ["Programming", "Gaming"],
        "profile_photo_url": "https://example.com/photo.png",
        "is_profile_public": True
    }

    response = await client.patch(
        "/users/me/profile",
        json=data,
        headers=headers
    )

    assert response.status_code == 200

    for field, value in data.items():
        assert response.json()[field] == value

    response = await client.get(
        "/users/me/profile",
        headers=headers
    )

    assert response.status_code == 200

    for field, value in data.items():
        assert response.json()[field] == value


async def test_partial_profile_update(client):
    _, headers = await create_test_user(client)

    response = await client.patch(
        "/users/me/profile",
        json={
            "department": "Software Development",
            "bio": "Old bio"
        },
        headers=headers
    )

    assert response.status_code == 200

    response = await client.patch(
        "/users/me/profile",
        json={"bio": "New bio"},
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["bio"] == "New bio"
    assert response.json()["department"] == "Software Development"


async def test_clear_profile_fields(client):
    _, headers = await create_test_user(client)

    response = await client.patch(
        "/users/me/profile",
        json={
            "bio": "My bio",
            "interests": ["Gaming"]
        },
        headers=headers
    )

    assert response.status_code == 200

    response = await client.patch(
        "/users/me/profile",
        json={
            "bio": None,
            "interests": []
        },
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["bio"] is None
    assert response.json()["interests"] == []


async def test_null_required_field(client):
    _, headers = await create_test_user(client)

    response = await client.patch(
        "/users/me/profile",
        json={"first_name": None},
        headers=headers
    )

    assert response.status_code == 422


async def test_invalid_profile_update(client):
    _, headers = await create_test_user(client)

    response = await client.patch(
        "/users/me/profile",
        json={"year_of_study": 10},
        headers=headers
    )

    assert response.status_code == 422


async def test_view_public_profile(client):
    user_id, owner_headers = await create_test_user(client)
    _, viewer_headers = await create_test_user(client)

    response = await client.patch(
        "/users/me/profile",
        json={
            "is_profile_public": True,
            "birth_date": "2005-05-15"
        },
        headers=owner_headers
    )

    assert response.status_code == 200

    response = await client.get(
        f"/users/{user_id}/profile",
        headers=viewer_headers
    )

    assert response.status_code == 200

    body = response.json()

    assert body["id"] == user_id
    assert "email" not in body
    assert "birth_date" not in body
    assert "password_hash" not in body
    assert "is_profile_public" not in body


async def test_view_private_profile(client):
    user_id, owner_headers = await create_test_user(client)
    _, viewer_headers = await create_test_user(client)

    response = await client.patch(
        "/users/me/profile",
        json={"is_profile_public": False},
        headers=owner_headers
    )

    assert response.status_code == 200

    response = await client.get(
        f"/users/{user_id}/profile",
        headers=viewer_headers
    )

    assert response.status_code == 404


async def test_profile_not_found(client):
    _, headers = await create_test_user(client)

    response = await client.get(
        "/users/999999/profile",
        headers=headers
    )

    assert response.status_code == 404


async def test_profile_without_token(client):
    response = await client.get("/users/me/profile")

    assert response.status_code == 401
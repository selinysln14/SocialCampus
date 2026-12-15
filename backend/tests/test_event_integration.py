import pytest

from tests.test_auth_integration import (
    register_test_user,
    login_test_user
)

pytestmark = pytest.mark.asyncio


def create_event_data():
    return {
        "title": "Football Tournament",
        "description": "University football event",
        "location": "Yeditepe University",
        "category": "Sports",
        "tags": ["football", "sports"],
        "start_time": "2030-12-15T14:00:00+03:00",
        "end_time": "2030-12-15T16:00:00+03:00",
        "capacity": 20
    }


async def get_auth_headers(client):
    user = await register_test_user(client)
    token = await login_test_user(client, user)

    return {"Authorization": f"Bearer {token}"}


async def test_create_event(client):
    headers = await get_auth_headers(client)
    data = create_event_data()

    response = await client.post(
        "/events", json=data, headers=headers
    )

    assert response.status_code == 201
    assert response.json()["title"] == data["title"]
    assert response.json()["tags"] == data["tags"]
    assert "organizer_id" in response.json()


async def test_create_event_without_token(client):
    response = await client.post(
        "/events", json=create_event_data()
    )

    assert response.status_code == 401


async def test_get_events(client):
    response = await client.get("/events")

    assert response.status_code == 200
    assert isinstance(response.json(), list)


async def test_invalid_event_capacity(client):
    headers = await get_auth_headers(client)
    data = create_event_data()
    data["capacity"] = 0

    response = await client.post(
        "/events", json=data, headers=headers
    )

    assert response.status_code == 422


async def test_invalid_event_time(client):
    headers = await get_auth_headers(client)
    data = create_event_data()
    data["end_time"] = data["start_time"]

    response = await client.post(
        "/events", json=data, headers=headers
    )

    assert response.status_code == 422

async def test_get_event(client):
    headers = await get_auth_headers(client)

    created = await client.post(
        "/events",
        json=create_event_data(),
        headers=headers
    )

    assert created.status_code == 201
    event_id = created.json()["id"]

    response = await client.get(f"/events/{event_id}")

    assert response.status_code == 200
    assert response.json()["id"] == event_id

async def test_update_event(client):
    headers = await get_auth_headers(client)
    data = create_event_data()

    created = await client.post(
        "/events", json=data, headers=headers
    )

    assert created.status_code == 201
    event_id = created.json()["id"]

    data["title"] = "Updated Football Event"
    data["capacity"] = 30
    data["tags"] = ["football", "teamwork"]

    response = await client.put(
        f"/events/{event_id}",
        json=data,
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["capacity"] == 30
    assert response.json()["title"] == data["title"]
    assert response.json()["tags"] == data["tags"]

async def test_delete_event(client):
    headers = await get_auth_headers(client)

    created = await client.post(
        "/events",
        json=create_event_data(),
        headers=headers
    )

    assert created.status_code == 201
    event_id = created.json()["id"]

    response = await client.delete(
        f"/events/{event_id}",
        headers=headers
    )

    assert response.status_code == 204

    response = await client.get(f"/events/{event_id}")

    assert response.status_code == 404

async def test_update_event_forbidden(client):
    owner_headers = await get_auth_headers(client)
    other_headers = await get_auth_headers(client)

    created = await client.post(
        "/events",
        json=create_event_data(),
        headers=owner_headers
    )

    assert created.status_code == 201
    event_id = created.json()["id"]

    response = await client.put(
        f"/events/{event_id}",
        json=create_event_data(),
        headers=other_headers
    )

    assert response.status_code == 403

async def test_delete_event_forbidden(client):
    owner_headers = await get_auth_headers(client)
    other_headers = await get_auth_headers(client)

    created = await client.post(
        "/events",
        json=create_event_data(),
        headers=owner_headers
    )

    assert created.status_code == 201
    event_id = created.json()["id"]

    response = await client.delete(
        f"/events/{event_id}",
        headers=other_headers
    )

    assert response.status_code == 403


async def test_update_capacity_below_participant_count(client):
    owner_headers = await get_auth_headers(client)
    first_headers = await get_auth_headers(client)
    second_headers = await get_auth_headers(client)

    data = create_event_data()
    data["capacity"] = 2
    data["join_mode"] = "open"

    created = await client.post(
        "/events",
        json=data,
        headers=owner_headers
    )

    assert created.status_code == 201
    event_id = created.json()["id"]

    first_join = await client.post(
        f"/events/{event_id}/join",
        headers=first_headers
    )
    assert first_join.status_code == 201
    assert first_join.json()["status"] == "approved"

    second_join = await client.post(
        f"/events/{event_id}/join",
        headers=second_headers
    )
    assert second_join.status_code == 201
    assert second_join.json()["status"] == "approved"

    data["capacity"] = 1

    response = await client.put(
        f"/events/{event_id}",
        json=data,
        headers=owner_headers
    )

    assert response.status_code == 409

    event = await client.get(
        f"/events/{event_id}",
        headers=owner_headers
    )

    assert event.status_code == 200
    assert event.json()["capacity"] == 2
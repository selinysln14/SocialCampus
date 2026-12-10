from app.models.participation import EventParticipant, ParticipationStatus
from tests.test_auth_integration import create_user_data
from tests.test_event_integration import create_event_data


async def create_user(client):
    """Register + login a fresh user. Returns (user_id, auth_headers)."""
    data = create_user_data()

    registered = await client.post("/auth/register", json=data)
    assert registered.status_code == 201

    login = await client.post(
        "/auth/login",
        json={"email": data["email"], "password": data["password"]}
    )
    assert login.status_code == 200

    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    return registered.json()["id"], headers


async def create_event(client, headers, **overrides):
    data = {**create_event_data(), **overrides}

    response = await client.post("/events", json=data, headers=headers)
    assert response.status_code == 201

    return response.json()["id"]


async def add_participant(
    db_session, event_id, user_id, status=ParticipationStatus.APPROVED
):
    db_session.add(
        EventParticipant(event_id=event_id, user_id=user_id, status=status)
    )
    await db_session.commit()


async def make_connected_pair(client, db_session):
    """Two users who are both approved in the same event."""
    organizer_id, organizer_headers = await create_user(client)
    member_id, member_headers = await create_user(client)

    event_id = await create_event(client, organizer_headers)
    await add_participant(db_session, event_id, member_id)

    return {
        "event_id": event_id,
        "organizer": (organizer_id, organizer_headers),
        "member": (member_id, member_headers),
    }

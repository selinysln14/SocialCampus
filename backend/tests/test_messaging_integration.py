import pytest

from tests.chat_helpers import (
    add_participant,
    create_event,
    create_user,
    make_connected_pair,
)

pytestmark = pytest.mark.asyncio


# ---- direct messages -------------------------------------------------------

async def test_direct_message_between_shared_event_members(chat_client, db_session):
    pair = await make_connected_pair(chat_client, db_session)
    organizer_id, organizer_headers = pair["organizer"]
    member_id, member_headers = pair["member"]

    sent = await chat_client.post(
        f"/messages/direct/{member_id}",
        json={"content": "Hi!"},
        headers=organizer_headers
    )

    assert sent.status_code == 201
    assert sent.json()["sender_id"] == organizer_id
    assert sent.json()["recipient_id"] == member_id

    history = await chat_client.get(
        f"/messages/direct/{organizer_id}", headers=member_headers
    )

    assert history.status_code == 200
    assert [m["content"] for m in history.json()] == ["Hi!"]


async def test_direct_message_requires_shared_event(chat_client):
    _, headers_a = await create_user(chat_client)
    user_b_id, _ = await create_user(chat_client)

    response = await chat_client.post(
        f"/messages/direct/{user_b_id}",
        json={"content": "hello stranger"},
        headers=headers_a
    )

    assert response.status_code == 403


async def test_pending_participant_cannot_direct_message(chat_client, db_session):
    organizer_id, organizer_headers = await create_user(chat_client)
    pending_id, pending_headers = await create_user(chat_client)
    event_id = await create_event(chat_client, organizer_headers)
    await add_participant(db_session, event_id, pending_id, status="pending")

    response = await chat_client.post(
        f"/messages/direct/{organizer_id}",
        json={"content": "let me in"},
        headers=pending_headers
    )

    assert response.status_code == 403


async def test_direct_message_validation(chat_client, db_session):
    pair = await make_connected_pair(chat_client, db_session)
    member_id, _ = pair["member"]
    _, organizer_headers = pair["organizer"]

    blank = await chat_client.post(
        f"/messages/direct/{member_id}",
        json={"content": "   "},
        headers=organizer_headers
    )
    assert blank.status_code == 422

    missing_user = await chat_client.post(
        "/messages/direct/99999999",
        json={"content": "hi"},
        headers=organizer_headers
    )
    assert missing_user.status_code == 404


async def test_cannot_message_yourself(chat_client):
    user_id, headers = await create_user(chat_client)

    response = await chat_client.post(
        f"/messages/direct/{user_id}",
        json={"content": "me"},
        headers=headers
    )

    assert response.status_code == 400


async def test_direct_messages_require_auth(chat_client):
    assert (await chat_client.post(
        "/messages/direct/1", json={"content": "x"}
    )).status_code == 401
    assert (await chat_client.get("/messages/direct/1")).status_code == 401


async def test_direct_history_pagination_and_order(chat_client, db_session):
    pair = await make_connected_pair(chat_client, db_session)
    member_id, _ = pair["member"]
    _, organizer_headers = pair["organizer"]

    ids = []
    for i in range(5):
        r = await chat_client.post(
            f"/messages/direct/{member_id}",
            json={"content": f"m{i}"},
            headers=organizer_headers
        )
        ids.append(r.json()["id"])

    latest = await chat_client.get(
        f"/messages/direct/{member_id}?limit=2", headers=organizer_headers
    )
    assert [m["content"] for m in latest.json()] == ["m3", "m4"]

    older = await chat_client.get(
        f"/messages/direct/{member_id}?limit=2&before_id={ids[3]}",
        headers=organizer_headers
    )
    assert [m["content"] for m in older.json()] == ["m1", "m2"]

    too_big = await chat_client.get(
        f"/messages/direct/{member_id}?limit=1000", headers=organizer_headers
    )
    assert too_big.status_code == 422


async def test_direct_history_is_private(chat_client, db_session):
    pair = await make_connected_pair(chat_client, db_session)
    member_id, _ = pair["member"]
    organizer_id, organizer_headers = pair["organizer"]

    await chat_client.post(
        f"/messages/direct/{member_id}",
        json={"content": "secret"},
        headers=organizer_headers
    )

    _, outsider_headers = await create_user(chat_client)
    response = await chat_client.get(
        f"/messages/direct/{organizer_id}", headers=outsider_headers
    )

    assert response.status_code == 200
    assert response.json() == []


# ---- event group chat ------------------------------------------------------

async def test_event_chat_for_organizer_and_approved_members(chat_client, db_session):
    pair = await make_connected_pair(chat_client, db_session)
    event_id = pair["event_id"]
    _, organizer_headers = pair["organizer"]
    member_id, member_headers = pair["member"]

    one = await chat_client.post(
        f"/messages/events/{event_id}",
        json={"content": "Welcome"},
        headers=organizer_headers
    )
    two = await chat_client.post(
        f"/messages/events/{event_id}",
        json={"content": "Thanks"},
        headers=member_headers
    )

    assert one.status_code == 201 and two.status_code == 201
    assert two.json()["sender_id"] == member_id

    history = await chat_client.get(
        f"/messages/events/{event_id}", headers=member_headers
    )

    assert [m["content"] for m in history.json()] == ["Welcome", "Thanks"]


@pytest.mark.parametrize("status", ["pending", "rejected"])
async def test_non_approved_participant_cannot_use_event_chat(
    chat_client, db_session, status
):
    _, organizer_headers = await create_user(chat_client)
    user_id, user_headers = await create_user(chat_client)
    event_id = await create_event(chat_client, organizer_headers)
    await add_participant(db_session, event_id, user_id, status=status)

    post = await chat_client.post(
        f"/messages/events/{event_id}",
        json={"content": "hi"},
        headers=user_headers
    )
    read = await chat_client.get(
        f"/messages/events/{event_id}", headers=user_headers
    )

    assert post.status_code == 403
    assert read.status_code == 403


async def test_stranger_cannot_use_event_chat(chat_client):
    _, organizer_headers = await create_user(chat_client)
    _, stranger_headers = await create_user(chat_client)
    event_id = await create_event(chat_client, organizer_headers)

    assert (await chat_client.get(
        f"/messages/events/{event_id}", headers=stranger_headers
    )).status_code == 403


async def test_event_chat_unknown_event_and_auth(chat_client):
    _, headers = await create_user(chat_client)

    assert (await chat_client.get(
        "/messages/events/99999999", headers=headers
    )).status_code == 404
    assert (await chat_client.get("/messages/events/1")).status_code == 401


async def test_event_messages_are_isolated_per_event(chat_client, db_session):
    organizer_id, organizer_headers = await create_user(chat_client)
    first = await create_event(chat_client, organizer_headers)
    second = await create_event(chat_client, organizer_headers)

    await chat_client.post(
        f"/messages/events/{first}",
        json={"content": "only in first"},
        headers=organizer_headers
    )

    history = await chat_client.get(
        f"/messages/events/{second}", headers=organizer_headers
    )

    assert history.json() == []


async def test_deleting_event_with_chat_still_works(chat_client, db_session):
    pair = await make_connected_pair(chat_client, db_session)
    event_id = pair["event_id"]
    _, organizer_headers = pair["organizer"]

    await chat_client.post(
        f"/messages/events/{event_id}",
        json={"content": "bye"},
        headers=organizer_headers
    )

    response = await chat_client.delete(
        f"/events/{event_id}", headers=organizer_headers
    )

    assert response.status_code == 204

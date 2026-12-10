import pytest

from tests.chat_helpers import (
    add_participant,
    create_event,
    create_user,
    make_connected_pair,
)

pytestmark = pytest.mark.asyncio


def ids(response):
    return [item["id"] for item in response.json()]


# ---- block API -------------------------------------------------------------

async def test_block_and_list(chat_client):
    _, headers = await create_user(chat_client)
    target_id, _ = await create_user(chat_client)

    blocked = await chat_client.post(f"/blocks/{target_id}", headers=headers)
    assert blocked.status_code == 201
    assert blocked.json()["blocked_id"] == target_id

    listed = await chat_client.get("/blocks", headers=headers)
    assert [b["blocked_id"] for b in listed.json()] == [target_id]


async def test_block_is_idempotent(chat_client):
    _, headers = await create_user(chat_client)
    target_id, _ = await create_user(chat_client)

    first = await chat_client.post(f"/blocks/{target_id}", headers=headers)
    second = await chat_client.post(f"/blocks/{target_id}", headers=headers)

    assert first.status_code == second.status_code == 201
    assert len((await chat_client.get("/blocks", headers=headers)).json()) == 1


async def test_cannot_block_self_or_unknown_user(chat_client):
    user_id, headers = await create_user(chat_client)

    assert (await chat_client.post(
        f"/blocks/{user_id}", headers=headers
    )).status_code == 400
    assert (await chat_client.post(
        "/blocks/99999999", headers=headers
    )).status_code == 404


async def test_unblock(chat_client):
    _, headers = await create_user(chat_client)
    target_id, _ = await create_user(chat_client)

    await chat_client.post(f"/blocks/{target_id}", headers=headers)

    assert (await chat_client.delete(
        f"/blocks/{target_id}", headers=headers
    )).status_code == 204
    assert (await chat_client.get("/blocks", headers=headers)).json() == []

    # unblocking again is a harmless no-op
    assert (await chat_client.delete(
        f"/blocks/{target_id}", headers=headers
    )).status_code == 204


async def test_block_endpoints_require_auth(chat_client):
    assert (await chat_client.get("/blocks")).status_code == 401
    assert (await chat_client.post("/blocks/1")).status_code == 401
    assert (await chat_client.delete("/blocks/1")).status_code == 401


async def test_blocked_user_is_not_told_about_the_block(chat_client):
    _, blocker_headers = await create_user(chat_client)
    blocked_id, blocked_headers = await create_user(chat_client)

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)

    # the blocked user's own block list stays empty and nothing reveals the block
    assert (await chat_client.get("/blocks", headers=blocked_headers)).json() == []


# ---- events: visible_events_for / list / detail ----------------------------

async def test_blocked_users_events_are_hidden_for_the_blocker(chat_client):
    _, blocker_headers = await create_user(chat_client)
    blocked_id, blocked_headers = await create_user(chat_client)
    _, other_headers = await create_user(chat_client)

    hidden_event = await create_event(chat_client, blocked_headers)
    visible_event = await create_event(chat_client, other_headers)

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)

    listing = await chat_client.get("/events", headers=blocker_headers)
    assert hidden_event not in ids(listing)
    assert visible_event in ids(listing)

    detail = await chat_client.get(f"/events/{hidden_event}", headers=blocker_headers)
    assert detail.status_code == 404


async def test_block_hides_events_in_both_directions(chat_client):
    blocker_id, blocker_headers = await create_user(chat_client)
    blocked_id, blocked_headers = await create_user(chat_client)

    blockers_event = await create_event(chat_client, blocker_headers)

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)

    # ghost: the blocked user can no longer see the blocker's events either
    listing = await chat_client.get("/events", headers=blocked_headers)
    assert blockers_event not in ids(listing)
    assert (await chat_client.get(
        f"/events/{blockers_event}", headers=blocked_headers
    )).status_code == 404


async def test_anonymous_event_listing_is_unchanged(chat_client):
    _, blocker_headers = await create_user(chat_client)
    blocked_id, blocked_headers = await create_user(chat_client)
    event_id = await create_event(chat_client, blocked_headers)

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)

    listing = await chat_client.get("/events")
    assert listing.status_code == 200
    assert event_id in ids(listing)


async def test_unblock_restores_events(chat_client):
    _, blocker_headers = await create_user(chat_client)
    blocked_id, blocked_headers = await create_user(chat_client)
    event_id = await create_event(chat_client, blocked_headers)

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)
    await chat_client.delete(f"/blocks/{blocked_id}", headers=blocker_headers)

    assert event_id in ids(await chat_client.get("/events", headers=blocker_headers))


async def test_invalid_token_on_event_listing_is_rejected(chat_client):
    response = await chat_client.get(
        "/events", headers={"Authorization": "Bearer not-a-token"}
    )

    assert response.status_code == 401


# ---- feed & search ---------------------------------------------------------

async def test_feed_hides_blocked_users_events(chat_client):
    _, blocker_headers = await create_user(chat_client)
    blocked_id, blocked_headers = await create_user(chat_client)
    _, other_headers = await create_user(chat_client)

    hidden = await create_event(chat_client, blocked_headers)
    visible = await create_event(chat_client, other_headers)

    before = await chat_client.get("/feed?limit=100", headers=blocker_headers)
    assert hidden in ids(before)

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)

    after = await chat_client.get("/feed?limit=100", headers=blocker_headers)
    assert hidden not in ids(after)
    assert visible in ids(after)


async def test_feed_excludes_past_events_and_requires_auth(chat_client):
    _, headers = await create_user(chat_client)

    past = await create_event(
        chat_client, headers,
        start_time="2001-01-01T10:00:00+03:00",
        end_time="2001-01-01T12:00:00+03:00",
    )

    feed = await chat_client.get("/feed?limit=100", headers=headers)
    assert past not in ids(feed)
    assert (await chat_client.get("/feed")).status_code == 401


async def test_search_matches_and_hides_blocked(chat_client):
    _, blocker_headers = await create_user(chat_client)
    blocked_id, blocked_headers = await create_user(chat_client)
    _, other_headers = await create_user(chat_client)

    keyword = "zxqchess"
    hidden = await create_event(
        chat_client, blocked_headers, title=f"{keyword} night"
    )
    by_tag = await create_event(
        chat_client, other_headers, title="Board games", tags=[keyword]
    )
    unrelated = await create_event(chat_client, other_headers, title="Football")

    found = await chat_client.get(f"/search?q={keyword}", headers=blocker_headers)
    assert {hidden, by_tag} <= set(ids(found))
    assert unrelated not in ids(found)

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)

    found = await chat_client.get(f"/search?q={keyword}", headers=blocker_headers)
    assert hidden not in ids(found)
    assert by_tag in ids(found)


async def test_search_category_filter_and_validation(chat_client):
    _, headers = await create_user(chat_client)
    keyword = "zxqcat"
    music = await create_event(
        chat_client, headers, title=keyword, category="Music"
    )
    sports = await create_event(
        chat_client, headers, title=keyword, category="Sports"
    )

    found = await chat_client.get(
        f"/search?q={keyword}&category=Music", headers=headers
    )
    assert music in ids(found) and sports not in ids(found)

    assert (await chat_client.get("/search", headers=headers)).status_code == 422
    assert (await chat_client.get(f"/search?q={keyword}")).status_code == 401


async def test_search_treats_wildcards_literally(chat_client):
    _, headers = await create_user(chat_client)
    await create_event(chat_client, headers, title="Plain event")

    found = await chat_client.get("/search?q=%25", headers=headers)

    assert found.json() == []


# ---- profile ---------------------------------------------------------------

async def test_blocked_users_profile_is_hidden(chat_client):
    _, blocker_headers = await create_user(chat_client)
    blocked_id, blocked_headers = await create_user(chat_client)

    await chat_client.patch(
        "/users/me/profile",
        json={"is_profile_public": True},
        headers=blocked_headers
    )

    visible = await chat_client.get(
        f"/users/{blocked_id}/profile", headers=blocker_headers
    )
    assert visible.status_code == 200

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)

    hidden = await chat_client.get(
        f"/users/{blocked_id}/profile", headers=blocker_headers
    )
    assert hidden.status_code == 404


# ---- chat integration ------------------------------------------------------

async def test_ghosted_direct_message_is_invisible_to_blocker(chat_client, db_session):
    pair = await make_connected_pair(chat_client, db_session)
    blocker_id, blocker_headers = pair["organizer"]
    blocked_id, blocked_headers = pair["member"]

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)

    # blocked user thinks the message was delivered ...
    sent = await chat_client.post(
        f"/messages/direct/{blocker_id}",
        json={"content": "please talk to me"},
        headers=blocked_headers
    )
    assert sent.status_code == 201

    # ... and still sees it in their own history ...
    own = await chat_client.get(
        f"/messages/direct/{blocker_id}", headers=blocked_headers
    )
    assert [m["content"] for m in own.json()] == ["please talk to me"]

    # ... but the blocker can't read the conversation at all
    blocker_view = await chat_client.get(
        f"/messages/direct/{blocked_id}", headers=blocker_headers
    )
    assert blocker_view.status_code == 403


async def test_ghosted_message_stays_hidden_after_unblock(chat_client, db_session):
    pair = await make_connected_pair(chat_client, db_session)
    blocker_id, blocker_headers = pair["organizer"]
    blocked_id, blocked_headers = pair["member"]

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)
    await chat_client.post(
        f"/messages/direct/{blocker_id}",
        json={"content": "ghosted"},
        headers=blocked_headers
    )
    await chat_client.delete(f"/blocks/{blocked_id}", headers=blocker_headers)

    history = await chat_client.get(
        f"/messages/direct/{blocked_id}", headers=blocker_headers
    )

    assert history.status_code == 200
    assert history.json() == []


async def test_blocker_cannot_message_blocked_user(chat_client, db_session):
    pair = await make_connected_pair(chat_client, db_session)
    blocked_id, _ = pair["member"]
    _, blocker_headers = pair["organizer"]

    await chat_client.post(f"/blocks/{blocked_id}", headers=blocker_headers)

    response = await chat_client.post(
        f"/messages/direct/{blocked_id}",
        json={"content": "hello?"},
        headers=blocker_headers
    )

    assert response.status_code == 403


async def test_event_chat_hides_blocked_users_messages(chat_client, db_session):
    organizer_id, organizer_headers = await create_user(chat_client)
    blocker_id, blocker_headers = await create_user(chat_client)
    noisy_id, noisy_headers = await create_user(chat_client)
    friend_id, friend_headers = await create_user(chat_client)

    event_id = await create_event(chat_client, organizer_headers)
    for user_id in (blocker_id, noisy_id, friend_id):
        await add_participant(db_session, event_id, user_id)

    for headers, text in (
        (noisy_headers, "from noisy"),
        (friend_headers, "from friend"),
        (blocker_headers, "from blocker"),
    ):
        await chat_client.post(
            f"/messages/events/{event_id}",
            json={"content": text},
            headers=headers
        )

    await chat_client.post(f"/blocks/{noisy_id}", headers=blocker_headers)

    blocker_view = await chat_client.get(
        f"/messages/events/{event_id}", headers=blocker_headers
    )
    assert [m["content"] for m in blocker_view.json()] == [
        "from friend", "from blocker"
    ]

    # ghost: blocked user also stops seeing the blocker's messages
    noisy_view = await chat_client.get(
        f"/messages/events/{event_id}", headers=noisy_headers
    )
    assert "from blocker" not in [m["content"] for m in noisy_view.json()]

    # everybody else still sees everything
    friend_view = await chat_client.get(
        f"/messages/events/{event_id}", headers=friend_headers
    )
    assert len(friend_view.json()) == 3

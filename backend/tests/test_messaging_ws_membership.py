"""Chat membership & blocking while a WebSocket is open.

Covers: leave / reject / delete while connected, membership removed without
an HTTP hook (per-message check), DM after the shared event ends, and
block/unblock during an open chat (ghost-block consistency with HTTP).
"""
import pytest
from sqlalchemy import delete
from starlette.websockets import WebSocketDisconnect

from app.models.participation import EventParticipant
from tests.test_messaging_ws import _run_db, env, ws_url  # noqa: F401

BLOCKS = "/blocks"
POLICY_VIOLATION = 1008


def _remove_participation(event_id: int, user_id: int) -> None:
    """Delete the row directly in the DB (no HTTP hook runs)."""
    async def job(session):
        await session.execute(
            delete(EventParticipant).where(
                EventParticipant.event_id == event_id,
                EventParticipant.user_id == user_id,
            )
        )
    _run_db(job)


def _assert_closed(ws) -> None:
    with pytest.raises(WebSocketDisconnect) as closed:
        ws.receive_json()
    assert closed.value.code == POLICY_VIOLATION


def _event_with_member(env):
    organizer_id, organizer_token, organizer_headers = env.new_user()
    member_id, member_token, member_headers = env.new_user()
    event_id = env.new_event(organizer_headers)
    env.approve(event_id, member_id)
    return {
        "event_id": event_id,
        "organizer": (organizer_id, organizer_token, organizer_headers),
        "member": (member_id, member_token, member_headers),
    }


# ---- event chat: membership ends while connected ------------------------------

def test_leaving_event_closes_open_chat_socket(env):
    s = _event_with_member(env)
    event_id = s["event_id"]
    _, organizer_token, _ = s["organizer"]
    _, member_token, member_headers = s["member"]
    path = f"/ws/events/{event_id}"

    with env.client.websocket_connect(ws_url(path, organizer_token)) as organizer_ws:
        with env.client.websocket_connect(ws_url(path, member_token)) as member_ws:
            left = env.client.delete(f"/events/{event_id}/leave", headers=member_headers)
            assert left.status_code == 204
            _assert_closed(member_ws)

        # the remaining member's chat still works
        organizer_ws.send_json({"content": "after leave"})
        assert organizer_ws.receive_json()["message"]["content"] == "after leave"


def test_rejected_participant_socket_is_closed(env):
    s = _event_with_member(env)
    event_id = s["event_id"]
    _, organizer_token, organizer_headers = s["organizer"]
    member_id, member_token, _ = s["member"]
    path = f"/ws/events/{event_id}"

    with env.client.websocket_connect(ws_url(path, member_token)) as member_ws:
        rejected = env.client.post(
            f"/events/{event_id}/participants/{member_id}/reject",
            headers=organizer_headers,
        )
        assert rejected.status_code == 200
        _assert_closed(member_ws)

    # and cannot reconnect
    with pytest.raises(WebSocketDisconnect):
        with env.client.websocket_connect(ws_url(path, member_token)):
            pass


def test_deleting_event_closes_every_chat_socket(env):
    s = _event_with_member(env)
    event_id = s["event_id"]
    _, organizer_token, organizer_headers = s["organizer"]
    _, member_token, _ = s["member"]
    path = f"/ws/events/{event_id}"

    with env.client.websocket_connect(ws_url(path, organizer_token)) as organizer_ws:
        with env.client.websocket_connect(ws_url(path, member_token)) as member_ws:
            deleted = env.client.delete(f"/events/{event_id}", headers=organizer_headers)
            assert deleted.status_code == 204
            _assert_closed(member_ws)
            _assert_closed(organizer_ws)


def test_removed_member_gets_no_broadcast_even_without_hook(env):
    """Membership removed directly in the DB: the per-message check must still
    close the socket before the message is delivered."""
    s = _event_with_member(env)
    event_id = s["event_id"]
    _, organizer_token, _ = s["organizer"]
    member_id, member_token, _ = s["member"]
    path = f"/ws/events/{event_id}"

    with env.client.websocket_connect(ws_url(path, organizer_token)) as organizer_ws:
        with env.client.websocket_connect(ws_url(path, member_token)) as member_ws:
            _remove_participation(event_id, member_id)

            organizer_ws.send_json({"content": "members only"})
            assert organizer_ws.receive_json()["message"]["content"] == "members only"

            # first thing the ex-member gets is the close, not the message
            _assert_closed(member_ws)


def test_sending_after_membership_ends_returns_error_and_closes(env):
    s = _event_with_member(env)
    event_id = s["event_id"]
    member_id, member_token, _ = s["member"]

    with env.client.websocket_connect(ws_url(f"/ws/events/{event_id}", member_token)) as ws:
        _remove_participation(event_id, member_id)

        ws.send_json({"content": "am I still here?"})
        assert ws.receive_json()["type"] == "error"
        _assert_closed(ws)


# ---- direct messages -----------------------------------------------------------

def test_direct_chat_closes_when_shared_event_membership_ends(env):
    s = _event_with_member(env)
    event_id = s["event_id"]
    organizer_id, _, _ = s["organizer"]
    _, member_token, member_headers = s["member"]
    path = f"/ws/direct/{organizer_id}"

    with env.client.websocket_connect(ws_url(path, member_token)) as dm_ws:
        left = env.client.delete(f"/events/{event_id}/leave", headers=member_headers)
        assert left.status_code == 204

        dm_ws.send_json({"content": "still friends?"})
        error = dm_ws.receive_json()
        assert error["type"] == "error"
        _assert_closed(dm_ws)

    # no shared event anymore -> cannot reconnect
    with pytest.raises(WebSocketDisconnect):
        with env.client.websocket_connect(ws_url(path, member_token)):
            pass


def test_block_and_unblock_during_open_direct_chat(env):
    s = _event_with_member(env)
    a_id, a_token, a_headers = s["organizer"]
    b_id, b_token, _ = s["member"]

    with env.client.websocket_connect(ws_url(f"/ws/direct/{b_id}", a_token)) as a_ws:
        with env.client.websocket_connect(ws_url(f"/ws/direct/{a_id}", b_token)) as b_ws:
            assert env.client.post(f"{BLOCKS}/{b_id}", headers=a_headers).status_code == 201

            # B is ghosted: B sees its own echo, A gets nothing
            b_ws.send_json({"content": "ghost"})
            assert b_ws.receive_json()["message"]["content"] == "ghost"

            # A (the blocker) cannot send, but the socket stays open
            a_ws.send_json({"content": "hi"})
            first = a_ws.receive_json()
            assert first["type"] == "error"  # not B's ghost message

            assert env.client.delete(f"{BLOCKS}/{b_id}", headers=a_headers).status_code == 204

            a_ws.send_json({"content": "back"})
            assert a_ws.receive_json()["message"]["content"] == "back"
            assert b_ws.receive_json()["message"]["content"] == "back"


# ---- event chat: block during an open chat + HTTP consistency -------------------

def test_block_during_open_event_chat_matches_http_history(env):
    s = _event_with_member(env)
    event_id = s["event_id"]
    a_id, a_token, a_headers = s["organizer"]
    b_id, b_token, _ = s["member"]
    path = f"/ws/events/{event_id}"

    with env.client.websocket_connect(ws_url(path, a_token)) as a_ws:
        with env.client.websocket_connect(ws_url(path, b_token)) as b_ws:
            assert env.client.post(f"{BLOCKS}/{b_id}", headers=a_headers).status_code == 201

            b_ws.send_json({"content": "from B while blocked"})
            assert b_ws.receive_json()["message"]["content"] == "from B while blocked"

            a_ws.send_json({"content": "from A while blocked"})
            # A's next frame is its own message -> B's message was not delivered
            assert a_ws.receive_json()["message"]["content"] == "from A while blocked"

            # HTTP agrees with WebSocket: A's history hides B's message
            history = env.client.get(f"/messages/events/{event_id}", headers=a_headers)
            contents = [m["content"] for m in history.json()]
            assert "from B while blocked" not in contents
            assert "from A while blocked" in contents

            assert env.client.delete(f"{BLOCKS}/{b_id}", headers=a_headers).status_code == 204

            b_ws.send_json({"content": "after unblock"})
            assert a_ws.receive_json()["message"]["content"] == "after unblock"
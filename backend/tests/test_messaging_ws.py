"""WebSocket tests.

Starlette's TestClient runs the app in its own event loop/thread, so these
tests cannot share the rolled-back transaction used by the other integration
tests. They commit real rows with unique e-mails and delete them afterwards.
"""
import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from starlette.websockets import WebSocketDisconnect

from app.config import settings
from app.database import get_db
from app.main import app
from app.models.event import Event
from app.models.participation import EventParticipant
from app.models.user import User
from tests.test_auth_integration import create_user_data
from tests.test_event_integration import create_event_data


def _run_db(coro_factory):
    """Run a short DB job in a throw-away loop with a throw-away engine."""
    async def runner():
        engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
        try:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                await coro_factory(session)
                await session.commit()
        finally:
            await engine.dispose()

    asyncio.run(runner())


class Env:
    def __init__(self, client):
        self.client = client
        self.user_ids = []

    def new_user(self):
        data = create_user_data()
        registered = self.client.post("/auth/register", json=data)
        assert registered.status_code == 201

        login = self.client.post(
            "/auth/login",
            json={"email": data["email"], "password": data["password"]}
        )
        user_id = registered.json()["id"]
        self.user_ids.append(user_id)

        token = login.json()["access_token"]
        return user_id, token, {"Authorization": f"Bearer {token}"}

    def new_event(self, headers):
        response = self.client.post(
            "/events", json=create_event_data(), headers=headers
        )
        assert response.status_code == 201
        return response.json()["id"]

    def approve(self, event_id, user_id, status="approved"):
        async def job(session):
            session.add(
                EventParticipant(event_id=event_id, user_id=user_id, status=status)
            )

        _run_db(job)


@pytest.fixture
def env():
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            environment = Env(client)
            yield environment
    finally:
        app.dependency_overrides.pop(get_db, None)

        async def cleanup(session):
            ids = environment.user_ids
            # events reference users without ON DELETE CASCADE
            await session.execute(delete(Event).where(Event.organizer_id.in_(ids)))
            await session.execute(delete(User).where(User.id.in_(ids)))

        if environment.user_ids:
            _run_db(cleanup)

        asyncio.run(engine.dispose())


def ws_url(path, token):
    return f"{path}?token={token}"


# ---- event chat ------------------------------------------------------------

def test_event_chat_broadcast_between_members(env):
    organizer_id, organizer_token, organizer_headers = env.new_user()
    member_id, member_token, _ = env.new_user()
    event_id = env.new_event(organizer_headers)
    env.approve(event_id, member_id)

    path = f"/ws/events/{event_id}"

    with env.client.websocket_connect(ws_url(path, organizer_token)) as organizer_ws:
        with env.client.websocket_connect(ws_url(path, member_token)) as member_ws:
            member_ws.send_json({"content": "hello everyone"})

            for ws in (member_ws, organizer_ws):
                frame = ws.receive_json()
                assert frame["type"] == "event_message"
                assert frame["message"]["content"] == "hello everyone"
                assert frame["message"]["sender_id"] == member_id

    # persisted: visible via the REST history
    history = env.client.get(f"/messages/events/{event_id}", headers=organizer_headers)
    assert [m["content"] for m in history.json()] == ["hello everyone"]


def test_event_chat_rejects_non_approved_and_bad_tokens(env):
    _, organizer_token, organizer_headers = env.new_user()
    pending_id, pending_token, _ = env.new_user()
    _, stranger_token, _ = env.new_user()
    event_id = env.new_event(organizer_headers)
    env.approve(event_id, pending_id, status="pending")

    path = f"/ws/events/{event_id}"

    for token in (pending_token, stranger_token, "garbage", ""):
        with pytest.raises(WebSocketDisconnect):
            with env.client.websocket_connect(ws_url(path, token)):
                pass

    with pytest.raises(WebSocketDisconnect):
        with env.client.websocket_connect("/ws/events/99999999?token=" + organizer_token):
            pass


def test_event_chat_invalid_payload_keeps_connection_open(env):
    _, token, headers = env.new_user()
    event_id = env.new_event(headers)

    with env.client.websocket_connect(ws_url(f"/ws/events/{event_id}", token)) as ws:
        ws.send_text("not json")
        assert ws.receive_json()["type"] == "error"

        ws.send_json({"content": "   "})
        assert ws.receive_json()["type"] == "error"

        ws.send_json({"content": "still works"})
        assert ws.receive_json()["message"]["content"] == "still works"


def test_event_chat_ghost_block_not_delivered(env):
    organizer_id, organizer_token, organizer_headers = env.new_user()
    member_id, member_token, _ = env.new_user()
    event_id = env.new_event(organizer_headers)
    env.approve(event_id, member_id)

    path = f"/ws/events/{event_id}"

    with env.client.websocket_connect(ws_url(path, organizer_token)) as organizer_ws:
        with env.client.websocket_connect(ws_url(path, member_token)) as member_ws:
            env.client.post(f"/blocks/{member_id}", headers=organizer_headers)

            member_ws.send_json({"content": "hidden from organizer"})
            assert member_ws.receive_json()["message"]["content"] == "hidden from organizer"

            organizer_ws.send_json({"content": "after"})
            # the first frame organizer gets is its own message, so the
            # blocked member's message was never delivered
            assert organizer_ws.receive_json()["message"]["content"] == "after"


# ---- direct chat -----------------------------------------------------------

def test_direct_chat_delivery(env):
    a_id, a_token, a_headers = env.new_user()
    b_id, b_token, _ = env.new_user()
    event_id = env.new_event(a_headers)
    env.approve(event_id, b_id)

    with env.client.websocket_connect(ws_url(f"/ws/direct/{b_id}", a_token)) as a_ws:
        with env.client.websocket_connect(ws_url(f"/ws/direct/{a_id}", b_token)) as b_ws:
            a_ws.send_json({"content": "psst"})

            for ws in (a_ws, b_ws):
                frame = ws.receive_json()
                assert frame["type"] == "direct_message"
                assert frame["message"]["content"] == "psst"
                assert frame["message"]["sender_id"] == a_id
                assert frame["message"]["recipient_id"] == b_id


def test_direct_chat_requires_shared_event_and_valid_target(env):
    a_id, a_token, _ = env.new_user()
    b_id, _, _ = env.new_user()

    for path in (f"/ws/direct/{b_id}", f"/ws/direct/{a_id}", "/ws/direct/99999999"):
        with pytest.raises(WebSocketDisconnect):
            with env.client.websocket_connect(ws_url(path, a_token)):
                pass


def test_direct_chat_ghost_block_not_delivered(env):
    a_id, a_token, a_headers = env.new_user()
    b_id, b_token, b_headers = env.new_user()
    event_id = env.new_event(a_headers)
    env.approve(event_id, b_id)

    with env.client.websocket_connect(ws_url(f"/ws/direct/{b_id}", a_token)) as a_ws:
        with env.client.websocket_connect(ws_url(f"/ws/direct/{a_id}", b_token)) as b_ws:
            # b blocks a while both are connected
            env.client.post(f"/blocks/{a_id}", headers=b_headers)

            a_ws.send_json({"content": "ghosted"})
            # sender still gets a normal echo ...
            assert a_ws.receive_json()["message"]["content"] == "ghosted"

            # ... while b's next frame is the error for b's own send attempt,
            # proving the ghosted message was never delivered to b
            b_ws.send_json({"content": "hi a"})
            assert b_ws.receive_json()["type"] == "error"

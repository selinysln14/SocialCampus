import pytest
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.schemas.message import MAX_MESSAGE_LENGTH, MessageCreate
from app.services.realtime import ConnectionManager, direct_room, event_room
from app.services.visibility import visible_events_for


class FakeUser:
    def __init__(self, user_id):
        self.id = user_id


class FakeWebSocket:
    def __init__(self, fail=False):
        self.sent = []
        self.accepted = False
        self.fail = fail

    async def accept(self):
        self.accepted = True

    async def send_json(self, payload):
        if self.fail:
            raise RuntimeError("socket closed")
        self.sent.append(payload)


# ---- schemas ---------------------------------------------------------------

def test_message_content_is_stripped():
    assert MessageCreate(content="  hello  ").content == "hello"


@pytest.mark.parametrize("content", ["", "   ", "\n\t"])
def test_blank_message_rejected(content):
    with pytest.raises(ValidationError):
        MessageCreate(content=content)


def test_too_long_message_rejected():
    with pytest.raises(ValidationError):
        MessageCreate(content="x" * (MAX_MESSAGE_LENGTH + 1))


def test_max_length_message_accepted():
    assert len(MessageCreate(content="x" * MAX_MESSAGE_LENGTH).content) == MAX_MESSAGE_LENGTH


# ---- rooms -----------------------------------------------------------------

def test_direct_room_is_symmetric():
    assert direct_room(3, 9) == direct_room(9, 3)


def test_room_names_do_not_collide():
    assert event_room(1) != direct_room(1, 2)


# ---- visible_events_for ----------------------------------------------------

def test_visible_events_for_filters_both_block_directions():
    sql = str(
        visible_events_for(FakeUser(7)).compile(dialect=postgresql.dialect())
    )

    assert "user_blocks" in sql
    assert sql.count("NOT IN") == 2
    assert "blocker_id" in sql and "blocked_id" in sql


# ---- ConnectionManager -----------------------------------------------------

@pytest.mark.asyncio
async def test_broadcast_reaches_everyone_in_room():
    manager = ConnectionManager()
    a, b = FakeWebSocket(), FakeWebSocket()

    await manager.connect("room", a, 1)
    await manager.connect("room", b, 2)
    await manager.broadcast("room", {"x": 1})

    assert a.accepted and b.accepted
    assert a.sent == [{"x": 1}] and b.sent == [{"x": 1}]


@pytest.mark.asyncio
async def test_broadcast_skips_excluded_users():
    manager = ConnectionManager()
    a, b = FakeWebSocket(), FakeWebSocket()

    await manager.connect("room", a, 1)
    await manager.connect("room", b, 2)
    await manager.broadcast("room", {"x": 1}, exclude_users={2})

    assert a.sent == [{"x": 1}]
    assert b.sent == []


@pytest.mark.asyncio
async def test_broadcast_only_user():
    manager = ConnectionManager()
    a, b = FakeWebSocket(), FakeWebSocket()

    await manager.connect("room", a, 1)
    await manager.connect("room", b, 2)
    await manager.broadcast("room", {"x": 1}, only_user=1)

    assert a.sent == [{"x": 1}]
    assert b.sent == []


@pytest.mark.asyncio
async def test_broadcast_is_scoped_to_room():
    manager = ConnectionManager()
    a, b = FakeWebSocket(), FakeWebSocket()

    await manager.connect("one", a, 1)
    await manager.connect("two", b, 2)
    await manager.broadcast("one", {"x": 1})

    assert a.sent == [{"x": 1}]
    assert b.sent == []


@pytest.mark.asyncio
async def test_disconnect_and_dead_sockets_are_removed():
    manager = ConnectionManager()
    alive, dead = FakeWebSocket(), FakeWebSocket(fail=True)

    await manager.connect("room", alive, 1)
    await manager.connect("room", dead, 2)
    await manager.broadcast("room", {"x": 1})

    assert manager.connection_count("room") == 1

    manager.disconnect("room", alive)
    assert manager.connection_count("room") == 0

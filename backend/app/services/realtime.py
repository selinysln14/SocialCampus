from collections.abc import Iterable

from fastapi import WebSocket
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import DirectMessage, EventMessage
from app.schemas.message import DirectMessageResponse, EventMessageResponse
from app.services.blocking import hidden_user_ids


class ConnectionManager:
    """Keeps track of WebSocket connections grouped by room."""

    def __init__(self) -> None:
        self._rooms: dict[str, list[tuple[WebSocket, int]]] = {}

    async def connect(self, room: str, websocket: WebSocket, user_id: int) -> None:
        await websocket.accept()
        self._rooms.setdefault(room, []).append((websocket, user_id))

    def disconnect(self, room: str, websocket: WebSocket) -> None:
        connections = self._rooms.get(room, [])
        self._rooms[room] = [c for c in connections if c[0] is not websocket]
        if not self._rooms[room]:
            self._rooms.pop(room, None)

    def connection_count(self, room: str) -> int:
        return len(self._rooms.get(room, []))

    async def broadcast(
        self,
        room: str,
        payload: dict,
        *,
        exclude_users: Iterable[int] = (),
        only_user: int | None = None,
    ) -> None:
        """Send payload to everyone in the room.

        exclude_users: user ids that must not receive it (ghost-block).
        only_user: if set, deliver to this user's connections only.
        """
        excluded = set(exclude_users)

        for websocket, user_id in list(self._rooms.get(room, [])):
            if user_id in excluded:
                continue
            if only_user is not None and user_id != only_user:
                continue
            try:
                await websocket.send_json(payload)
            except Exception:
                self.disconnect(room, websocket)


manager = ConnectionManager()


def direct_room(user_a: int, user_b: int) -> str:
    low, high = sorted((user_a, user_b))
    return f"dm:{low}:{high}"


def event_room(event_id: int) -> str:
    return f"event:{event_id}"


async def publish_direct_message(message: DirectMessage) -> None:
    payload = {
        "type": "direct_message",
        "message": DirectMessageResponse.model_validate(message).model_dump(mode="json"),
    }
    room = direct_room(message.sender_id, message.recipient_id)

    # ghosted: only the sender's own connections get the echo
    only_user = message.sender_id if message.is_ghosted else None
    await manager.broadcast(room, payload, only_user=only_user)


async def publish_event_message(db: AsyncSession, message: EventMessage) -> None:
    payload = {
        "type": "event_message",
        "message": EventMessageResponse.model_validate(message).model_dump(mode="json"),
    }
    hidden = await hidden_user_ids(db, message.sender_id)
    await manager.broadcast(
        event_room(message.event_id), payload, exclude_users=hidden
    )

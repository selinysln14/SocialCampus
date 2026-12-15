import json

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_user_from_token
from app.models.user import User
from app.schemas.message import MessageCreate
from app.services.blocking import block_state
from app.services.messaging import (
    can_direct_message,
    require_event_member,
    send_direct_message,
    send_event_message,
)
from app.services.realtime import (
    direct_room,
    event_room,
    manager,
    publish_direct_message,
    publish_event_message,
)

router = APIRouter(tags=["Messaging WebSocket"])

WS_POLICY_VIOLATION = 1008


async def _receive_message(websocket: WebSocket) -> MessageCreate | None:
    """Read one frame. Replies with an error frame and returns None if invalid."""
    raw = await websocket.receive_text()

    try:
        return MessageCreate.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError):
        await websocket.send_json(
            {"type": "error", "detail": "Invalid message payload."}
        )
        return None


@router.websocket("/ws/events/{event_id}")
async def event_chat_socket(
    websocket: WebSocket,
    event_id: int,
    token: str | None = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Live event group chat. Connect with `?token=<access token>`.

    Client sends:  {"content": "hello"}
    Server pushes: {"type": "event_message", "message": {...}}
    """
    user: User | None = await get_user_from_token(db, token)
    if user is None:
        await websocket.close(code=WS_POLICY_VIOLATION)
        return

    try:
        await require_event_member(db, event_id, user.id)
    except HTTPException:
        await websocket.close(code=WS_POLICY_VIOLATION)
        return

    room = event_room(event_id)
    await manager.connect(room, websocket, user.id)

    try:
        while True:
            data = await _receive_message(websocket)
            if data is None:
                continue

            try:
                message = await send_event_message(db, user, event_id, data.content)
            except HTTPException as exc:
                await websocket.send_json({"type": "error", "detail": exc.detail})
                if exc.status_code in (403, 404):
                    # üyelik bitti veya etkinlik silindi -> bağlantıyı kapat
                    await websocket.close(code=WS_POLICY_VIOLATION)
                    return
                continue

            await publish_event_message(db, message)
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(room, websocket)


@router.websocket("/ws/direct/{user_id}")
async def direct_chat_socket(
    websocket: WebSocket,
    user_id: int,
    token: str | None = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Live one-to-one chat with `user_id`. Connect with `?token=<access token>`.

    Client sends:  {"content": "hello"}
    Server pushes: {"type": "direct_message", "message": {...}}
    """
    user: User | None = await get_user_from_token(db, token)
    if user is None or user.id == user_id:
        await websocket.close(code=WS_POLICY_VIOLATION)
        return

    if await db.get(User, user_id) is None:
        await websocket.close(code=WS_POLICY_VIOLATION)
        return

    blocked_other, _ = await block_state(db, user.id, user_id)
    if blocked_other or not await can_direct_message(db, user.id, user_id):
        await websocket.close(code=WS_POLICY_VIOLATION)
        return

    room = direct_room(user.id, user_id)
    await manager.connect(room, websocket, user.id)

    try:
        while True:
            data = await _receive_message(websocket)
            if data is None:
                continue

            try:
                message = await send_direct_message(db, user, user_id, data.content)
            except HTTPException as exc:
                await websocket.send_json({"type": "error", "detail": exc.detail})
                # Ortak etkinlik kalmadıysa bağlantıyı kapat.
                # Block kaynaklı hatalarda kapatmıyoruz (unblock sonrası devam edebilsin).
                if not await can_direct_message(db, user.id, user_id):
                    await websocket.close(code=WS_POLICY_VIOLATION)
                    return
                continue
            await publish_direct_message(message)
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(room, websocket)

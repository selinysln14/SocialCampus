from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.message import (
    DirectMessageResponse,
    EventMessageResponse,
    MessageCreate,
)
from app.services.messaging import (
    DEFAULT_HISTORY_LIMIT,
    MAX_HISTORY_LIMIT,
    get_direct_history,
    get_event_history,
    send_direct_message,
    send_event_message,
)
from app.services.realtime import publish_direct_message, publish_event_message

router = APIRouter(
    prefix="/messages",
    tags=["Messaging"]
)


@router.post(
    "/direct/{user_id}",
    response_model=DirectMessageResponse,
    status_code=201
)
async def post_direct_message(
    user_id: int,
    data: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Send a one-to-one message. Both users must share an event they are approved in."""
    message = await send_direct_message(db, current_user, user_id, data.content)
    await publish_direct_message(message)
    return message


@router.get("/direct/{user_id}", response_model=list[DirectMessageResponse])
async def read_direct_history(
    user_id: int,
    limit: int = Query(DEFAULT_HISTORY_LIMIT, ge=1, le=MAX_HISTORY_LIMIT),
    before_id: int | None = Query(None, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Message history with another user, oldest first. Page back with `before_id`."""
    return await get_direct_history(db, current_user, user_id, limit, before_id)


@router.post(
    "/events/{event_id}",
    response_model=EventMessageResponse,
    status_code=201
)
async def post_event_message(
    event_id: int,
    data: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Send a message to an event's group chat (organizer or approved participants only)."""
    message = await send_event_message(db, current_user, event_id, data.content)
    await publish_event_message(db, message)
    return message


@router.get("/events/{event_id}", response_model=list[EventMessageResponse])
async def read_event_history(
    event_id: int,
    limit: int = Query(DEFAULT_HISTORY_LIMIT, ge=1, le=MAX_HISTORY_LIMIT),
    before_id: int | None = Query(None, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Event chat history, oldest first. Messages from blocked users are hidden."""
    return await get_event_history(db, current_user, event_id, limit, before_id)

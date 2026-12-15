from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.message import DirectMessage, EventMessage
from app.models.participation import EventParticipant, ParticipationStatus
from app.models.user import User
from app.services.blocking import block_state, hidden_user_ids

DEFAULT_HISTORY_LIMIT = 50
MAX_HISTORY_LIMIT = 100


# --------------------------------------------------------------------------
# Membership rules (only approved participants may chat)
# --------------------------------------------------------------------------

async def is_event_member(db: AsyncSession, event: Event, user_id: int) -> bool:
    """Organizer or participant whose participation was approved."""
    if event.organizer_id == user_id:
        return True

    result = await db.execute(
        select(EventParticipant.id).where(
            EventParticipant.event_id == event.id,
            EventParticipant.user_id == user_id,
            EventParticipant.status == ParticipationStatus.APPROVED,
        )
    )
    return result.first() is not None


async def _member_event_ids(db: AsyncSession, user_id: int) -> set[int]:
    organized = await db.execute(
        select(Event.id).where(Event.organizer_id == user_id)
    )
    approved = await db.execute(
        select(EventParticipant.event_id).where(
            EventParticipant.user_id == user_id,
            EventParticipant.status == ParticipationStatus.APPROVED,
        )
    )
    return set(organized.scalars().all()) | set(approved.scalars().all())


async def can_direct_message(db: AsyncSession, user_id: int, other_id: int) -> bool:
    """Two users may DM only if they are both members of at least one common event."""
    return bool(
        await _member_event_ids(db, user_id) & await _member_event_ids(db, other_id)
    )


async def get_event_or_404(db: AsyncSession, event_id: int) -> Event:
    event = await db.get(Event, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found"
        )
    return event


async def require_event_member(db: AsyncSession, event_id: int, user_id: int) -> Event:
    event = await get_event_or_404(db, event_id)
    if not await is_event_member(db, event, user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only approved participants can use this event chat."
        )
    return event

async def event_member_ids(db: AsyncSession, event_id: int) -> set[int]:
    """Organizatör + onaylı katılımcılar. Etkinlik silindiyse boş küme döner."""
    organizer = await db.execute(
        select(Event.organizer_id).where(Event.id == event_id)
    )
    organizer_id = organizer.scalar_one_or_none()
    if organizer_id is None:
        return set()

    approved = await db.execute(
        select(EventParticipant.user_id).where(
            EventParticipant.event_id == event_id,
            EventParticipant.status == ParticipationStatus.APPROVED,
        )
    )
    return {organizer_id, *approved.scalars().all()}

def _clamp_limit(limit: int) -> int:
    return max(1, min(limit, MAX_HISTORY_LIMIT))


# --------------------------------------------------------------------------
# Direct messages
# --------------------------------------------------------------------------

async def send_direct_message(
    db: AsyncSession, sender: User, recipient_id: int, content: str
) -> DirectMessage:
    if recipient_id == sender.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot message yourself."
        )

    if await db.get(User, recipient_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found."
        )

    sender_blocked_recipient, recipient_blocked_sender = await block_state(
        db, sender.id, recipient_id
    )

    if sender_blocked_recipient:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You have blocked this user. Unblock them to send messages."
        )

    if not await can_direct_message(db, sender.id, recipient_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only message users who share an event with you."
        )

    # Ghost block: the blocked sender gets a normal success response, but the
    # message is flagged so the recipient never sees it.
    message = DirectMessage(
        sender_id=sender.id,
        recipient_id=recipient_id,
        content=content,
        is_ghosted=recipient_blocked_sender,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def get_direct_history(
    db: AsyncSession,
    user: User,
    other_id: int,
    limit: int = DEFAULT_HISTORY_LIMIT,
    before_id: int | None = None,
) -> list[DirectMessage]:
    if await db.get(User, other_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found."
        )

    user_blocked_other, _ = await block_state(db, user.id, other_id)
    if user_blocked_other:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You have blocked this user."
        )

    stmt = select(DirectMessage).where(
        or_(
            and_(DirectMessage.sender_id == user.id, DirectMessage.recipient_id == other_id),
            and_(DirectMessage.sender_id == other_id, DirectMessage.recipient_id == user.id),
        ),
        # ghosted messages are only ever visible to their own sender
        or_(DirectMessage.is_ghosted.is_(False), DirectMessage.sender_id == user.id),
    )

    if before_id is not None:
        stmt = stmt.where(DirectMessage.id < before_id)

    stmt = stmt.order_by(DirectMessage.id.desc()).limit(_clamp_limit(limit))
    result = await db.execute(stmt)
    return list(reversed(result.scalars().all()))


# --------------------------------------------------------------------------
# Event (group) messages
# --------------------------------------------------------------------------

async def send_event_message(
    db: AsyncSession, sender: User, event_id: int, content: str
) -> EventMessage:
    await require_event_member(db, event_id, sender.id)

    message = EventMessage(
        event_id=event_id,
        sender_id=sender.id,
        content=content,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def get_event_history(
    db: AsyncSession,
    user: User,
    event_id: int,
    limit: int = DEFAULT_HISTORY_LIMIT,
    before_id: int | None = None,
) -> list[EventMessage]:
    await require_event_member(db, event_id, user.id)

    hidden = await hidden_user_ids(db, user.id)

    stmt = select(EventMessage).where(EventMessage.event_id == event_id)

    if hidden:
        stmt = stmt.where(EventMessage.sender_id.not_in(hidden))

    if before_id is not None:
        stmt = stmt.where(EventMessage.id < before_id)

    stmt = stmt.order_by(EventMessage.id.desc()).limit(_clamp_limit(limit))
    result = await db.execute(stmt)
    return list(reversed(result.scalars().all()))

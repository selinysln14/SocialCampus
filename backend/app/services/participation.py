from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone

from app.models.club import Club, ClubStatus
from app.models.event import Event, EventJoinMode
from app.models.participation import EventParticipant, ParticipationStatus
from app.models.user import User
from app.schemas.event import ClubEventCreate, EventCreate, EventUpdate
from app.services.blocking import block_state, hidden_user_ids
from app.services.clubs import get_visible_club_or_404
from app.services.event_privacy import ensure_age_allowed
from app.services.notifications import (
    dispatch_new_event_notifications,
    dispatch_participation_notification,
)
from app.services.visibility import visible_events_for


async def create_event_for_actor(
    db: AsyncSession,
    current_user: User,
    event_data: EventCreate | ClubEventCreate,
    *,
    club_id_override: int | None = None,
) -> Event:
    payload = event_data.model_dump()
    club_id = (
        club_id_override
        if club_id_override is not None
        else payload.pop("club_id", None)
    )
    payload.pop("club_id", None)

    if club_id is not None:
        club = await db.get(Club, club_id)
        if club is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Club not found.",
            )
        if club.owner_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the club owner can create events for this club.",
            )
        if club.status != ClubStatus.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Club must be approved by an admin before creating events.",
            )

    event = Event(
        **payload,
        organizer_id=current_user.id,
        club_id=club_id,
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)

    await dispatch_new_event_notifications(db, event.id)
    return event


async def list_club_events(
    db: AsyncSession, club_id: int, current_user: User | None = None
) -> list[Event]:
    await get_visible_club_or_404(db, club_id, current_user)

    if current_user is None:
        stmt = select(Event).where(Event.club_id == club_id)
    else:
        stmt = visible_events_for(current_user).where(Event.club_id == club_id)

    # Gizlilik: kesin saate değil, kampüs saatine göre güne göre sırala
    stmt = stmt.order_by(
        func.date(func.timezone("Europe/Istanbul", Event.start_time)),
        Event.id,
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def _get_event_for_update(db: AsyncSession, event_id: int) -> Event | None:
    """Etkinlik satırını transaction bitene kadar kilitler.

    Aynı etkinlik için eşzamanlı katılma/onaylama istekleri sırayla çalışır,
    böylece kontenjan kontrolü ile onay tek bir atomik işlem gibi davranır.
    """
    result = await db.execute(
        select(Event)
        .where(Event.id == event_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return result.scalar_one_or_none()


async def _count_approved_participants(db: AsyncSession, event_id: int) -> int:
    result = await db.execute(
        select(func.count(EventParticipant.id)).where(
            EventParticipant.event_id == event_id,
            EventParticipant.status == ParticipationStatus.APPROVED,
        )
    )
    return int(result.scalar_one())

def _ensure_event_not_ended(event: Event) -> None:
    if event.end_time <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=409,
            detail="This event has already ended.",
        )

async def update_event_for_actor(
    db: AsyncSession,
    current_user: User,
    event_id: int,
    event_data: EventUpdate,
) -> Event:

    event = await _get_event_for_update(db, event_id)

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found",
        )

    if event.organizer_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You can only update your own events",
        )

    approved_count = await _count_approved_participants(
        db, event.id
    )

    if event_data.capacity < approved_count:
        raise HTTPException(
            status_code=409,
            detail="Capacity cannot be lower than the number of approved participants.",
        )

    for key, value in event_data.model_dump().items():
        setattr(event, key, value)

    await db.commit()
    await db.refresh(event)

    return event

async def join_event(
    db: AsyncSession, current_user: User, event_id: int
) -> EventParticipant:
    event = await _get_event_for_update(db, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    if event.organizer_id != current_user.id and any(
        await block_state(db, current_user.id, event.organizer_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    if event.organizer_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Event organizer is already part of this event.",
        )

    _ensure_event_not_ended(event)
    ensure_age_allowed(current_user, event)

    existing_res = await db.execute(
        select(EventParticipant).where(
            EventParticipant.event_id == event.id,
            EventParticipant.user_id == current_user.id,
        )
    )
    existing = existing_res.scalar_one_or_none()
    if existing is not None:
        if existing.status == ParticipationStatus.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You have already joined this event.",
            )
        if existing.status == ParticipationStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Your participation request is already pending.",
            )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your participation request for this event was rejected.",
        )

    approved_count = await _count_approved_participants(db, event.id)
    if approved_count >= event.capacity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Event has reached maximum capacity.",
        )

    initial_status = (
        ParticipationStatus.APPROVED
        if event.join_mode == EventJoinMode.OPEN
        else ParticipationStatus.PENDING
    )

    participant = EventParticipant(
        event_id=event.id,
        user_id=current_user.id,
        status=initial_status,
    )
    db.add(participant)
    await db.commit()
    await db.refresh(participant)

    if initial_status == ParticipationStatus.PENDING:
        await dispatch_participation_notification(
            db,
            event_id=event.id,
            recipient_id=event.organizer_id,
            actor_id=current_user.id,
            action="request",
        )

    return participant


async def review_participation_request(
    db: AsyncSession,
    organizer: User,
    event_id: int,
    participant_user_id: int,
    *,
    approve: bool,
) -> EventParticipant:
    event = await _get_event_for_update(db, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    if event.organizer_id != organizer.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the event organizer can review participation requests.",
        )

    result = await db.execute(
        select(EventParticipant).where(
            EventParticipant.event_id == event.id,
            EventParticipant.user_id == participant_user_id,
        )
    )
    participant = result.scalar_one_or_none()
    if participant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Participation request not found.",
        )
    if approve:
        if participant.status != ParticipationStatus.APPROVED:
            _ensure_event_not_ended(event)
            if any(await block_state(
                db, organizer.id, participant_user_id
            )):
                raise HTTPException(
                    status_code=403,
                    detail="Cannot approve a participant when a block exists.",
                )

            participant_user = await db.get(User, participant_user_id)

            if participant_user is None:
                raise HTTPException(
                    status_code=404,
                    detail="User not found",
                )

            ensure_age_allowed(participant_user, event)

            approved_count = await _count_approved_participants(db, event.id)
            if approved_count >= event.capacity:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Event has reached maximum capacity.",
                )
            participant.status = ParticipationStatus.APPROVED
            await db.commit()
            await db.refresh(participant)
            await dispatch_participation_notification(
                db,
                event_id=event.id,
                recipient_id=participant_user_id,
                actor_id=organizer.id,
                action="approved",
            )
    else:
        if participant.status != ParticipationStatus.REJECTED:
            participant.status = ParticipationStatus.REJECTED
            await db.commit()
            await db.refresh(participant)
            await dispatch_participation_notification(
                db,
                event_id=event.id,
                recipient_id=participant_user_id,
                actor_id=organizer.id,
                action="rejected",
            )

    return participant


async def leave_event(
    db: AsyncSession, current_user: User, event_id: int
) -> None:
    event = await _get_event_for_update(db, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    result = await db.execute(
        select(EventParticipant).where(
            EventParticipant.event_id == event.id,
            EventParticipant.user_id == current_user.id,
        )
    )
    participant = result.scalar_one_or_none()
    if participant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="You are not a participant of this event.",
        )

    if participant.status == ParticipationStatus.REJECTED:
        raise HTTPException(
            status_code=403,
            detail="Rejected participation cannot be withdrawn.",
        )
    await db.delete(participant)
    await db.commit()


async def list_event_participants(
    db: AsyncSession,
    current_user: User,
    event_id: int,
    status_filter: str | None = None,
) -> list[EventParticipant]:
    event = await db.get(Event, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    if event.organizer_id != current_user.id and any(
        await block_state(db, current_user.id, event.organizer_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    stmt = select(EventParticipant).where(EventParticipant.event_id == event.id)

    if event.organizer_id == current_user.id:
        if status_filter is not None:
            stmt = stmt.where(EventParticipant.status == status_filter)
    else:
        stmt = stmt.where(EventParticipant.status == ParticipationStatus.APPROVED)
        hidden = await hidden_user_ids(db, current_user.id)
        if hidden:
            stmt = stmt.where(EventParticipant.user_id.not_in(hidden))

    stmt = stmt.order_by(EventParticipant.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.event import Event
from app.schemas.event import (
    EventCreate,
    EventParticipantResponse,
    EventResponse,
    EventUpdate,
)
from app.models.user import User
from app.dependencies import get_current_user, get_optional_user
from app.services.blocking import block_state
from app.services.participation import (
    create_event_for_actor,
    join_event,
    leave_event,
    list_event_participants,
    review_participation_request,
)
from app.services.visibility import visible_events_for
router = APIRouter(
    prefix="/events",
    tags=["Events"]
)


@router.get("", response_model=list[EventResponse])
async def get_events(
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user)
):
    # Anonymous callers see everything (unchanged); authenticated callers
    # don't see events of users they blocked / who blocked them.
    if current_user is None:
        stmt = select(Event)
    else:
        stmt = visible_events_for(current_user)

    result = await db.execute(stmt)
    return result.scalars().all()

@router.get("/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user)
):
    event = await db.get(Event, event_id)

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    # ghost-block: a blocked relation looks exactly like a missing event
    if current_user is not None and event.organizer_id != current_user.id:
        if any(await block_state(db, current_user.id, event.organizer_id)):
            raise HTTPException(
                status_code=404,
                detail="Event not found"
            )

    return event

@router.post("", response_model=EventResponse, status_code=201)
async def create_event(
    event_data: EventCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    return await create_event_for_actor(db, current_user, event_data)

@router.put("/{event_id}", response_model=EventResponse)
async def update_event(
    event_id: int,
    event_data: EventUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    event = await db.get(Event, event_id)

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    if event.organizer_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You can only update your own events"
        )

    for key, value in event_data.model_dump().items():
        setattr(event, key, value)

    await db.commit()
    await db.refresh(event)

    return event

@router.delete("/{event_id}", status_code=204)
async def delete_event(
    event_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    event = await db.get(Event, event_id)

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    if event.organizer_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You can only delete your own events"
        )

    await db.delete(event)
    await db.commit()


@router.post(
    "/{event_id}/join",
    response_model=EventParticipantResponse,
    status_code=201,
)
async def join_an_event(
    event_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Join an event ('approved' immediately in open mode, 'pending' in request mode)."""
    return await join_event(db, current_user, event_id)


@router.delete("/{event_id}/leave", status_code=204)
async def leave_an_event(
    event_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Leave an event or cancel a pending participation request."""
    await leave_event(db, current_user, event_id)
    return Response(status_code=204)


@router.get(
    "/{event_id}/participants",
    response_model=list[EventParticipantResponse],
)
async def get_event_participants(
    event_id: int,
    status: Literal["pending", "approved", "rejected"] | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List participants (organizer can filter pending/rejected; others see approved)."""
    return await list_event_participants(
        db, current_user, event_id, status_filter=status
    )


@router.post(
    "/{event_id}/participants/{user_id}/approve",
    response_model=EventParticipantResponse,
)
async def approve_event_participant(
    event_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Approve a pending join request (event organizer only)."""
    return await review_participation_request(
        db, current_user, event_id, user_id, approve=True
    )


@router.post(
    "/{event_id}/participants/{user_id}/reject",
    response_model=EventParticipantResponse,
)
async def reject_event_participant(
    event_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Reject a join request (event organizer only)."""
    return await review_participation_request(
        db, current_user, event_id, user_id, approve=False
    )
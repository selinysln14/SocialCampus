from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user, get_optional_user
from app.models.event import Event
from app.models.user import User
from app.schemas.event import (
    EventCreate,
    EventFeedPrivate,
    EventFeedPublic,
    EventParticipantResponse,
    EventPrivate,
    EventPublic,
    EventUpdate,
)
from app.services.blocking import block_state
from app.services.event_privacy import (
    detail_access,
    present_event,
    present_events,
    to_private,
    to_public,
)
from app.services.feed import build_feed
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


@router.get("", response_model=list[EventPrivate | EventPublic])
async def get_events(
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user)
):
    # Anonymous callers see everything (public view); authenticated callers
    # don't see events of users they blocked / who blocked them.
    if current_user is None:
        stmt = select(Event)
    else:
        stmt = visible_events_for(current_user)

    result = await db.execute(stmt)
    return await present_events(db, current_user, list(result.scalars().all()))


@router.get("/feed", response_model=list[EventFeedPrivate | EventFeedPublic])
async def get_event_feed(
    q: str | None = Query(None, max_length=100),
    category: str | None = Query(None, max_length=100),
    tags: list[str] | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    join_mode: Literal["open", "request"] | None = Query(None),
    include_past: bool = Query(False),
    sort: Literal["relevance", "date"] = Query("relevance"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    """Filtrelenmiş, ilgi alanına göre sıralanmış ve gizlilik uygulanmış feed."""
    items = await build_feed(
        db,
        current_user,
        q=q,
        category=category,
        tags=tags,
        date_from=date_from,
        date_to=date_to,
        join_mode=join_mode,
        include_past=include_past,
        sort=sort,
        limit=limit,
        offset=offset,
    )

    allowed = await detail_access(db, current_user, [e for e, _, _ in items])

    feed: list[EventFeedPrivate | EventFeedPublic] = []
    for event, score, matched in items:
        if event.id in allowed:
            feed.append(EventFeedPrivate(
                **to_private(event).model_dump(),
                match_score=score,
                matched_tags=matched,
            ))
        else:
            feed.append(EventFeedPublic(
                **to_public(event).model_dump(),
                match_score=score,
                matched_tags=matched,
            ))
    return feed


@router.get("/{event_id}", response_model=EventPrivate | EventPublic)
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

    return await present_event(db, current_user, event)


@router.post("", response_model=EventPrivate, status_code=201)
async def create_event(
    event_data: EventCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    event = await create_event_for_actor(db, current_user, event_data)
    return to_private(event)  # organizatör kendi etkinliğinin tamamını görür


@router.put("/{event_id}", response_model=EventPrivate)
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

    return to_private(event)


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
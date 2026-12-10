from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.event import Event
from app.schemas.event import EventResponse
from app.models.user import User
from app.schemas.event import EventCreate
from app.schemas.event import EventUpdate
from app.dependencies import get_current_user, get_optional_user
from app.services.blocking import block_state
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
    event = Event(
        **event_data.model_dump(),
        organizer_id=current_user.id
    )

    db.add(event)
    await db.commit()
    await db.refresh(event)

    return event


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

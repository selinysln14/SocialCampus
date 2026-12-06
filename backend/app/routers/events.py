from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.event import Event
from app.schemas.event import EventResponse
from app.models.user import User
from app.schemas.event import EventCreate
from app.schemas.event import EventUpdate
router = APIRouter(
    prefix="/events",
    tags=["Events"]
)


@router.get("", response_model=list[EventResponse])
async def get_events(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Event))
    return result.scalars().all()

@router.get("/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: int,
    db: AsyncSession = Depends(get_db)
):
    event = await db.get(Event, event_id)

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    return event

@router.post("", response_model=EventResponse, status_code=201)
async def create_event(
    event_data: EventCreate,
    organizer_id: int,
    db: AsyncSession = Depends(get_db)
):
    user = await db.get(User, organizer_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Organizer not found"
        )

    event = Event(
        **event_data.model_dump(),
        organizer_id=organizer_id
    )

    db.add(event)
    await db.commit()
    await db.refresh(event)

    return event

@router.put("/{event_id}", response_model=EventResponse)
async def update_event(
    event_id: int,
    event_data: EventUpdate,
    db: AsyncSession = Depends(get_db)
):
    event = await db.get(Event, event_id)

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    for key, value in event_data.model_dump().items():
        setattr(event, key, value)

    await db.commit()
    await db.refresh(event)

    return event
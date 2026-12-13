from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import String, cast, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.event import Event
from app.models.user import User
from app.schemas.event import EventPrivate, EventPublic
from app.services.event_privacy import (
    CAMPUS_TZ,
    age_filter_clause,
    day_start_utc,
    present_events,
)
from app.services.visibility import visible_events_for

router = APIRouter(tags=["Discovery"])

# Gizlilik: sıralama kesin saate değil kampüs saatine göre GÜNE göre
LOCAL_DAY = func.date(func.timezone("Europe/Istanbul", Event.start_time))


@router.get("/feed", response_model=list[EventPrivate | EventPublic])
async def get_feed(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Upcoming events by day. Blocked users hidden, privacy and age rules applied."""
    today = datetime.now(CAMPUS_TZ).date()
    stmt = visible_events_for(current_user).where(
        Event.start_time >= day_start_utc(today)
    )

    age_clause = age_filter_clause(current_user)
    if age_clause is not None:
        stmt = stmt.where(age_clause)

    stmt = stmt.order_by(LOCAL_DAY, Event.id).limit(limit).offset(offset)
    events = list((await db.execute(stmt)).scalars().all())
    return await present_events(db, current_user, events)


@router.get("/search", response_model=list[EventPrivate | EventPublic])
async def search_events(
    q: str = Query(min_length=1, max_length=100),
    category: str | None = Query(None, max_length=100),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Search by title, description, area or tag. Exact location is never searched."""
    stmt = visible_events_for(current_user).where(
        or_(
            Event.title.icontains(q, autoescape=True),
            Event.description.icontains(q, autoescape=True),
            Event.area.icontains(q, autoescape=True),
            cast(Event.tags, String).icontains(q, autoescape=True),
        )
    )

    if category is not None:
        stmt = stmt.where(Event.category == category)

    age_clause = age_filter_clause(current_user)
    if age_clause is not None:
        stmt = stmt.where(age_clause)

    stmt = stmt.order_by(LOCAL_DAY, Event.id).limit(limit).offset(offset)
    events = list((await db.execute(stmt)).scalars().all())
    return await present_events(db, current_user, events)
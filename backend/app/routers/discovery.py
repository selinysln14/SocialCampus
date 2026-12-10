from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import String, cast, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.event import Event
from app.models.user import User
from app.schemas.event import EventResponse
from app.services.visibility import visible_events_for

router = APIRouter(tags=["Discovery"])


@router.get("/feed", response_model=list[EventResponse])
async def get_feed(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Upcoming events, soonest first. Events from blocked users are hidden."""
    stmt = (
        visible_events_for(current_user)
        .where(Event.end_time > datetime.now(timezone.utc))
        .order_by(Event.start_time, Event.id)
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/search", response_model=list[EventResponse])
async def search_events(
    q: str = Query(min_length=1, max_length=100),
    category: str | None = Query(None, max_length=100),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Search events by title, description or tag. Events from blocked users are hidden."""
    stmt = visible_events_for(current_user).where(
        or_(
            Event.title.icontains(q, autoescape=True),
            Event.description.icontains(q, autoescape=True),
            cast(Event.tags, String).icontains(q, autoescape=True),
        )
    )

    if category is not None:
        stmt = stmt.where(Event.category == category)

    stmt = stmt.order_by(Event.start_time, Event.id).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return result.scalars().all()

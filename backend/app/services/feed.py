from datetime import date, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.user import User
from app.services.event_privacy import (
    CAMPUS_TZ,
    age_filter_clause,
    day_start_utc,
    local_date,
)
from app.services.visibility import visible_events_for


def _normalize(values) -> set[str]:
    return {
        v.strip().lower()
        for v in (values or [])
        if isinstance(v, str) and v.strip()
    }


async def build_feed(
    db: AsyncSession,
    current_user: User | None,
    *,
    q: str | None = None,
    category: str | None = None,
    tags: list[str] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    join_mode: str | None = None,
    include_past: bool = False,
    sort: str = "relevance",
    limit: int = 20,
    offset: int = 0,
) -> list[tuple[Event, int, list[str]]]:
    stmt = visible_events_for(current_user) if current_user else select(Event)

    # Gizlilik: zaman filtreleri GÜN hassasiyetinde, saat tahmin edilemesin
    if not include_past:
        today = datetime.now(CAMPUS_TZ).date()
        stmt = stmt.where(Event.start_time >= day_start_utc(today))
    if date_from:
        stmt = stmt.where(Event.start_time >= day_start_utc(date_from))
    if date_to:
        stmt = stmt.where(
            Event.start_time < day_start_utc(date_to + timedelta(days=1))
        )

    if category:
        stmt = stmt.where(func.lower(Event.category) == category.strip().lower())

    if q and q.strip():
        term = q.strip()
        # Gizlilik: kesin adres (location) aramaya DAHİL DEĞİL, sadece area
        stmt = stmt.where(or_(
            Event.title.icontains(term, autoescape=True),
            Event.description.icontains(term, autoescape=True),
            Event.area.icontains(term, autoescape=True),
        ))

    if join_mode:
        stmt = stmt.where(Event.join_mode == join_mode)

    age_clause = age_filter_clause(current_user)
    if age_clause is not None:
        stmt = stmt.where(age_clause)

    events = (await db.execute(stmt)).scalars().all()

    wanted_tags = _normalize(tags)
    interests = _normalize(current_user.interests) if current_user else set()

    items: list[tuple[Event, int, list[str]]] = []
    for event in events:
        event_tags = _normalize(event.tags)
        if wanted_tags and not (wanted_tags & event_tags):
            continue
        matched = sorted(interests & event_tags)
        items.append((event, len(matched), matched))

    # Gizlilik: sıralama kesin saate değil GÜNE göre
    if sort == "relevance" and current_user is not None:
        items.sort(key=lambda it: (-it[1], local_date(it[0].start_time), it[0].id))
    else:
        items.sort(key=lambda it: (local_date(it[0].start_time), it[0].id))

    return items[offset: offset + limit]
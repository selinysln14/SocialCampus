from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.user import User
from app.services.visibility import visible_events_for


def _normalize(values) -> set[str]:
    """Etiketleri karşılaştırma için küçük harfe çevirir, boşlukları temizler."""
    return {
        v.strip().lower()
        for v in (values or [])
        if isinstance(v, str) and v.strip()
    }


def _as_utc(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


async def build_feed(
    db: AsyncSession,
    current_user: User | None,
    *,
    q: str | None = None,
    category: str | None = None,
    tags: list[str] | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    join_mode: str | None = None,
    include_past: bool = False,
    sort: str = "relevance",
    limit: int = 20,
    offset: int = 0,
) -> list[tuple[Event, int, list[str]]]:
    """(etkinlik, match_score, ortak_etiketler) listesi döndürür."""

    # 1) Görünürlük: giriş yapan kullanıcı engellediği/engellendiği kişileri görmez
    stmt = visible_events_for(current_user) if current_user else select(Event)

    # 2) Veritabanında yapılan filtreler
    if not include_past:
        stmt = stmt.where(Event.end_time >= datetime.now(timezone.utc))
    if category:
        stmt = stmt.where(func.lower(Event.category) == category.strip().lower())
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(
            Event.title.ilike(pattern),
            Event.description.ilike(pattern),
            Event.location.ilike(pattern),
        ))
    if date_from:
        stmt = stmt.where(Event.start_time >= _as_utc(date_from))
    if date_to:
        stmt = stmt.where(Event.start_time <= _as_utc(date_to))
    if join_mode:
        stmt = stmt.where(Event.join_mode == join_mode)

    events = (await db.execute(stmt)).scalars().all()

    # 3) Etiket filtresi + matching puanı
    wanted_tags = _normalize(tags)
    interests = _normalize(current_user.interests) if current_user else set()

    items: list[tuple[Event, int, list[str]]] = []
    for event in events:
        event_tags = _normalize(event.tags)
        if wanted_tags and not (wanted_tags & event_tags):
            continue  # istenen etiketlerden hiçbiri yoksa ele
        matched = sorted(interests & event_tags)
        items.append((event, len(matched), matched))

    # 4) Sıralama: önce ortak ilgi alanı sayısı, sonra tarih
    if sort == "relevance" and current_user is not None:
        items.sort(key=lambda it: (-it[1], it[0].start_time, it[0].id))
    else:
        items.sort(key=lambda it: (it[0].start_time, it[0].id))

    return items[offset: offset + limit]
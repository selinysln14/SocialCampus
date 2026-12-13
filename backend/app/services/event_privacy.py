from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.participation import EventParticipant, ParticipationStatus
from app.models.user import User
from app.schemas.event import EventPrivate, EventPublic

CAMPUS_TZ = ZoneInfo("Europe/Istanbul")


# ---------- Tarih yardımcıları ----------

def local_date(dt: datetime) -> date:
    return dt.astimezone(CAMPUS_TZ).date()


def day_start_utc(d: date) -> datetime:
    """Kampüs saatine göre bir günün başlangıcı (UTC olarak)."""
    return datetime.combine(d, time.min, tzinfo=CAMPUS_TZ).astimezone(timezone.utc)


# ---------- Görünümler (beyaz liste: sadece burada yazılan alanlar gider) ----------

def to_public(event: Event) -> EventPublic:
    return EventPublic(
        id=event.id,
        title=event.title,
        description=event.description,
        category=event.category,
        tags=event.tags or [],
        capacity=event.capacity,
        join_mode=event.join_mode,
        area=event.area,
        start_date=local_date(event.start_time),
        age_min=event.age_min,
        age_max=event.age_max,
        organizer_id=event.organizer_id,
        club_id=event.club_id,
        created_at=event.created_at,
    )


def to_private(event: Event) -> EventPrivate:
    return EventPrivate(
        **to_public(event).model_dump(exclude={"details_visible"}),
        location=event.location,
        latitude=event.latitude,
        longitude=event.longitude,
        start_time=event.start_time,
        end_time=event.end_time,
    )


# ---------- Kim kesin detayı görebilir ----------

async def detail_access(
    db: AsyncSession, user: User | None, events: list[Event]
) -> set[int]:
    """Kullanıcının kesin detaylarını görebileceği etkinlik ID'leri."""
    if user is None or not events:
        return set()

    own = {e.id for e in events if e.organizer_id == user.id}
    others = [e.id for e in events if e.id not in own]
    if not others:
        return own

    result = await db.execute(
        select(EventParticipant.event_id).where(
            EventParticipant.user_id == user.id,
            EventParticipant.status == ParticipationStatus.APPROVED,
            EventParticipant.event_id.in_(others),
        )
    )
    return own | set(result.scalars().all())


async def present_events(
    db: AsyncSession, user: User | None, events: list[Event]
) -> list[EventPrivate | EventPublic]:
    allowed = await detail_access(db, user, events)
    return [to_private(e) if e.id in allowed else to_public(e) for e in events]


async def present_event(
    db: AsyncSession, user: User | None, event: Event
) -> EventPrivate | EventPublic:
    return (await present_events(db, user, [event]))[0]


# ---------- Yaş ----------

def age_on(birth_date: date, today: date) -> int:
    had_birthday = (today.month, today.day) >= (birth_date.month, birth_date.day)
    return today.year - birth_date.year - (0 if had_birthday else 1)


def user_age(user: User | None) -> int | None:
    if user is None or user.birth_date is None:
        return None
    return age_on(user.birth_date, datetime.now(CAMPUS_TZ).date())


def age_filter_clause(user: User | None):
    """Feed için: kullanıcının yaşına uymayan etkinlikleri eleyen koşul."""
    age = user_age(user)
    if age is None:
        return None  # anonim veya doğum tarihi yok -> filtre yok
    return or_(
        Event.organizer_id == user.id,  # kendi etkinliğini her zaman görür
        and_(
            or_(Event.age_min.is_(None), Event.age_min <= age),
            or_(Event.age_max.is_(None), Event.age_max >= age),
        ),
    )


def ensure_age_allowed(user: User, event: Event) -> None:
    if event.age_min is None and event.age_max is None:
        return
    age = user_age(user)
    if age is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add your birth date to your profile to join age-restricted events.",
        )
    if (event.age_min is not None and age < event.age_min) or (
        event.age_max is not None and age > event.age_max
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not meet the age requirement for this event.",
        )
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.models.club import Club, ClubStatus
from app.models.event import Event
from app.models.notification import Notification, NotificationType
from app.models.participation import EventParticipant, ParticipationStatus
from app.models.user import User
from app.services.clubs import approve_club, reject_club
from app.services.notifications import (
    _create_new_follower_notification_async,
    _create_participation_notification_async,
)


def _user(prefix: str, s: str) -> User:
    return User(
        first_name=prefix, last_name="Test",
        email=f"{prefix}_{s}@test.com", password_hash="x",
    )


def _event(organizer_id: int, club_id: int | None, title: str, days: int) -> Event:
    start = datetime.now(timezone.utc) + timedelta(days=days)
    return Event(
        title=title, description="Club test", location="Campus",
        category="test", start_time=start, end_time=start + timedelta(hours=2),
        capacity=10, organizer_id=organizer_id, club_id=club_id,
    )


async def _setup(db_session, status=ClubStatus.PENDING):
    s = uuid.uuid4().hex[:8]
    admin, owner = _user("admin", s), _user("owner", s)
    db_session.add_all([admin, owner])
    await db_session.flush()

    club = Club(
        name=f"club-{s}", description="Test club",
        owner_id=owner.id, status=status,
    )
    db_session.add(club)
    await db_session.flush()
    return s, admin, owner, club


async def _count(db_session, **filters) -> int:
    stmt = select(func.count(Notification.id))
    for column, value in filters.items():
        stmt = stmt.where(getattr(Notification, column) == value)
    return (await db_session.execute(stmt)).scalar_one()


# ---- idempotent approve / reject ---------------------------------------------

@pytest.mark.asyncio
async def test_approving_twice_sends_one_notification(db_session):
    s, admin, owner, club = await _setup(db_session)

    await approve_club(db_session, admin, club.id)
    await approve_club(db_session, admin, club.id)

    assert await _count(
        db_session, recipient_id=owner.id, club_id=club.id,
        notification_type=NotificationType.CLUB_APPROVED,
    ) == 1


@pytest.mark.asyncio
async def test_rejecting_twice_sends_one_notification(db_session):
    s, admin, owner, club = await _setup(db_session)

    await reject_club(db_session, admin, club.id)
    await reject_club(db_session, admin, club.id)

    assert await _count(
        db_session, recipient_id=owner.id, club_id=club.id,
        notification_type=NotificationType.CLUB_REJECTED,
    ) == 1


@pytest.mark.asyncio
async def test_real_status_changes_are_each_notified(db_session):
    s, admin, owner, club = await _setup(db_session)

    await approve_club(db_session, admin, club.id)
    await reject_club(db_session, admin, club.id)
    await approve_club(db_session, admin, club.id)

    assert await _count(
        db_session, recipient_id=owner.id, club_id=club.id,
        notification_type=NotificationType.CLUB_APPROVED,
    ) == 2
    assert await _count(
        db_session, recipient_id=owner.id, club_id=club.id,
        notification_type=NotificationType.CLUB_REJECTED,
    ) == 1


# ---- c1: rejecting an approved club ------------------------------------------

@pytest.mark.asyncio
async def test_rejecting_approved_club_cancels_only_future_events(db_session):
    s, admin, owner, club = await _setup(db_session, status=ClubStatus.APPROVED)
    member, waiting = _user("member", s), _user("waiting", s)
    db_session.add_all([member, waiting])
    await db_session.flush()

    future = _event(owner.id, club.id, f"future-{s}", days=2)
    past = _event(owner.id, club.id, f"past-{s}", days=-2)
    db_session.add_all([future, past])
    await db_session.flush()
    future_id, past_id = future.id, past.id

    db_session.add_all([
        EventParticipant(event_id=future_id, user_id=member.id,
                         status=ParticipationStatus.APPROVED),
        EventParticipant(event_id=future_id, user_id=waiting.id,
                         status=ParticipationStatus.PENDING),
    ])
    await db_session.flush()

    await reject_club(db_session, admin, club.id)

    remaining = set((await db_session.execute(
        select(Event.id).where(Event.id.in_([future_id, past_id]))
    )).scalars().all())
    assert remaining == {past_id}

    for user in (member, waiting):
        assert await _count(
            db_session, recipient_id=user.id,
            notification_type=NotificationType.EVENT_CANCELLED,
        ) == 1

    assert await _count(
        db_session, recipient_id=owner.id,
        notification_type=NotificationType.CLUB_REJECTED,
    ) == 1


# ---- retry safety -----------------------------------------------------------

@pytest.mark.asyncio
async def test_participation_notification_not_duplicated_on_retry(db_session):
    s, admin, owner, club = await _setup(db_session)
    member = _user("member", s)
    db_session.add(member)
    await db_session.flush()
    event = _event(owner.id, None, f"event-{s}", days=1)
    db_session.add(event)
    await db_session.flush()

    for _ in range(2):  # first run + retry
        await _create_participation_notification_async(
            db_session, event.id, member.id, owner.id, "approved"
        )
    assert await _count(
        db_session, recipient_id=member.id, event_id=event.id,
        notification_type=NotificationType.PARTICIPATION_APPROVED,
    ) == 1

    # a different outcome is still delivered
    await _create_participation_notification_async(
        db_session, event.id, member.id, owner.id, "rejected"
    )
    assert await _count(
        db_session, recipient_id=member.id, event_id=event.id,
        notification_type=NotificationType.PARTICIPATION_REJECTED,
    ) == 1


@pytest.mark.asyncio
async def test_follower_notification_not_duplicated_on_retry(db_session):
    s, admin, owner, club = await _setup(db_session)
    follower = _user("follower", s)
    db_session.add(follower)
    await db_session.flush()

    for _ in range(2):  # first run + retry
        await _create_new_follower_notification_async(
            db_session, owner.id, follower.id, club.id
        )
    assert await _count(
        db_session, recipient_id=owner.id, club_id=club.id,
        notification_type=NotificationType.NEW_FOLLOWER,
    ) == 1
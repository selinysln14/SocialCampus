import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.schemas.event import EventUpdate
from app.config import settings
from app.models.event import Event, EventJoinMode
from app.models.participation import EventParticipant, ParticipationStatus
from app.models.user import User
from app.services import participation as participation_service


async def _no_notification(*args, **kwargs):
    return None


@pytest.mark.asyncio
async def test_concurrent_approvals_do_not_exceed_capacity(monkeypatch):
    """Kapasitesi 1 olan etkinliğe iki onay aynı anda gelirse sadece biri kabul edilmeli."""
    monkeypatch.setattr(
        participation_service,
        "dispatch_participation_notification",
        _no_notification,
    )

    # Her oturum kendi bağlantısını kullanır -> gerçek eşzamanlılık
    engine = create_async_engine(settings.DATABASE_URL)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    suffix = uuid.uuid4().hex[:8]
    user_ids: list[int] = []
    event_id: int | None = None

    try:
        # --- Hazırlık: organizatör, 2 kullanıcı, kapasitesi 1 olan etkinlik, 2 bekleyen istek
        async with Session() as setup:
            organizer = User(first_name="Org", last_name="Test",
                             email=f"org_{suffix}@test.com", password_hash="x")
            alice = User(first_name="Alice", last_name="Test",
                         email=f"alice_{suffix}@test.com", password_hash="x")
            bob = User(first_name="Bob", last_name="Test",
                       email=f"bob_{suffix}@test.com", password_hash="x")
            setup.add_all([organizer, alice, bob])
            await setup.flush()

            start = datetime.now(timezone.utc) + timedelta(days=1)
            event = Event(
                title="Concurrency test",
                description="Atomic accept test",
                location="Campus",
                category="test",
                start_time=start,
                end_time=start + timedelta(hours=2),
                capacity=1,
                organizer_id=organizer.id,
                join_mode=EventJoinMode.REQUEST,
            )
            setup.add(event)
            await setup.flush()

            setup.add_all([
                EventParticipant(event_id=event.id, user_id=alice.id,
                                 status=ParticipationStatus.PENDING),
                EventParticipant(event_id=event.id, user_id=bob.id,
                                 status=ParticipationStatus.PENDING),
            ])
            await setup.commit()

            user_ids = [organizer.id, alice.id, bob.id]
            event_id = event.id

        # --- İki onayı aynı anda, iki ayrı bağlantıdan gönder
        async def approve(user_id: int):
            async with Session() as session:
                return await participation_service.review_participation_request(
                    session, organizer, event_id, user_id, approve=True
                )

        results = await asyncio.gather(
            approve(alice.id), approve(bob.id), return_exceptions=True
        )

        successes = [r for r in results if isinstance(r, EventParticipant)]
        conflicts = [
            r for r in results
            if isinstance(r, HTTPException) and r.status_code == 409
        ]
        assert len(successes) == 1, results
        assert len(conflicts) == 1, results

        # --- Veritabanında da sadece 1 onaylı katılımcı olmalı
        async with Session() as check:
            approved = (await check.execute(
                select(EventParticipant).where(
                    EventParticipant.event_id == event_id,
                    EventParticipant.status == ParticipationStatus.APPROVED,
                )
            )).scalars().all()
        assert len(approved) == 1

    finally:
        # --- Temizlik: oluşturulan her şeyi sil
        async with Session() as cleanup:
            if event_id is not None:
                await cleanup.execute(
                    delete(EventParticipant).where(EventParticipant.event_id == event_id)
                )
                await cleanup.execute(delete(Event).where(Event.id == event_id))
            if user_ids:
                await cleanup.execute(delete(User).where(User.id.in_(user_ids)))
            await cleanup.commit()
        await engine.dispose()

@pytest.mark.asyncio
async def test_concurrent_capacity_update_and_join(monkeypatch):
    monkeypatch.setattr(
        participation_service,
        "dispatch_participation_notification",
        _no_notification,
    )

    engine = create_async_engine(settings.DATABASE_URL)
    Session = async_sessionmaker(
        engine, expire_on_commit=False
    )

    suffix = uuid.uuid4().hex[:8]
    user_ids = []
    event_id = None

    try:
        async with Session() as setup:
            organizer = User(
                first_name="Org",
                last_name="Test",
                email=f"org_{suffix}@test.com",
                password_hash="x",
            )

            alice = User(
                first_name="Alice",
                last_name="Test",
                email=f"alice_{suffix}@test.com",
                password_hash="x",
            )

            bob = User(
                first_name="Bob",
                last_name="Test",
                email=f"bob_{suffix}@test.com",
                password_hash="x",
            )

            setup.add_all([organizer, alice, bob])
            await setup.flush()

            start = datetime.now(timezone.utc) + timedelta(days=1)

            event = Event(
                title="Capacity test",
                description="Concurrent update and join",
                location="Campus",
                category="test",
                start_time=start,
                end_time=start + timedelta(hours=2),
                capacity=2,
                organizer_id=organizer.id,
                join_mode=EventJoinMode.OPEN,
            )

            setup.add(event)
            await setup.flush()

            setup.add(
                EventParticipant(
                    event_id=event.id,
                    user_id=alice.id,
                    status=ParticipationStatus.APPROVED,
                )
            )

            await setup.commit()

            user_ids = [organizer.id, alice.id, bob.id]
            event_id = event.id

        update_data = EventUpdate(
            title="Capacity test",
            description="Concurrent update and join",
            location="Campus",
            category="test",
            start_time=start,
            end_time=start + timedelta(hours=2),
            capacity=1,
            join_mode="open",
        )

        async def update_capacity():
            async with Session() as session:
                return await participation_service.update_event_for_actor(
                    session,
                    organizer,
                    event_id,
                    update_data,
                )

        async def join():
            async with Session() as session:
                return await participation_service.join_event(
                    session,
                    bob,
                    event_id,
                )

        results = await asyncio.gather(
            update_capacity(),
            join(),
            return_exceptions=True,
        )

        successes = [
            r for r in results
            if isinstance(r, (Event, EventParticipant))
        ]

        conflicts = [
            r for r in results
            if isinstance(r, HTTPException)
            and r.status_code == 409
        ]

        assert len(successes) == 1, results
        assert len(conflicts) == 1, results

        async with Session() as check:
            updated_event = await check.get(Event, event_id)

            approved = (
                await check.execute(
                    select(EventParticipant).where(
                        EventParticipant.event_id == event_id,
                        EventParticipant.status
                        == ParticipationStatus.APPROVED,
                    )
                )
            ).scalars().all()

            assert len(approved) <= updated_event.capacity

    finally:
        async with Session() as cleanup:
            if event_id is not None:
                await cleanup.execute(
                    delete(EventParticipant).where(
                        EventParticipant.event_id == event_id
                    )
                )

                await cleanup.execute(
                    delete(Event).where(Event.id == event_id)
                )

            if user_ids:
                await cleanup.execute(
                    delete(User).where(User.id.in_(user_ids))
                )

            await cleanup.commit()

        await engine.dispose()

@pytest.mark.asyncio
async def test_concurrent_leave_and_approval(monkeypatch):
    monkeypatch.setattr(
        participation_service,
        "dispatch_participation_notification",
        _no_notification,
    )

    engine = create_async_engine(settings.DATABASE_URL)
    Session = async_sessionmaker(
        engine, expire_on_commit=False
    )

    suffix = uuid.uuid4().hex[:8]
    user_ids = []
    event_id = None

    try:
        async with Session() as setup:
            organizer = User(
                first_name="Org",
                last_name="Test",
                email=f"org_{suffix}@test.com",
                password_hash="x",
            )

            member = User(
                first_name="Member",
                last_name="Test",
                email=f"member_{suffix}@test.com",
                password_hash="x",
            )

            setup.add_all([organizer, member])
            await setup.flush()

            start = datetime.now(timezone.utc) + timedelta(days=1)

            event = Event(
                title="Leave concurrency test",
                description="Concurrent leave and approval",
                location="Campus",
                category="test",
                start_time=start,
                end_time=start + timedelta(hours=2),
                capacity=10,
                organizer_id=organizer.id,
                join_mode=EventJoinMode.REQUEST,
            )

            setup.add(event)
            await setup.flush()

            setup.add(
                EventParticipant(
                    event_id=event.id,
                    user_id=member.id,
                    status=ParticipationStatus.PENDING,
                )
            )

            await setup.commit()

            user_ids = [organizer.id, member.id]
            event_id = event.id

        async def leave():
            async with Session() as session:
                return await participation_service.leave_event(
                    session, member, event_id
                )

        async def approve():
            async with Session() as session:
                return await participation_service.review_participation_request(
                    session,
                    organizer,
                    event_id,
                    member.id,
                    approve=True,
                )

        results = await asyncio.gather(
            leave(),
            approve(),
            return_exceptions=True,
        )

        # Leave must succeed.
        assert results[0] is None, results

        # Approval may succeed or return 404.
        approval = results[1]

        assert (
            isinstance(approval, EventParticipant)
            or (
                isinstance(approval, HTTPException)
                and approval.status_code == 404
            )
        ), results

        # Participation must no longer exist.
        async with Session() as check:
            result = await check.execute(
                select(EventParticipant).where(
                    EventParticipant.event_id == event_id,
                    EventParticipant.user_id == member.id,
                )
            )

            assert result.scalar_one_or_none() is None

    finally:
        async with Session() as cleanup:
            if event_id is not None:
                await cleanup.execute(
                    delete(EventParticipant).where(
                        EventParticipant.event_id == event_id
                    )
                )

                await cleanup.execute(
                    delete(Event).where(Event.id == event_id)
                )

            if user_ids:
                await cleanup.execute(
                    delete(User).where(User.id.in_(user_ids))
                )

            await cleanup.commit()

        await engine.dispose()        
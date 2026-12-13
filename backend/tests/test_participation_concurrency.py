import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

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
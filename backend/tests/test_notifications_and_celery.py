from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.block import UserBlock
from app.models.club import Club, ClubStatus
from app.models.event import Event
from app.models.follow import ClubFollow
from app.models.notification import Notification, NotificationType
from app.models.user import User
from app.security import hash_password
from app.tasks.notifications import (
    notify_club_status_task,
    notify_followers_new_event_task,
    notify_new_follower_task,
    notify_participation_task,
)
from tests.chat_helpers import create_user
from tests.test_clubs_integration import create_approved_club
from tests.test_event_integration import create_event_data


# ---- notification inbox endpoints -----------------------------------------

@pytest.mark.asyncio
async def test_notification_inbox_read_unread_and_delete(chat_client, db_session):
    _, owner_headers = await create_user(chat_client)
    _, follower_headers = await create_user(chat_client)
    _, other_headers = await create_user(chat_client)

    club, _, _ = await create_approved_club(chat_client, db_session, owner_headers)
    club_id = club["id"]

    await chat_client.post(f"/clubs/{club_id}/follow", headers=follower_headers)

    for idx in range(2):
        ev = create_event_data()
        ev["title"] = f"Club Event {idx}"
        await chat_client.post(
            f"/clubs/{club_id}/events", json=ev, headers=owner_headers
        )

    # Follower has 2 unread notifications, newest first
    unread_cnt = await chat_client.get(
        "/notifications/unread-count", headers=follower_headers
    )
    assert unread_cnt.json()["unread_count"] == 2

    inbox = (
        await chat_client.get("/notifications", headers=follower_headers)
    ).json()
    assert len(inbox) == 2
    assert "Club Event 1" in inbox[0]["message"]
    assert "Club Event 0" in inbox[1]["message"]

    first_id = inbox[0]["id"]
    second_id = inbox[1]["id"]

    # Another user cannot read or delete someone else's notification
    assert (
        await chat_client.patch(
            f"/notifications/{first_id}/read", headers=other_headers
        )
    ).status_code == 404
    assert (
        await chat_client.delete(
            f"/notifications/{first_id}", headers=other_headers
        )
    ).status_code == 404

    # Mark first notification as read
    marked = await chat_client.patch(
        f"/notifications/{first_id}/read", headers=follower_headers
    )
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True

    unread_only = (
        await chat_client.get(
            "/notifications?unread_only=true", headers=follower_headers
        )
    ).json()
    assert [n["id"] for n in unread_only] == [second_id]

    # Mark all remaining as read
    read_all = await chat_client.post(
        "/notifications/read-all", headers=follower_headers
    )
    assert read_all.status_code == 200
    assert read_all.json()["updated"] == 1
    assert (
        await chat_client.get(
            "/notifications/unread-count", headers=follower_headers
        )
    ).json()["unread_count"] == 0

    # Delete a notification
    assert (
        await chat_client.delete(
            f"/notifications/{first_id}", headers=follower_headers
        )
    ).status_code == 204
    remaining = (
        await chat_client.get("/notifications", headers=follower_headers)
    ).json()
    assert [n["id"] for n in remaining] == [second_id]


# ---- Celery background tasks against PostgreSQL ---------------------------

def test_celery_background_tasks_execution_idempotency_and_ghost_block():
    """Execute the real Celery tasks via .apply() and clean up committed rows."""
    sync_engine = create_engine(settings.DATABASE_URL)
    created_user_ids: list[int] = []
    created_event_ids: list[int] = []

    pw_hash = hash_password("test12345")
    now = datetime.now(timezone.utc) + timedelta(days=5)

    try:
        with Session(sync_engine, expire_on_commit=False) as session:
            owner = User(
                first_name="Owner",
                last_name="One",
                email=f"celery_owner_{uuid4().hex}@yeditepe.edu.tr",
                password_hash=pw_hash,
            )
            follower = User(
                first_name="Follower",
                last_name="Two",
                email=f"celery_follower_{uuid4().hex}@yeditepe.edu.tr",
                password_hash=pw_hash,
            )
            blocked_follower = User(
                first_name="Blocked",
                last_name="Three",
                email=f"celery_blocked_{uuid4().hex}@yeditepe.edu.tr",
                password_hash=pw_hash,
            )
            session.add_all([owner, follower, blocked_follower])
            session.flush()
            created_user_ids.extend([owner.id, follower.id, blocked_follower.id])

            club = Club(
                name=f"Celery Club {uuid4().hex[:8]}",
                description="Testing Celery worker tasks",
                owner_id=owner.id,
                status=ClubStatus.APPROVED,
                is_official=True,
            )
            session.add(club)
            session.flush()

            session.add_all(
                [
                    ClubFollow(follower_id=follower.id, club_id=club.id),
                    ClubFollow(follower_id=blocked_follower.id, club_id=club.id),
                    UserBlock(blocker_id=owner.id, blocked_id=blocked_follower.id),
                ]
            )

            event = Event(
                title="Celery Powered Seminar",
                description="Background task test",
                location="Main Auditorium",
                category="Tech",
                tags=["celery"],
                start_time=now,
                end_time=now + timedelta(hours=2),
                capacity=50,
                organizer_id=owner.id,
                club_id=club.id,
                join_mode="request",
            )
            session.add(event)
            session.commit()
            created_event_ids.append(event.id)

            owner_id = owner.id
            follower_id = follower.id
            blocked_id = blocked_follower.id
            club_id = club.id
            event_id = event.id

        # 1. New event fan-out task (respects ghost-block and is idempotent on retry)
        first_run = notify_followers_new_event_task.apply(args=[event_id]).get()
        second_run = notify_followers_new_event_task.apply(args=[event_id]).get()
        assert first_run == 1
        assert second_run == 0

        # 2. Club status task
        club_res = notify_club_status_task.apply(
            args=[club_id, True, None]
        ).get()
        assert club_res == 1

        # 3. Participation task (delivers to non-blocked, skips blocked)
        part_ok = notify_participation_task.apply(
            args=[event_id, follower_id, owner_id, "approved"]
        ).get()
        part_blocked = notify_participation_task.apply(
            args=[event_id, blocked_id, owner_id, "approved"]
        ).get()
        assert part_ok == 1
        assert part_blocked == 0

        # 4. New follower task (delivers to non-blocked, skips self & blocked)
        f_ok = notify_new_follower_task.apply(
            args=[owner_id, follower_id, club_id]
        ).get()
        f_blocked = notify_new_follower_task.apply(
            args=[owner_id, blocked_id, club_id]
        ).get()
        assert f_ok == 1
        assert f_blocked == 0

        with Session(sync_engine) as session:
            follower_types = set(
                session.execute(
                    select(Notification.notification_type).where(
                        Notification.recipient_id == follower_id
                    )
                ).scalars().all()
            )
            assert follower_types == {
                NotificationType.NEW_EVENT,
                NotificationType.PARTICIPATION_APPROVED,
            }

            blocked_count = (
                session.execute(
                    select(Notification.id).where(
                        Notification.recipient_id == blocked_id
                    )
                ).all()
            )
            assert blocked_count == []

    finally:
        with Session(sync_engine) as session:
            if created_event_ids:
                session.execute(
                    delete(Event).where(Event.id.in_(created_event_ids))
                )
            if created_user_ids:
                session.execute(
                    delete(User).where(User.id.in_(created_user_ids))
                )
            session.commit()
        sync_engine.dispose()

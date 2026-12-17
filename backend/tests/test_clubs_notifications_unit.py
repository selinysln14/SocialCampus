from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import ValidationError

from app.celery_app import celery_app
from app.models.club import OFFICIAL_CLUB_BADGE, Club
from app.models.notification import NotificationType
from app.schemas.club import (
    ClubAccountRegisterRequest,
    ClubCreate,
    ClubUpdate,
)
from app.schemas.event import EventCreate
from app.services.notifications import (
    dispatch_club_status_notification,
    dispatch_new_event_notifications,
    dispatch_new_follower_notification,
    dispatch_participation_notification,
)
from app.tasks.notifications import (
    build_club_status_payload,
    build_new_event_payload,
    build_new_follower_payload,
    build_participation_payload,
)


# ---- club schemas & badge --------------------------------------------------

def test_club_create_strips_whitespace():
    data = ClubCreate(name="  Robotics Club  ", description="  Build robots  ")
    assert data.name == "Robotics Club"
    assert data.description == "Build robots"


@pytest.mark.parametrize(
    "name,description",
    [
        ("", "valid"),
        ("   ", "valid"),
        ("a", "valid"),
        ("Robotics", "   "),
    ],
)
def test_club_create_rejects_invalid_fields(name, description):
    with pytest.raises(ValidationError):
        ClubCreate(name=name, description=description)


def test_club_update_rejects_null_required_fields():
    with pytest.raises(ValidationError):
        ClubUpdate(name=None)
    with pytest.raises(ValidationError):
        ClubUpdate(description=None)


def test_club_account_register_enforces_university_email():
    valid = ClubAccountRegisterRequest(
        first_name="Club",
        last_name="Lead",
        email="robotics@STD.YEDITEPE.edu.tr",
        password="password123",
        name="Yeditepe Robotics",
        description="Official robotics community",
    )
    assert valid.email == "robotics@std.yeditepe.edu.tr"

    with pytest.raises(ValidationError):
        ClubAccountRegisterRequest(
            first_name="Club",
            last_name="Lead",
            email="robotics@gmail.com",
            password="password123",
            name="Yeditepe Robotics",
            description="Official robotics community",
        )


def test_official_club_badge_property():
    pending_club = Club(
        name="Chess",
        description="Chess players",
        owner_id=1,
        is_official=False,
    )
    official_club = Club(
        name="AI Society",
        description="AI research",
        owner_id=1,
        is_official=True,
    )

    assert pending_club.badge is None
    assert official_club.badge == OFFICIAL_CLUB_BADGE


# ---- event join_mode schema ------------------------------------------------

def _sample_event_kwargs(**overrides):
    now = datetime.now(timezone.utc) + timedelta(days=2)
    base = {
        "title": "Workshop",
        "description": "Hands-on workshop",
        "location": "Engineering Hall",
        "category": "Tech",
        "start_time": now,
        "end_time": now + timedelta(hours=2),
        "capacity": 25,
    }
    base.update(overrides)
    return base


def test_event_join_mode_defaults_to_open_and_accepts_request():
    default_event = EventCreate(**_sample_event_kwargs())
    assert default_event.join_mode == "open"
    assert default_event.club_id is None

    request_event = EventCreate(**_sample_event_kwargs(join_mode="request", club_id=5))
    assert request_event.join_mode == "request"
    assert request_event.club_id == 5


def test_event_join_mode_rejects_unknown_mode():
    with pytest.raises(ValidationError):
        EventCreate(**_sample_event_kwargs(join_mode="invite_only"))


# ---- notification payload builders ----------------------------------------

def test_new_event_payload_for_club_and_individual():
    title, msg = build_new_event_payload("Hackathon", "IEEE Club")
    assert "IEEE Club" in title
    assert "Hackathon" in msg

    user_title, user_msg = build_new_event_payload("Study Group", None)
    assert "follow" in user_title.lower()
    assert "Study Group" in user_msg


def test_club_status_payloads():
    ntype, title, msg = build_club_status_payload("Drama Club", True, True)
    assert ntype == NotificationType.CLUB_APPROVED
    assert "Official Club" in msg

    ntype, _, msg = build_club_status_payload("Drama Club", True, False)
    assert ntype == NotificationType.CLUB_APPROVED
    assert "Official Club" not in msg

    ntype, _, msg = build_club_status_payload("Drama Club", False, False)
    assert ntype == NotificationType.CLUB_REJECTED
    assert "rejected" in msg.lower()


def test_participation_and_follower_payloads():
    for action, expected_type in (
        ("request", NotificationType.PARTICIPATION_REQUEST),
        ("approved", NotificationType.PARTICIPATION_APPROVED),
        ("rejected", NotificationType.PARTICIPATION_REJECTED),
    ):
        ntype, _, msg = build_participation_payload("Summit", action)
        assert ntype == expected_type
        assert "Summit" in msg

    with pytest.raises(ValueError):
        build_participation_payload("Summit", "unknown")

    club_title, club_msg = build_new_follower_payload("Music Club")
    assert "club" in club_title.lower() and "Music Club" in club_msg

    user_title, _ = build_new_follower_payload(None)
    assert user_title == "New follower"


# ---- celery configuration & dispatchers -----------------------------------

def test_celery_app_configuration_and_registered_tasks():
    assert celery_app.main == "socialcampus"
    assert celery_app.conf.task_serializer == "json"
    assert celery_app.conf.enable_utc is True

    expected_tasks = {
        "notifications.notify_followers_new_event",
        "notifications.notify_club_status",
        "notifications.notify_participation",
        "notifications.notify_new_follower",
    }
    assert expected_tasks <= set(celery_app.tasks.keys())


@pytest.mark.asyncio
async def test_dispatchers_enqueue_celery_tasks_for_standard_sessions():
    fake_db = MagicMock()
    fake_db.bind = MagicMock()  # Not an AsyncConnection -> uses Celery .delay()

    with patch("app.services.notifications.notify_followers_new_event_task.delay") as d1:
        await dispatch_new_event_notifications(fake_db, 42)
        d1.assert_called_once_with(42)

    with patch("app.services.notifications.notify_club_status_task.delay") as d2:
        await dispatch_club_status_notification(fake_db, 7, approved=True, actor_id=1)
        d2.assert_called_once_with(7, True, 1)

    with patch("app.services.notifications.notify_participation_task.delay") as d3:
        await dispatch_participation_notification(
            fake_db, event_id=9, recipient_id=2, actor_id=3, action="approved"
        )
        d3.assert_called_once_with(9, 2, 3, "approved")

    with patch("app.services.notifications.notify_new_follower_task.delay") as d4:
        await dispatch_new_follower_notification(
            fake_db, recipient_id=5, actor_id=6, club_id=10
        )
        d4.assert_called_once_with(5, 6, 10)


@pytest.mark.asyncio
async def test_dispatcher_falls_back_gracefully_if_broker_is_down():
    fake_db = MagicMock()
    fake_db.bind = MagicMock()

    with (
        patch(
            "app.services.notifications.notify_followers_new_event_task.delay",
            side_effect=RuntimeError("broker unreachable"),
        ),
        patch(
            "app.services.notifications._create_new_event_notifications_async",
            new_callable=AsyncMock,
        ) as fallback,
    ):
        await dispatch_new_event_notifications(fake_db, 99)
        fallback.assert_awaited_once_with(fake_db, 99)

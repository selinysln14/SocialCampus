import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.dependencies import get_optional_user
from app.main import app
from app.models.event import Event
from app.models.user import User


def _user(prefix: str, suffix: str, interests: list[str]) -> User:
    return User(
        first_name=prefix, last_name="Test",
        email=f"{prefix}_{suffix}@test.com",
        password_hash="x", interests=interests,
    )


def _event(organizer_id: int, title: str, tags: list[str],
           days: int, category: str = "general") -> Event:
    start = datetime.now(timezone.utc) + timedelta(days=days)
    return Event(
        title=title, description="Feed test", location="Campus",
        category=category, tags=tags,
        start_time=start, end_time=start + timedelta(hours=2),
        capacity=10, organizer_id=organizer_id,
    )


async def _get_feed(client, viewer, params=None):
    app.dependency_overrides[get_optional_user] = lambda: viewer
    try:
        return await client.get("/events/feed", params=params)
    finally:
        app.dependency_overrides.pop(get_optional_user, None)


@pytest.mark.asyncio
async def test_feed_ranks_events_by_shared_interests(chat_client, db_session):
    s = uuid.uuid4().hex[:8]
    viewer = _user("viewer", s, ["Music", "sports"])
    organizer = _user("org", s, [])
    db_session.add_all([viewer, organizer])
    await db_session.flush()

    db_session.add_all([
        _event(organizer.id, f"none-{s}", ["coding"], days=1),
        _event(organizer.id, f"one-{s}", ["music"], days=2),
        _event(organizer.id, f"two-{s}", ["MUSIC", "sports"], days=3),
        _event(organizer.id, f"past-{s}", ["music", "sports"], days=-2),
    ])
    await db_session.flush()

    resp = await _get_feed(chat_client, viewer, {"limit": 100})
    assert resp.status_code == 200

    ours = [e for e in resp.json() if e["title"].endswith(s)]
    assert [e["title"] for e in ours] == [f"two-{s}", f"one-{s}", f"none-{s}"]
    assert ours[0]["match_score"] == 2
    assert ours[0]["matched_tags"] == ["music", "sports"]
    assert ours[2]["match_score"] == 0  # geçmiş etkinlik listede yok


@pytest.mark.asyncio
async def test_feed_filters_by_tag_category_and_text(chat_client, db_session):
    s = uuid.uuid4().hex[:8]
    viewer = _user("viewer", s, [])
    organizer = _user("org", s, [])
    db_session.add_all([viewer, organizer])
    await db_session.flush()

    db_session.add_all([
        _event(organizer.id, f"jazz night {s}", ["music"], 1, category="Concert"),
        _event(organizer.id, f"football {s}", ["sports"], 1, category="Sport"),
        _event(organizer.id, f"rock show {s}", ["music"], 2, category="Concert"),
    ])
    await db_session.flush()

    by_tag = await _get_feed(chat_client, viewer, {"tags": "music", "q": s})
    assert {e["title"] for e in by_tag.json()} == {f"jazz night {s}", f"rock show {s}"}

    by_category = await _get_feed(chat_client, viewer, {"category": "sport", "q": s})
    assert [e["title"] for e in by_category.json()] == [f"football {s}"]

    by_text = await _get_feed(chat_client, viewer, {"q": f"jazz night {s}"})
    assert [e["title"] for e in by_text.json()] == [f"jazz night {s}"]
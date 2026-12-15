import uuid
from datetime import date, datetime, timedelta, timezone

import pytest

from app.dependencies import get_current_user, get_optional_user
from app.main import app
from app.services import participation as participation_service
from app.models.event import Event
from app.models.participation import EventParticipant, ParticipationStatus
from app.models.user import User
from app.services.blocking import block_user

PRIVATE_FIELDS = {"location", "latitude", "longitude", "start_time", "end_time"}


def _years_ago(years: int) -> date:
    today = date.today()
    try:
        return today.replace(year=today.year - years)
    except ValueError:  # 29 Şubat
        return today.replace(year=today.year - years, day=28)


def _user(name: str, suffix: str, birth_date: date | None = None) -> User:
    return User(
        first_name=name, last_name="Test",
        email=f"{name}_{suffix}@test.com",
        password_hash="x", birth_date=birth_date,
    )


def _as(user: User) -> None:
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_optional_user] = lambda: user


@pytest.fixture(autouse=True)
def _clear_auth_overrides():
    yield
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_optional_user, None)


async def _setup(db_session, **event_extra):
    s = uuid.uuid4().hex[:8]
    organizer, outsider, member = _user("org", s), _user("out", s), _user("mem", s)
    db_session.add_all([organizer, outsider, member])
    await db_session.flush()

    start = datetime.now(timezone.utc) + timedelta(days=3)
    data = dict(
        title=f"privacy-{s}", description="Privacy test",
        location=f"Moda Cad. No:12 {s}", area="Kadıköy",
        latitude=40.987, longitude=29.025, category="test",
        start_time=start, end_time=start + timedelta(hours=2),
        capacity=10, organizer_id=organizer.id,
    )
    data.update(event_extra)
    event = Event(**data)
    db_session.add(event)
    await db_session.flush()
    return s, organizer, outsider, member, event


async def _add_participant(db_session, event, user, status):
    db_session.add(EventParticipant(event_id=event.id, user_id=user.id, status=status))
    await db_session.flush()


@pytest.mark.asyncio
async def test_outsider_sees_only_public_fields(chat_client, db_session):
    s, organizer, outsider, member, event = await _setup(db_session)
    _as(outsider)

    resp = await chat_client.get(f"/events/{event.id}")
    assert resp.status_code == 200
    body = resp.json()
    assert PRIVATE_FIELDS.isdisjoint(body), body
    assert body["details_visible"] is False
    assert body["area"] == "Kadıköy"
    assert "start_date" in body


@pytest.mark.asyncio
async def test_pending_participant_still_sees_public_view(chat_client, db_session):
    s, organizer, outsider, member, event = await _setup(db_session)
    await _add_participant(db_session, event, member, ParticipationStatus.PENDING)
    _as(member)

    body = (await chat_client.get(f"/events/{event.id}")).json()
    assert PRIVATE_FIELDS.isdisjoint(body)
    assert body["details_visible"] is False


@pytest.mark.asyncio
async def test_approved_participant_and_organizer_see_exact_details(chat_client, db_session):
    s, organizer, outsider, member, event = await _setup(db_session)
    await _add_participant(db_session, event, member, ParticipationStatus.APPROVED)

    for viewer in (member, organizer):
        _as(viewer)
        body = (await chat_client.get(f"/events/{event.id}")).json()
        assert body["details_visible"] is True
        assert body["location"] == event.location
        assert body["latitude"] == pytest.approx(40.987)
        assert "start_time" in body and "end_time" in body


@pytest.mark.asyncio
async def test_list_feed_and_search_do_not_leak(chat_client, db_session):
    s, organizer, outsider, member, event = await _setup(db_session)
    _as(outsider)

    checks = [
        ("/events", None),
        ("/events/feed", {"q": s, "limit": 100}),
        ("/feed", {"limit": 100}),
        ("/search", {"q": s}),
    ]
    for path, params in checks:
        resp = await chat_client.get(path, params=params)
        assert resp.status_code == 200, (path, resp.text)
        ours = [e for e in resp.json() if e["id"] == event.id]
        assert ours, f"{path}: event not listed"
        assert PRIVATE_FIELDS.isdisjoint(ours[0]), path


@pytest.mark.asyncio
async def test_search_never_matches_exact_location(chat_client, db_session):
    s, organizer, outsider, member, event = await _setup(db_session)
    _as(outsider)

    for path in ("/events/feed", "/search"):
        resp = await chat_client.get(path, params={"q": f"Moda Cad. No:12 {s}"})
        assert all(e["id"] != event.id for e in resp.json()), path


@pytest.mark.asyncio
async def test_age_range_hides_event_and_blocks_join(chat_client, db_session):
    s, organizer, outsider, member, event = await _setup(db_session, age_min=20, age_max=25)
    young = _user("young", s, birth_date=_years_ago(17))
    db_session.add(young)
    await db_session.flush()
    _as(young)

    feed = await chat_client.get("/events/feed", params={"q": s})
    assert all(e["id"] != event.id for e in feed.json())

    join = await chat_client.post(f"/events/{event.id}/join")
    assert join.status_code == 403


@pytest.mark.asyncio
async def test_age_restricted_join_requires_birth_date(chat_client, db_session):
    s, organizer, outsider, member, event = await _setup(db_session, age_min=18)
    _as(outsider)  # doğum tarihi yok

    join = await chat_client.post(f"/events/{event.id}/join")
    assert join.status_code == 400


@pytest.mark.asyncio
async def test_eligible_age_can_join(chat_client, db_session):
    s, organizer, outsider, member, event = await _setup(db_session, age_min=20, age_max=25)
    adult = _user("adult", s, birth_date=_years_ago(22))
    db_session.add(adult)
    await db_session.flush()
    _as(adult)

    join = await chat_client.post(f"/events/{event.id}/join")
    assert join.status_code == 201

@pytest.mark.asyncio
async def test_approval_rechecks_age_requirement(
    chat_client, db_session
):
    s, organizer, outsider, member, event = await _setup(
        db_session,
        age_min=18,
        age_max=25,
        join_mode="request",
    )

    member.birth_date = _years_ago(20)
    await db_session.flush()

    _as(member)

    join = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert join.status_code == 201
    assert join.json()["status"] == "pending"

    # Organizatör yaş sınırını değiştiriyor.
    event.age_min = 22
    await db_session.flush()

    _as(organizer)

    response = await chat_client.post(
        f"/events/{event.id}/participants/{member.id}/approve"
    )

    assert response.status_code == 403

@pytest.mark.asyncio
async def test_cannot_approve_blocked_participant(
    chat_client, db_session
):
    s, organizer, outsider, member, event = await _setup(
        db_session,
        join_mode="request",
    )

    _as(member)

    join = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert join.status_code == 201
    assert join.json()["status"] == "pending"

    # Organizatör katılım isteği gönderen kullanıcıyı engelliyor.
    await block_user(db_session, organizer, member.id)

    _as(organizer)

    response = await chat_client.post(
        f"/events/{event.id}/participants/{member.id}/approve"
    )

    assert response.status_code == 403

@pytest.mark.asyncio
async def test_cannot_join_ended_event(chat_client, db_session):
    now = datetime.now(timezone.utc)

    s, organizer, outsider, member, event = await _setup(
        db_session,
        start_time=now - timedelta(hours=3),
        end_time=now - timedelta(hours=1),
    )

    _as(member)

    response = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert response.status_code == 409

@pytest.mark.asyncio
async def test_cannot_approve_after_event_ended(
    chat_client, db_session
):
    s, organizer, outsider, member, event = await _setup(
        db_session,
        join_mode="request",
    )

    _as(member)

    join = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert join.status_code == 201
    assert join.json()["status"] == "pending"

    now = datetime.now(timezone.utc)

    event.start_time = now - timedelta(hours=3)
    event.end_time = now - timedelta(hours=1)

    await db_session.flush()

    _as(organizer)

    response = await chat_client.post(
        f"/events/{event.id}/participants/{member.id}/approve"
    )

    assert response.status_code == 409

@pytest.mark.asyncio
async def test_leaving_event_revokes_private_details(
    chat_client, db_session
):
    s, organizer, outsider, member, event = await _setup(
        db_session,
        join_mode="open",
    )

    _as(member)

    # Join the event
    join = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert join.status_code == 201
    assert join.json()["status"] == "approved"

    # Check private details before leaving
    before = await chat_client.get(
        f"/events/{event.id}"
    )

    assert before.status_code == 200
    assert before.json()["details_visible"] is True

    assert PRIVATE_FIELDS.issubset(before.json().keys())

    # Leave the event
    leave = await chat_client.delete(
        f"/events/{event.id}/leave"
    )

    assert leave.status_code in (200, 204)

    # Check private details after leaving
    after = await chat_client.get(
        f"/events/{event.id}"
    )

    assert after.status_code == 200
    assert after.json()["details_visible"] is False

    assert PRIVATE_FIELDS.isdisjoint(after.json().keys())

@pytest.mark.asyncio
async def test_participation_status_transitions(
    chat_client, db_session
):
    s, organizer, outsider, member, event = await _setup(
        db_session,
        join_mode="request",
    )

    _as(member)

    join = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert join.status_code == 201
    assert join.json()["status"] == "pending"

    _as(organizer)

    # Pending -> Approved
    approve = await chat_client.post(
        f"/events/{event.id}/participants/{member.id}/approve"
    )

    assert approve.status_code == 200
    assert approve.json()["status"] == "approved"

    # Approved -> Rejected
    reject = await chat_client.post(
        f"/events/{event.id}/participants/{member.id}/reject"
    )

    assert reject.status_code == 200
    assert reject.json()["status"] == "rejected"

    # Rejected -> Approved
    approve_again = await chat_client.post(
        f"/events/{event.id}/participants/{member.id}/approve"
    )

    assert approve_again.status_code == 200
    assert approve_again.json()["status"] == "approved"

@pytest.mark.asyncio
async def test_rejected_participant_cannot_rejoin(
    chat_client, db_session
):
    s, organizer, outsider, member, event = await _setup(
        db_session,
        join_mode="request",
    )

    _as(member)

    join = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert join.status_code == 201

    _as(organizer)

    reject = await chat_client.post(
        f"/events/{event.id}/participants/{member.id}/reject"
    )

    assert reject.status_code == 200
    assert reject.json()["status"] == "rejected"

    _as(member)

    # Direct rejoin attempt
    rejoin = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert rejoin.status_code == 403

    # Attempt to remove the rejected participation
    leave = await chat_client.delete(
        f"/events/{event.id}/leave"
    )

    assert leave.status_code == 403

    # Rejoin must still be forbidden
    rejoin_again = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert rejoin_again.status_code == 403

@pytest.mark.asyncio
async def test_pending_participant_can_withdraw(
    chat_client, db_session
):
    s, organizer, outsider, member, event = await _setup(
        db_session,
        join_mode="request",
    )

    _as(member)

    join = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert join.status_code == 201
    assert join.json()["status"] == "pending"

    leave = await chat_client.delete(
        f"/events/{event.id}/leave"
    )

    assert leave.status_code in (200, 204)

    _as(organizer)

    approve = await chat_client.post(
        f"/events/{event.id}/participants/{member.id}/approve"
    )

    assert approve.status_code == 404

    _as(member)

    rejoin = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert rejoin.status_code == 201
    assert rejoin.json()["status"] == "pending"

@pytest.mark.asyncio
async def test_repeated_review_does_not_duplicate_notifications(
    chat_client, db_session, monkeypatch
):
    notifications = []

    async def fake_notification(*args, **kwargs):
        notifications.append((args, kwargs))

    monkeypatch.setattr(
        participation_service,
        "dispatch_participation_notification",
        fake_notification,
    )

    s, organizer, outsider, member, event = await _setup(
        db_session,
        join_mode="request",
    )

    _as(member)

    join = await chat_client.post(
        f"/events/{event.id}/join"
    )

    assert join.status_code == 201

    notifications.clear()

    _as(organizer)

    url = f"/events/{event.id}/participants/{member.id}"

    # First approval
    approve = await chat_client.post(f"{url}/approve")

    assert approve.status_code == 200
    assert approve.json()["status"] == "approved"
    assert len(notifications) == 1

    # Repeated approval
    approve_again = await chat_client.post(f"{url}/approve")

    assert approve_again.status_code == 200
    assert approve_again.json()["status"] == "approved"
    assert len(notifications) == 1

    # First rejection
    reject = await chat_client.post(f"{url}/reject")

    assert reject.status_code == 200
    assert reject.json()["status"] == "rejected"
    assert len(notifications) == 2

    # Repeated rejection
    reject_again = await chat_client.post(f"{url}/reject")

    assert reject_again.status_code == 200
    assert reject_again.json()["status"] == "rejected"
    assert len(notifications) == 2
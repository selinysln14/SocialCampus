from uuid import uuid4

import pytest

from app.models.user import User
from tests.chat_helpers import create_event, create_user
from tests.test_event_integration import create_event_data

pytestmark = pytest.mark.asyncio


async def create_admin(client, db_session):
    admin_id, admin_headers = await create_user(client)
    admin_user = await db_session.get(User, admin_id)
    admin_user.is_admin = True
    await db_session.commit()
    return admin_id, admin_headers


def make_club_payload(**overrides):
    data = {
        "name": f"Club {uuid4().hex[:8]}",
        "description": "A student community for campus activities.",
        "category": "Technology",
        "logo_url": "https://example.com/club.png",
    }
    data.update(overrides)
    return data


async def create_approved_club(client, db_session, owner_headers=None):
    if owner_headers is None:
        _, owner_headers = await create_user(client)
    _, admin_headers = await create_admin(client, db_session)

    created = await client.post(
        "/clubs", json=make_club_payload(), headers=owner_headers
    )
    assert created.status_code == 201
    club_id = created.json()["id"]

    approved = await client.post(
        f"/admin/clubs/{club_id}/approve", headers=admin_headers
    )
    assert approved.status_code == 200
    return approved.json(), owner_headers, admin_headers


# ---- club accounts & applications -----------------------------------------

async def test_register_dedicated_club_account_and_login(chat_client):
    email = f"club_{uuid4().hex[:10]}@std.yeditepe.edu.tr"
    club_name = f"Robotics {uuid4().hex[:6]}"

    res = await chat_client.post(
        "/clubs/register",
        json={
            "first_name": "Robotics",
            "last_name": "Board",
            "email": email,
            "password": "clubpassword123",
            "name": club_name,
            "description": "Campus robotics society",
            "category": "Engineering",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["email"] == email
    assert body["club"]["name"] == club_name
    assert body["club"]["owner_id"] == body["user"]["id"]
    assert body["club"]["status"] == "pending"
    assert body["club"]["is_official"] is False
    assert body["club"]["badge"] is None

    # The club account can log in normally
    login = await chat_client.post(
        "/auth/login",
        json={"email": email, "password": "clubpassword123"},
    )
    assert login.status_code == 200


async def test_club_application_visibility_before_approval(chat_client, db_session):
    _, owner_headers = await create_user(chat_client)
    _, stranger_headers = await create_user(chat_client)
    _, admin_headers = await create_admin(chat_client, db_session)

    payload = make_club_payload()
    created = await chat_client.post("/clubs", json=payload, headers=owner_headers)
    assert created.status_code == 201
    club_id = created.json()["id"]

    # Duplicate name (case-insensitive) is rejected
    dup = await chat_client.post(
        "/clubs",
        json=make_club_payload(name=payload["name"].upper()),
        headers=stranger_headers,
    )
    assert dup.status_code == 409

    # Pending club is hidden from public list and strangers
    public_list = await chat_client.get("/clubs")
    assert club_id not in [c["id"] for c in public_list.json()]
    assert (
        await chat_client.get(f"/clubs/{club_id}", headers=stranger_headers)
    ).status_code == 404

    # Owner and admin CAN see the pending club
    my_clubs = await chat_client.get("/clubs/me", headers=owner_headers)
    assert club_id in [c["id"] for c in my_clubs.json()]
    assert (
        await chat_client.get(f"/clubs/{club_id}", headers=owner_headers)
    ).status_code == 200
    assert (
        await chat_client.get(f"/clubs/{club_id}", headers=admin_headers)
    ).status_code == 200


# ---- admin approval & Official Club badge ----------------------------------

async def test_non_admin_cannot_access_admin_club_endpoints(chat_client):
    _, user_headers = await create_user(chat_client)
    created = await chat_client.post(
        "/clubs", json=make_club_payload(), headers=user_headers
    )
    club_id = created.json()["id"]

    assert (
        await chat_client.get("/admin/clubs", headers=user_headers)
    ).status_code == 403
    assert (
        await chat_client.post(f"/admin/clubs/{club_id}/approve", headers=user_headers)
    ).status_code == 403
    assert (
        await chat_client.post(f"/admin/clubs/{club_id}/reject", headers=user_headers)
    ).status_code == 403
    assert (
        await chat_client.patch(
            f"/admin/clubs/{club_id}/official",
            json={"is_official": True},
            headers=user_headers,
        )
    ).status_code == 403


async def test_admin_approve_reject_and_official_badge_lifecycle(
    chat_client, db_session
):
    _, owner_headers = await create_user(chat_client)
    admin_id, admin_headers = await create_admin(chat_client, db_session)

    created = await chat_client.post(
        "/clubs", json=make_club_payload(), headers=owner_headers
    )
    club_id = created.json()["id"]

    # Cannot grant official badge while still pending
    bad_badge = await chat_client.patch(
        f"/admin/clubs/{club_id}/official",
        json={"is_official": True},
        headers=admin_headers,
    )
    assert bad_badge.status_code == 400

    # Pending list includes the club
    pending = await chat_client.get(
        "/admin/clubs?status=pending", headers=admin_headers
    )
    assert club_id in [c["id"] for c in pending.json()]

    # Approve club -> receives Official Club badge and notifies owner
    approved = await chat_client.post(
        f"/admin/clubs/{club_id}/approve", headers=admin_headers
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["is_official"] is True
    assert approved.json()["badge"] == "Official Club"
    assert approved.json()["approved_by_id"] == admin_id
    assert approved.json()["approved_at"] is not None

    # Public list & official_only filter now return it
    official_list = await chat_client.get("/clubs?official_only=true")
    assert club_id in [c["id"] for c in official_list.json()]

    # Admin can toggle the Official Club badge off and back on
    revoked = await chat_client.patch(
        f"/admin/clubs/{club_id}/official",
        json={"is_official": False},
        headers=admin_headers,
    )
    assert revoked.status_code == 200
    assert revoked.json()["is_official"] is False
    assert revoked.json()["badge"] is None

    regranted = await chat_client.patch(
        f"/admin/clubs/{club_id}/official",
        json={"is_official": True},
        headers=admin_headers,
    )
    assert regranted.json()["badge"] == "Official Club"

    # Rejecting revokes status and badge, and notifies owner
    rejected = await chat_client.post(
        f"/admin/clubs/{club_id}/reject", headers=admin_headers
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["is_official"] is False
    assert rejected.json()["badge"] is None

    notifs = (await chat_client.get("/notifications", headers=owner_headers)).json()
    types = [n["notification_type"] for n in notifs]
    assert "club_approved" in types
    assert "club_rejected" in types


# ---- follow / unfollow system ---------------------------------------------

async def test_follow_and_unfollow_club(chat_client, db_session):
    _, owner_headers = await create_user(chat_client)
    student_id, student_headers = await create_user(chat_client)

    # Cannot follow an unapproved club
    pending_club = (
        await chat_client.post(
            "/clubs", json=make_club_payload(), headers=owner_headers
        )
    ).json()
    assert (
        await chat_client.post(
            f"/clubs/{pending_club['id']}/follow", headers=student_headers
        )
    ).status_code == 403

    # Approve a club and follow it
    club, _, _ = await create_approved_club(chat_client, db_session, owner_headers)
    club_id = club["id"]

    f1 = await chat_client.post(
        f"/clubs/{club_id}/follow", headers=student_headers
    )
    f2 = await chat_client.post(
        f"/clubs/{club_id}/follow", headers=student_headers
    )  # idempotent
    assert f1.status_code == 201 and f2.status_code == 201

    detail = (
        await chat_client.get(f"/clubs/{club_id}", headers=student_headers)
    ).json()
    assert detail["followers_count"] == 1
    assert detail["is_following"] is True

    following = (
        await chat_client.get("/clubs/following", headers=student_headers)
    ).json()
    assert [c["id"] for c in following] == [club_id]

    followers = (
        await chat_client.get(f"/clubs/{club_id}/followers", headers=owner_headers)
    ).json()
    assert [f["follower_id"] for f in followers] == [student_id]

    # Club owner got exactly one new_follower notification (despite idempotent retry)
    owner_notifs = (
        await chat_client.get("/notifications", headers=owner_headers)
    ).json()
    follower_notifs = [
        n for n in owner_notifs if n["notification_type"] == "new_follower"
    ]
    assert len(follower_notifs) == 1

    # Unfollow is idempotent and clears counts
    assert (
        await chat_client.delete(f"/clubs/{club_id}/follow", headers=student_headers)
    ).status_code == 204
    assert (
        await chat_client.delete(f"/clubs/{club_id}/follow", headers=student_headers)
    ).status_code == 204

    detail_after = (
        await chat_client.get(f"/clubs/{club_id}", headers=student_headers)
    ).json()
    assert detail_after["followers_count"] == 0
    assert detail_after["is_following"] is False


async def test_user_follow_unfollow_and_block_cleanup(chat_client):
    a_id, a_headers = await create_user(chat_client)
    b_id, b_headers = await create_user(chat_client)

    # Cannot follow yourself
    assert (
        await chat_client.post(f"/users/{a_id}/follow", headers=a_headers)
    ).status_code == 400

    assert (
        await chat_client.post(f"/users/{b_id}/follow", headers=a_headers)
    ).status_code == 201

    following = (
        await chat_client.get("/users/me/following", headers=a_headers)
    ).json()
    assert [f["following_id"] for f in following] == [b_id]

    followers = (
        await chat_client.get(f"/users/{b_id}/followers", headers=b_headers)
    ).json()
    assert [f["follower_id"] for f in followers] == [a_id]

    # Blocking removes the follow relationship automatically
    await chat_client.post(f"/blocks/{a_id}", headers=b_headers)
    assert (
        await chat_client.get("/users/me/following", headers=a_headers)
    ).json() == []


# ---- club events & follower notifications ---------------------------------

async def test_club_event_permissions_and_follower_notifications(
    chat_client, db_session
):
    _, owner_headers = await create_user(chat_client)
    _, follower_a_headers = await create_user(chat_client)
    blocked_id, blocked_headers = await create_user(chat_client)
    _, stranger_headers = await create_user(chat_client)

    # Pending club cannot publish events
    pending = (
        await chat_client.post(
            "/clubs", json=make_club_payload(), headers=owner_headers
        )
    ).json()
    assert (
        await chat_client.post(
            f"/clubs/{pending['id']}/events",
            json=create_event_data(),
            headers=owner_headers,
        )
    ).status_code == 403

    # Approved club
    club, _, _ = await create_approved_club(chat_client, db_session, owner_headers)
    club_id = club["id"]

    # Non-owner cannot publish events on behalf of the club
    assert (
        await chat_client.post(
            f"/clubs/{club_id}/events",
            json=create_event_data(),
            headers=stranger_headers,
        )
    ).status_code == 403

    # Two students follow the club, then owner blocks one of them
    await chat_client.post(f"/clubs/{club_id}/follow", headers=follower_a_headers)
    await chat_client.post(f"/clubs/{club_id}/follow", headers=blocked_headers)
    await chat_client.post(f"/blocks/{blocked_id}", headers=owner_headers)

    # Club owner creates an event
    event_payload = create_event_data()
    event_payload["title"] = "AI Hackathon 2027"
    created_event = await chat_client.post(
        f"/clubs/{club_id}/events",
        json=event_payload,
        headers=owner_headers,
    )
    assert created_event.status_code == 201
    event_id = created_event.json()["id"]
    assert created_event.json()["club_id"] == club_id

    # Listed under club events
    club_events = (await chat_client.get(f"/clubs/{club_id}/events")).json()
    assert [e["id"] for e in club_events] == [event_id]

    # Active follower receives new_event notification
    a_notifs = (
        await chat_client.get("/notifications", headers=follower_a_headers)
    ).json()
    assert len(a_notifs) == 1
    assert a_notifs[0]["notification_type"] == "new_event"
    assert a_notifs[0]["club_id"] == club_id
    assert a_notifs[0]["event_id"] == event_id
    assert "AI Hackathon 2027" in a_notifs[0]["message"]

    # Blocked user and non-follower receive NO notification
    assert (
        await chat_client.get("/notifications", headers=blocked_headers)
    ).json() == []
    assert (
        await chat_client.get("/notifications", headers=stranger_headers)
    ).json() == []


# ---- Open vs. Request event mode & chat integration -----------------------

async def test_open_event_mode_auto_approves_and_unlocks_chat(chat_client):
    _, organizer_headers = await create_user(chat_client)
    _, student_a_headers = await create_user(chat_client)
    _, student_b_headers = await create_user(chat_client)

    event_id = await create_event(
        chat_client, organizer_headers, join_mode="open", capacity=1
    )

    joined = await chat_client.post(
        f"/events/{event_id}/join", headers=student_a_headers
    )
    assert joined.status_code == 201
    assert joined.json()["status"] == "approved"

    # Immediately allowed in event group chat!
    msg = await chat_client.post(
        f"/messages/events/{event_id}",
        json={"content": "Excited to be here!"},
        headers=student_a_headers,
    )
    assert msg.status_code == 201

    # Capacity=1 prevents second joiner until first leaves
    full = await chat_client.post(
        f"/events/{event_id}/join", headers=student_b_headers
    )
    assert full.status_code == 409

    assert (
        await chat_client.delete(
            f"/events/{event_id}/leave", headers=student_a_headers
        )
    ).status_code == 204
    assert (
        await chat_client.post(
            f"/events/{event_id}/join", headers=student_b_headers
        )
    ).status_code == 201


async def test_request_event_mode_requires_approval_before_chat(chat_client):
    _, organizer_headers = await create_user(chat_client)
    student_id, student_headers = await create_user(chat_client)
    rejected_id, rejected_headers = await create_user(chat_client)

    event_id = await create_event(
        chat_client, organizer_headers, join_mode="request", capacity=5
    )

    # Both students request to join -> status is 'pending'
    req1 = await chat_client.post(
        f"/events/{event_id}/join", headers=student_headers
    )
    req2 = await chat_client.post(
        f"/events/{event_id}/join", headers=rejected_headers
    )
    assert req1.status_code == 201 and req1.json()["status"] == "pending"
    assert req2.status_code == 201 and req2.json()["status"] == "pending"

    # Organizer gets participation_request notifications
    org_notifs = (
        await chat_client.get("/notifications", headers=organizer_headers)
    ).json()
    assert any(
        n["notification_type"] == "participation_request" for n in org_notifs
    )

    # Pending user CANNOT chat yet
    assert (
        await chat_client.post(
            f"/messages/events/{event_id}",
            json={"content": "Can I talk?"},
            headers=student_headers,
        )
    ).status_code == 403

    # Non-organizer cannot approve requests
    assert (
        await chat_client.post(
            f"/events/{event_id}/participants/{student_id}/approve",
            headers=rejected_headers,
        )
    ).status_code == 403

    # Organizer approves student 1 and rejects student 2
    approved = await chat_client.post(
        f"/events/{event_id}/participants/{student_id}/approve",
        headers=organizer_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    rejected = await chat_client.post(
        f"/events/{event_id}/participants/{rejected_id}/reject",
        headers=organizer_headers,
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    # Student 1 received participation_approved notification AND can now chat!
    s1_notifs = (
        await chat_client.get("/notifications", headers=student_headers)
    ).json()
    assert [n["notification_type"] for n in s1_notifs] == ["participation_approved"]

    chat_ok = await chat_client.post(
        f"/messages/events/{event_id}",
        json={"content": "Now I'm approved!"},
        headers=student_headers,
    )
    assert chat_ok.status_code == 201

    # Student 2 received participation_rejected notification and still cannot chat
    s2_notifs = (
        await chat_client.get("/notifications", headers=rejected_headers)
    ).json()
    assert [n["notification_type"] for n in s2_notifs] == ["participation_rejected"]
    assert (
        await chat_client.post(
            f"/messages/events/{event_id}",
            json={"content": "Still locked"},
            headers=rejected_headers,
        )
    ).status_code == 403

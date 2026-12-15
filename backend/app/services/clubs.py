from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models.club import Club, ClubStatus
from app.models.event import Event
from app.models.follow import ClubFollow, UserFollow
from app.models.notification import Notification, NotificationType
from app.models.participation import EventParticipant, ParticipationStatus
from app.models.user import User
from app.schemas.club import (
    ClubAccountRegisterRequest,
    ClubCreate,
    ClubDetailResponse,
    ClubResponse,
    ClubUpdate,
)
from app.security import hash_password
from app.services.auth import get_user_by_email
from app.services.blocking import block_state, hidden_user_ids
from app.services.notifications import (
    dispatch_club_status_notification,
    dispatch_new_follower_notification,
)
from app.services.realtime import event_room, manager
from app.tasks.notifications import build_event_cancelled_payload


async def _get_club_by_name(db: AsyncSession, name: str) -> Club | None:
    result = await db.execute(
        select(Club).where(func.lower(Club.name) == name.lower())
    )
    return result.scalar_one_or_none()


# --------------------------------------------------------------------------
# Club accounts & CRUD
# --------------------------------------------------------------------------

async def register_club_account(
    db: AsyncSession, data: ClubAccountRegisterRequest
) -> tuple[User, Club]:
    """Create a dedicated club owner user account and a pending club application."""
    if await get_user_by_email(db, data.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered.",
        )

    if await _get_club_by_name(db, data.name) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A club with this name already exists.",
        )

    hashed_password = await run_in_threadpool(hash_password, data.password)
    user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        email=data.email.lower(),
        password_hash=hashed_password,
    )
    db.add(user)
    await db.flush()

    club = Club(
        name=data.name,
        description=data.description,
        category=data.category,
        logo_url=data.logo_url,
        owner_id=user.id,
        status=ClubStatus.PENDING,
        is_official=False,
    )
    db.add(club)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or club name is already registered.",
        )

    await db.refresh(user)
    await db.refresh(club)
    return user, club


async def create_club(
    db: AsyncSession, owner: User, data: ClubCreate
) -> Club:
    if await _get_club_by_name(db, data.name) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A club with this name already exists.",
        )

    club = Club(
        name=data.name,
        description=data.description,
        category=data.category,
        logo_url=data.logo_url,
        owner_id=owner.id,
        status=ClubStatus.PENDING,
        is_official=False,
    )
    db.add(club)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A club with this name already exists.",
        )

    await db.refresh(club)
    return club


async def list_public_clubs(
    db: AsyncSession,
    current_user: User | None = None,
    *,
    category: str | None = None,
    official_only: bool = False,
) -> list[Club]:
    stmt = select(Club).where(Club.status == ClubStatus.APPROVED)

    if category is not None:
        stmt = stmt.where(Club.category == category)

    if official_only:
        stmt = stmt.where(Club.is_official.is_(True))

    if current_user is not None:
        hidden = await hidden_user_ids(db, current_user.id)
        if hidden:
            stmt = stmt.where(Club.owner_id.not_in(hidden))

    stmt = stmt.order_by(Club.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_my_clubs(db: AsyncSession, owner: User) -> list[Club]:
    result = await db.execute(
        select(Club).where(Club.owner_id == owner.id).order_by(Club.id)
    )
    return list(result.scalars().all())


async def get_visible_club_or_404(
    db: AsyncSession, club_id: int, current_user: User | None
) -> Club:
    club = await db.get(Club, club_id)
    if club is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Club not found.",
        )

    if current_user is not None and club.owner_id != current_user.id:
        if any(await block_state(db, current_user.id, club.owner_id)):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Club not found.",
            )

    if club.status != ClubStatus.APPROVED:
        is_owner = current_user is not None and club.owner_id == current_user.id
        is_admin = current_user is not None and current_user.is_admin
        if not (is_owner or is_admin):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Club not found.",
            )

    return club


async def get_club_detail(
    db: AsyncSession, club_id: int, current_user: User | None
) -> ClubDetailResponse:
    club = await get_visible_club_or_404(db, club_id, current_user)

    count_res = await db.execute(
        select(func.count(ClubFollow.id)).where(ClubFollow.club_id == club.id)
    )
    followers_count = int(count_res.scalar_one())

    is_following = False
    if current_user is not None:
        follow_res = await db.execute(
            select(ClubFollow.id).where(
                ClubFollow.club_id == club.id,
                ClubFollow.follower_id == current_user.id,
            )
        )
        is_following = follow_res.first() is not None

    base = ClubResponse.model_validate(club).model_dump()
    return ClubDetailResponse(
        **base,
        followers_count=followers_count,
        is_following=is_following,
    )


async def update_club(
    db: AsyncSession, club_id: int, current_user: User, data: ClubUpdate
) -> Club:
    club = await db.get(Club, club_id)
    if club is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Club not found.",
        )

    if club.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update your own club.",
        )

    updates = data.model_dump(exclude_unset=True)
    new_name = updates.get("name")
    if new_name is not None and new_name.lower() != club.name.lower():
        existing = await _get_club_by_name(db, new_name)
        if existing is not None and existing.id != club.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A club with this name already exists.",
            )

    for field, value in updates.items():
        setattr(club, field, value)

    await db.commit()
    await db.refresh(club)
    return club


# --------------------------------------------------------------------------
# Admin approval & Official Club badge
# --------------------------------------------------------------------------

async def list_clubs_for_admin(
    db: AsyncSession, status_filter: str | None = None
) -> list[Club]:
    stmt = select(Club)
    if status_filter is not None:
        stmt = stmt.where(Club.status == status_filter)
    stmt = stmt.order_by(Club.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def approve_club(
    db: AsyncSession,
    admin: User,
    club_id: int,
    *,
    grant_official_badge: bool = True,
) -> Club:
    club = await db.get(Club, club_id)
    if club is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Club not found.",
        )

    was_approved = club.status == ClubStatus.APPROVED

    # Idempotent: already approved with the same badge -> nothing changes,
    # no duplicate notification.
    if was_approved and club.is_official == grant_official_badge:
        return club

    club.status = ClubStatus.APPROVED
    club.is_official = grant_official_badge
    if not was_approved:
        club.approved_by_id = admin.id
        club.approved_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(club)

    # Only a real status change is notified (badge-only changes are not).
    if not was_approved:
        await dispatch_club_status_notification(
            db, club.id, approved=True, actor_id=admin.id
        )
    return club


async def _cancel_future_club_events(db: AsyncSession, club: Club) -> list[int]:
    """Notify participants and delete the club's upcoming events.

    Past and already-started events are kept. Runs inside the caller's
    transaction, so status change, notifications and deletion commit together.
    """
    now = datetime.now(timezone.utc)
    events = (
        await db.execute(
            select(Event).where(Event.club_id == club.id, Event.start_time >= now)
        )
    ).scalars().all()
    if not events:
        return []

    event_ids = [event.id for event in events]
    titles = {event.id: event.title for event in events}

    participants = (
        await db.execute(
            select(EventParticipant.event_id, EventParticipant.user_id).where(
                EventParticipant.event_id.in_(event_ids),
                EventParticipant.status.in_(
                    [ParticipationStatus.APPROVED, ParticipationStatus.PENDING]
                ),
            )
        )
    ).all()

    for event_id, user_id in participants:
        title, message = build_event_cancelled_payload(titles[event_id], club.name)
        db.add(
            Notification(
                recipient_id=user_id,
                actor_id=None,
                notification_type=NotificationType.EVENT_CANCELLED,
                title=title,
                message=message,
                club_id=club.id,
                event_id=None,  # the event is being deleted
            )
        )

    await db.execute(delete(Event).where(Event.id.in_(event_ids)))
    return event_ids


async def reject_club(db: AsyncSession, admin: User, club_id: int) -> Club:
    club = await db.get(Club, club_id)
    if club is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Club not found.",
        )

    # Idempotent: rejecting an already rejected club changes nothing.
    if club.status == ClubStatus.REJECTED:
        return club

    club.status = ClubStatus.REJECTED
    club.is_official = False
    club.approved_by_id = None
    club.approved_at = None

    cancelled_event_ids = await _cancel_future_club_events(db, club)

    await db.commit()
    await db.refresh(club)

    # Close open chats of the cancelled events
    for event_id in cancelled_event_ids:
        await manager.close_room(event_room(event_id))

    await dispatch_club_status_notification(
        db, club.id, approved=False, actor_id=admin.id
    )
    return club


async def set_official_badge(
    db: AsyncSession, admin: User, club_id: int, is_official: bool
) -> Club:
    club = await db.get(Club, club_id)
    if club is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Club not found.",
        )

    if is_official and club.status != ClubStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only approved clubs can receive the Official Club badge.",
        )

    club.is_official = is_official
    if is_official and club.approved_by_id is None:
        club.approved_by_id = admin.id
        club.approved_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(club)
    return club


# --------------------------------------------------------------------------
# Follow / Unfollow (Clubs & Users)
# --------------------------------------------------------------------------

async def follow_club(
    db: AsyncSession, follower: User, club_id: int
) -> ClubFollow:
    club = await db.get(Club, club_id)
    if club is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Club not found.",
        )

    if club.owner_id != follower.id and any(
        await block_state(db, follower.id, club.owner_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Club not found.",
        )

    if club.status != ClubStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only approved clubs can be followed.",
        )

    insert_res = await db.execute(
        pg_insert(ClubFollow)
        .values(follower_id=follower.id, club_id=club.id)
        .on_conflict_do_nothing(constraint="uq_club_follows_pair")
        .returning(ClubFollow.id)
    )
    inserted_id = insert_res.scalar_one_or_none()
    await db.commit()

    result = await db.execute(
        select(ClubFollow).where(
            ClubFollow.follower_id == follower.id,
            ClubFollow.club_id == club.id,
        )
    )
    follow_row = result.scalar_one()

    if inserted_id is not None:
        await dispatch_new_follower_notification(
            db,
            recipient_id=club.owner_id,
            actor_id=follower.id,
            club_id=club.id,
        )

    return follow_row


async def unfollow_club(
    db: AsyncSession, follower: User, club_id: int
) -> None:
    await db.execute(
        delete(ClubFollow).where(
            ClubFollow.follower_id == follower.id,
            ClubFollow.club_id == club_id,
        )
    )
    await db.commit()


async def list_club_followers(
    db: AsyncSession, club_id: int, current_user: User | None = None
) -> list[ClubFollow]:
    await get_visible_club_or_404(db, club_id, current_user)

    stmt = select(ClubFollow).where(ClubFollow.club_id == club_id)
    if current_user is not None:
        hidden = await hidden_user_ids(db, current_user.id)
        if hidden:
            stmt = stmt.where(ClubFollow.follower_id.not_in(hidden))

    stmt = stmt.order_by(ClubFollow.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_followed_clubs(db: AsyncSession, follower: User) -> list[Club]:
    hidden = await hidden_user_ids(db, follower.id)

    stmt = (
        select(Club)
        .join(ClubFollow, ClubFollow.club_id == Club.id)
        .where(
            ClubFollow.follower_id == follower.id,
            Club.status == ClubStatus.APPROVED,
        )
    )
    if hidden:
        stmt = stmt.where(Club.owner_id.not_in(hidden))

    stmt = stmt.order_by(ClubFollow.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def follow_user(
    db: AsyncSession, follower: User, target_user_id: int
) -> UserFollow:
    if target_user_id == follower.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot follow yourself.",
        )

    target = await db.get(User, target_user_id)
    if target is None or any(await block_state(db, follower.id, target_user_id)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    insert_res = await db.execute(
        pg_insert(UserFollow)
        .values(follower_id=follower.id, following_id=target_user_id)
        .on_conflict_do_nothing(constraint="uq_user_follows_pair")
        .returning(UserFollow.id)
    )
    inserted_id = insert_res.scalar_one_or_none()
    await db.commit()

    result = await db.execute(
        select(UserFollow).where(
            UserFollow.follower_id == follower.id,
            UserFollow.following_id == target_user_id,
        )
    )
    follow_row = result.scalar_one()

    if inserted_id is not None:
        await dispatch_new_follower_notification(
            db,
            recipient_id=target_user_id,
            actor_id=follower.id,
            club_id=None,
        )

    return follow_row


async def unfollow_user(
    db: AsyncSession, follower: User, target_user_id: int
) -> None:
    await db.execute(
        delete(UserFollow).where(
            UserFollow.follower_id == follower.id,
            UserFollow.following_id == target_user_id,
        )
    )
    await db.commit()


async def list_user_followers(
    db: AsyncSession, target_user_id: int, current_user: User
) -> list[UserFollow]:
    if await db.get(User, target_user_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if target_user_id != current_user.id and any(
        await block_state(db, current_user.id, target_user_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    hidden = await hidden_user_ids(db, current_user.id)
    stmt = select(UserFollow).where(UserFollow.following_id == target_user_id)
    if hidden:
        stmt = stmt.where(UserFollow.follower_id.not_in(hidden))

    stmt = stmt.order_by(UserFollow.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_followed_users(db: AsyncSession, follower: User) -> list[UserFollow]:
    hidden = await hidden_user_ids(db, follower.id)
    stmt = select(UserFollow).where(UserFollow.follower_id == follower.id)
    if hidden:
        stmt = stmt.where(UserFollow.following_id.not_in(hidden))

    stmt = stmt.order_by(UserFollow.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())

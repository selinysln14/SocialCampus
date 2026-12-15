from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from app.models.club import Club
from app.models.event import Event
from app.models.follow import ClubFollow, UserFollow
from app.models.notification import Notification, NotificationType
from app.models.user import User
from app.services.blocking import block_state, hidden_user_ids
from app.tasks.notifications import (
    CLUB_STATUS_TYPES,
    FOLLOWER_TYPES,
    PARTICIPATION_TYPES,
    build_club_status_payload,
    build_new_event_payload,
    build_new_follower_payload,
    build_participation_payload,
    is_duplicate_async,
    notify_club_status_task,
    notify_followers_new_event_task,
    notify_new_follower_task,
    notify_participation_task,
)

def _uses_savepoint_session(db: AsyncSession) -> bool:
    """True when the session is bound to an outer rolled-back test connection."""
    return isinstance(db.bind, AsyncConnection)


# --------------------------------------------------------------------------
# Notification inbox operations
# --------------------------------------------------------------------------

async def list_notifications(
    db: AsyncSession,
    user: User,
    *,
    unread_only: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> list[Notification]:
    stmt = select(Notification).where(Notification.recipient_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))

    stmt = stmt.order_by(Notification.id.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def count_unread_notifications(db: AsyncSession, user: User) -> int:
    result = await db.execute(
        select(func.count(Notification.id)).where(
            Notification.recipient_id == user.id,
            Notification.is_read.is_(False),
        )
    )
    return int(result.scalar_one())


async def mark_notification_read(
    db: AsyncSession, user: User, notification_id: int
) -> Notification:
    notification = await db.get(Notification, notification_id)
    if notification is None or notification.recipient_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )

    if not notification.is_read:
        notification.is_read = True
        await db.commit()
        await db.refresh(notification)

    return notification


async def mark_all_notifications_read(db: AsyncSession, user: User) -> int:
    result = await db.execute(
        update(Notification)
        .where(
            Notification.recipient_id == user.id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    await db.commit()
    return int(result.rowcount or 0)


async def delete_notification(
    db: AsyncSession, user: User, notification_id: int
) -> None:
    notification = await db.get(Notification, notification_id)
    if notification is None or notification.recipient_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )

    await db.delete(notification)
    await db.commit()


# --------------------------------------------------------------------------
# Async session writers (fallback / savepoint-aware execution)
# --------------------------------------------------------------------------

async def _create_new_event_notifications_async(
    db: AsyncSession, event_id: int
) -> int:
    event = await db.get(Event, event_id)
    if event is None:
        return 0

    club: Club | None = (
        await db.get(Club, event.club_id) if event.club_id is not None else None
    )

    follower_ids: set[int] = set()
    if club is not None:
        club_res = await db.execute(
            select(ClubFollow.follower_id).where(ClubFollow.club_id == club.id)
        )
        follower_ids.update(club_res.scalars().all())

    user_res = await db.execute(
        select(UserFollow.follower_id).where(
            UserFollow.following_id == event.organizer_id
        )
    )
    follower_ids.update(user_res.scalars().all())

    follower_ids.discard(event.organizer_id)
    follower_ids -= await hidden_user_ids(db, event.organizer_id)

    if not follower_ids:
        return 0

    existing_res = await db.execute(
        select(Notification.recipient_id).where(
            Notification.event_id == event.id,
            Notification.notification_type == NotificationType.NEW_EVENT,
            Notification.recipient_id.in_(follower_ids),
        )
    )
    recipients = sorted(follower_ids - set(existing_res.scalars().all()))
    if not recipients:
        return 0

    title, message = build_new_event_payload(
        event.title, club.name if club is not None else None
    )
    for recipient_id in recipients:
        db.add(
            Notification(
                recipient_id=recipient_id,
                actor_id=event.organizer_id,
                notification_type=NotificationType.NEW_EVENT,
                title=title,
                message=message,
                club_id=club.id if club is not None else None,
                event_id=event.id,
            )
        )
    await db.commit()
    return len(recipients)

async def _create_club_status_notification_async(
    db: AsyncSession, club_id: int, approved: bool, actor_id: int | None
) -> int:
    club = await db.get(Club, club_id)
    if club is None:
        return 0

    notif_type, title, message = build_club_status_payload(
        club.name, approved=approved, is_official=club.is_official
    )

    # YENİ: aynı bildirim az önce gönderildiyse tekrar oluşturma
    if await is_duplicate_async(
        db, notif_type, club.owner_id, CLUB_STATUS_TYPES, club_id=club.id
    ):
        return 0

    db.add(
        Notification(
            recipient_id=club.owner_id,
            actor_id=actor_id,
            notification_type=notif_type,
            title=title,
            message=message,
            club_id=club.id,
        )
    )
    await db.commit()
    return 1

async def _create_participation_notification_async(
    db: AsyncSession, event_id: int, recipient_id: int, actor_id: int, action: str
) -> int:
    if recipient_id == actor_id:
        return 0

    event = await db.get(Event, event_id)
    if event is None:
        return 0

    if any(await block_state(db, recipient_id, actor_id)):
        return 0

    notif_type, title, message = build_participation_payload(event.title, action)

    # YENİ: aynı bildirim az önce gönderildiyse tekrar oluşturma
    if await is_duplicate_async(
        db, notif_type, recipient_id, PARTICIPATION_TYPES,
        actor_id=actor_id, event_id=event.id,
    ):
        return 0

    db.add(
        Notification(
            recipient_id=recipient_id,
            actor_id=actor_id,
            notification_type=notif_type,
            title=title,
            message=message,
            club_id=event.club_id,
            event_id=event.id,
        )
    )
    await db.commit()
    return 1


async def _create_new_follower_notification_async(
    db: AsyncSession, recipient_id: int, actor_id: int, club_id: int | None
) -> int:
    if recipient_id == actor_id:
        return 0

    if any(await block_state(db, recipient_id, actor_id)):
        return 0

    club_name: str | None = None
    if club_id is not None:
        club = await db.get(Club, club_id)
        if club is None:
            return 0
        club_name = club.name

    # YENİ: aynı bildirim az önce gönderildiyse tekrar oluşturma
    if await is_duplicate_async(
        db, NotificationType.NEW_FOLLOWER, recipient_id, FOLLOWER_TYPES,
        actor_id=actor_id, club_id=club_id,
    ):
        return 0

    title, message = build_new_follower_payload(club_name)
    db.add(
        Notification(
            recipient_id=recipient_id,
            actor_id=actor_id,
            notification_type=NotificationType.NEW_FOLLOWER,
            title=title,
            message=message,
            club_id=club_id,
        )
    )
    await db.commit()
    return 1
# --------------------------------------------------------------------------
# Background task dispatchers (Celery .delay with savepoint/broker fallback)
# --------------------------------------------------------------------------

async def dispatch_new_event_notifications(db: AsyncSession, event_id: int) -> None:
    if _uses_savepoint_session(db):
        await _create_new_event_notifications_async(db, event_id)
        return

    try:
        notify_followers_new_event_task.delay(event_id)
    except Exception:
        await _create_new_event_notifications_async(db, event_id)


async def dispatch_club_status_notification(
    db: AsyncSession, club_id: int, *, approved: bool, actor_id: int | None = None
) -> None:
    if _uses_savepoint_session(db):
        await _create_club_status_notification_async(db, club_id, approved, actor_id)
        return

    try:
        notify_club_status_task.delay(club_id, approved, actor_id)
    except Exception:
        await _create_club_status_notification_async(db, club_id, approved, actor_id)


async def dispatch_participation_notification(
    db: AsyncSession,
    *,
    event_id: int,
    recipient_id: int,
    actor_id: int,
    action: str,
) -> None:
    if _uses_savepoint_session(db):
        await _create_participation_notification_async(
            db, event_id, recipient_id, actor_id, action
        )
        return

    try:
        notify_participation_task.delay(event_id, recipient_id, actor_id, action)
    except Exception:
        await _create_participation_notification_async(
            db, event_id, recipient_id, actor_id, action
        )


async def dispatch_new_follower_notification(
    db: AsyncSession,
    *,
    recipient_id: int,
    actor_id: int,
    club_id: int | None = None,
) -> None:
    if _uses_savepoint_session(db):
        await _create_new_follower_notification_async(
            db, recipient_id, actor_id, club_id
        )
        return

    try:
        notify_new_follower_task.delay(recipient_id, actor_id, club_id)
    except Exception:
        await _create_new_follower_notification_async(
            db, recipient_id, actor_id, club_id
        )

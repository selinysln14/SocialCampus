from sqlalchemy import or_, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import create_engine

from app.celery_app import celery_app
from app.config import settings
from app.models.block import UserBlock
from app.models.club import Club
from app.models.event import Event
from app.models.follow import ClubFollow, UserFollow
from app.models.notification import Notification, NotificationType

_sync_engine: Engine | None = None
_SyncSessionLocal: sessionmaker[Session] | None = None


def get_sync_session_factory() -> sessionmaker[Session]:
    """Lazy sync engine for Celery worker processes."""
    global _sync_engine, _SyncSessionLocal
    if _SyncSessionLocal is None:
        _sync_engine = create_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,
        )
        _SyncSessionLocal = sessionmaker(
            bind=_sync_engine,
            expire_on_commit=False,
        )
    return _SyncSessionLocal


def build_new_event_payload(event_title: str, club_name: str | None) -> tuple[str, str]:
    if club_name:
        return (
            f"New event from {club_name}",
            f"{club_name} published a new event: {event_title}.",
        )
    return (
        "New event from someone you follow",
        f"A new event was published: {event_title}.",
    )


def build_club_status_payload(
    club_name: str, approved: bool, is_official: bool
) -> tuple[str, str, str]:
    if approved:
        badge_note = " and awarded the Official Club badge" if is_official else ""
        return (
            NotificationType.CLUB_APPROVED,
            "Club approved",
            f"Your club '{club_name}' has been approved{badge_note}.",
        )
    return (
        NotificationType.CLUB_REJECTED,
        "Club application rejected",
        f"Your club application '{club_name}' was rejected.",
    )


def build_participation_payload(event_title: str, action: str) -> tuple[str, str, str]:
    if action == "request":
        return (
            NotificationType.PARTICIPATION_REQUEST,
            "New participation request",
            f"A student requested to join '{event_title}'.",
        )
    if action == "approved":
        return (
            NotificationType.PARTICIPATION_APPROVED,
            "Participation approved",
            f"Your request to join '{event_title}' has been approved.",
        )
    if action == "rejected":
        return (
            NotificationType.PARTICIPATION_REJECTED,
            "Participation rejected",
            f"Your request to join '{event_title}' was rejected.",
        )
    raise ValueError(f"Unsupported participation action: {action}")


def build_new_follower_payload(club_name: str | None) -> tuple[str, str]:
    if club_name:
        return (
            "New club follower",
            f"Someone started following '{club_name}'.",
        )
    return (
        "New follower",
        "Someone started following you.",
    )


def _hidden_ids_sync(session: Session, user_id: int) -> set[int]:
    rows = session.execute(
        select(UserBlock.blocker_id, UserBlock.blocked_id).where(
            or_(
                UserBlock.blocker_id == user_id,
                UserBlock.blocked_id == user_id,
            )
        )
    ).all()
    hidden: set[int] = set()
    for blocker_id, blocked_id in rows:
        hidden.add(blocked_id if blocker_id == user_id else blocker_id)
    return hidden


def _is_blocked_sync(session: Session, user_a: int, user_b: int) -> bool:
    row = session.execute(
        select(UserBlock.id).where(
            or_(
                (UserBlock.blocker_id == user_a) & (UserBlock.blocked_id == user_b),
                (UserBlock.blocker_id == user_b) & (UserBlock.blocked_id == user_a),
            )
        )
    ).first()
    return row is not None


@celery_app.task(
    name="notifications.notify_followers_new_event",
    bind=True,
    max_retries=3,
    default_retry_delay=5,
)
def notify_followers_new_event_task(self, event_id: int) -> int:
    """Fan out in-app notifications to followers when an event is published."""
    SessionFactory = get_sync_session_factory()
    with SessionFactory() as session:
        event = session.get(Event, event_id)
        if event is None:
            return 0

        club: Club | None = (
            session.get(Club, event.club_id) if event.club_id is not None else None
        )

        follower_ids: set[int] = set()
        if club is not None:
            club_followers = session.execute(
                select(ClubFollow.follower_id).where(ClubFollow.club_id == club.id)
            ).scalars().all()
            follower_ids.update(club_followers)

        user_followers = session.execute(
            select(UserFollow.follower_id).where(
                UserFollow.following_id == event.organizer_id
            )
        ).scalars().all()
        follower_ids.update(user_followers)

        # Exclude organizer themselves and any ghost-blocked users
        follower_ids.discard(event.organizer_id)
        follower_ids -= _hidden_ids_sync(session, event.organizer_id)

        if not follower_ids:
            return 0

        # Idempotency guard in case a Celery task is retried
        existing = set(
            session.execute(
                select(Notification.recipient_id).where(
                    Notification.event_id == event.id,
                    Notification.notification_type == NotificationType.NEW_EVENT,
                    Notification.recipient_id.in_(follower_ids),
                )
            ).scalars().all()
        )
        recipients = sorted(follower_ids - existing)
        if not recipients:
            return 0

        title, message = build_new_event_payload(
            event.title, club.name if club is not None else None
        )
        for recipient_id in recipients:
            session.add(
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
        session.commit()
        return len(recipients)


@celery_app.task(
    name="notifications.notify_club_status",
    bind=True,
    max_retries=3,
    default_retry_delay=5,
)
def notify_club_status_task(
    self, club_id: int, approved: bool, actor_id: int | None = None
) -> int:
    """Notify a club owner when an admin approves or rejects their club."""
    SessionFactory = get_sync_session_factory()
    with SessionFactory() as session:
        club = session.get(Club, club_id)
        if club is None:
            return 0

        notif_type, title, message = build_club_status_payload(
            club.name, approved=approved, is_official=club.is_official
        )
        session.add(
            Notification(
                recipient_id=club.owner_id,
                actor_id=actor_id,
                notification_type=notif_type,
                title=title,
                message=message,
                club_id=club.id,
            )
        )
        session.commit()
        return 1


@celery_app.task(
    name="notifications.notify_participation",
    bind=True,
    max_retries=3,
    default_retry_delay=5,
)
def notify_participation_task(
    self, event_id: int, recipient_id: int, actor_id: int, action: str
) -> int:
    """Notify organizer of join requests or user of request approval/rejection."""
    if recipient_id == actor_id:
        return 0

    SessionFactory = get_sync_session_factory()
    with SessionFactory() as session:
        event = session.get(Event, event_id)
        if event is None:
            return 0

        if _is_blocked_sync(session, recipient_id, actor_id):
            return 0

        notif_type, title, message = build_participation_payload(event.title, action)
        session.add(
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
        session.commit()
        return 1


@celery_app.task(
    name="notifications.notify_new_follower",
    bind=True,
    max_retries=3,
    default_retry_delay=5,
)
def notify_new_follower_task(
    self, recipient_id: int, actor_id: int, club_id: int | None = None
) -> int:
    """Notify a club owner or user when someone follows them."""
    if recipient_id == actor_id:
        return 0

    SessionFactory = get_sync_session_factory()
    with SessionFactory() as session:
        if _is_blocked_sync(session, recipient_id, actor_id):
            return 0

        club_name: str | None = None
        if club_id is not None:
            club = session.get(Club, club_id)
            if club is None:
                return 0
            club_name = club.name

        title, message = build_new_follower_payload(club_name)
        session.add(
            Notification(
                recipient_id=recipient_id,
                actor_id=actor_id,
                notification_type=NotificationType.NEW_FOLLOWER,
                title=title,
                message=message,
                club_id=club_id,
            )
        )
        session.commit()
        return 1

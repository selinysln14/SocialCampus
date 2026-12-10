from sqlalchemy import Select, select

from app.models.block import UserBlock
from app.models.event import Event
from app.models.user import User


def visible_events_for(user: User) -> Select:
    """Base query of events `user` is allowed to see.

    Ghost-block rule: events organised by someone the user blocked, or by
    someone who blocked the user, are hidden. The returned Select can be
    refined further (filters, ordering, pagination) by feed/search code.
    """
    blocked_by_me = select(UserBlock.blocked_id).where(
        UserBlock.blocker_id == user.id
    )
    blocking_me = select(UserBlock.blocker_id).where(
        UserBlock.blocked_id == user.id
    )

    return select(Event).where(
        Event.organizer_id.not_in(blocked_by_me),
        Event.organizer_id.not_in(blocking_me),
    )

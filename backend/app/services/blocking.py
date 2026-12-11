from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.block import UserBlock
from app.models.club import Club
from app.models.follow import ClubFollow, UserFollow
from app.models.user import User


async def block_user(db: AsyncSession, blocker: User, blocked_id: int) -> UserBlock:
    """Block a user. Idempotent: blocking twice returns the existing row."""
    if blocked_id == blocker.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot block yourself."
        )

    if await db.get(User, blocked_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found."
        )

    await db.execute(
        pg_insert(UserBlock)
        .values(blocker_id=blocker.id, blocked_id=blocked_id)
        .on_conflict_do_nothing(constraint="uq_user_blocks_pair")
    )

    # Remove any follow relationships in either direction when blocking
    await db.execute(
        delete(UserFollow).where(
            or_(
                (UserFollow.follower_id == blocker.id) & (UserFollow.following_id == blocked_id),
                (UserFollow.follower_id == blocked_id) & (UserFollow.following_id == blocker.id),
            )
        )
    )
    blocker_clubs = select(Club.id).where(Club.owner_id == blocker.id)
    blocked_clubs = select(Club.id).where(Club.owner_id == blocked_id)
    await db.execute(
        delete(ClubFollow).where(
            or_(
                (ClubFollow.follower_id == blocked_id) & ClubFollow.club_id.in_(blocker_clubs),
                (ClubFollow.follower_id == blocker.id) & ClubFollow.club_id.in_(blocked_clubs),
            )
        )
    )
    await db.commit()

    result = await db.execute(
        select(UserBlock).where(
            UserBlock.blocker_id == blocker.id,
            UserBlock.blocked_id == blocked_id,
        )
    )
    return result.scalar_one()


async def unblock_user(db: AsyncSession, blocker: User, blocked_id: int) -> None:
    """Remove a block. Idempotent: unblocking a non-blocked user is a no-op."""
    result = await db.execute(
        select(UserBlock).where(
            UserBlock.blocker_id == blocker.id,
            UserBlock.blocked_id == blocked_id,
        )
    )
    block = result.scalar_one_or_none()

    if block is not None:
        await db.delete(block)
        await db.commit()


async def list_blocked(db: AsyncSession, blocker: User) -> list[UserBlock]:
    result = await db.execute(
        select(UserBlock)
        .where(UserBlock.blocker_id == blocker.id)
        .order_by(UserBlock.id)
    )
    return list(result.scalars().all())


async def block_state(db: AsyncSession, user_id: int, other_id: int) -> tuple[bool, bool]:
    """Return (user_blocked_other, other_blocked_user)."""
    result = await db.execute(
        select(UserBlock.blocker_id).where(
            or_(
                (UserBlock.blocker_id == user_id) & (UserBlock.blocked_id == other_id),
                (UserBlock.blocker_id == other_id) & (UserBlock.blocked_id == user_id),
            )
        )
    )
    blockers = set(result.scalars().all())
    return user_id in blockers, other_id in blockers


async def hidden_user_ids(db: AsyncSession, user_id: int) -> set[int]:
    """Ids of users that must be invisible to `user_id` (blocked in either direction)."""
    blocked_by_me = await db.execute(
        select(UserBlock.blocked_id).where(UserBlock.blocker_id == user_id)
    )
    blocking_me = await db.execute(
        select(UserBlock.blocker_id).where(UserBlock.blocked_id == user_id)
    )
    return set(blocked_by_me.scalars().all()) | set(blocking_me.scalars().all())

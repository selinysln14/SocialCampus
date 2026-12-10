from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.message import BlockResponse
from app.services.blocking import block_user, list_blocked, unblock_user

router = APIRouter(
    prefix="/blocks",
    tags=["Blocking"]
)


@router.get("", response_model=list[BlockResponse])
async def get_blocked_users(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List the users you have blocked."""
    return await list_blocked(db, current_user)


@router.post("/{user_id}", response_model=BlockResponse, status_code=201)
async def block(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Ghost-block a user. The blocked user is never notified."""
    block_row = await block_user(db, current_user, user_id)
    return block_row


@router.delete("/{user_id}", status_code=204)
async def unblock(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Remove a block. Safe to call even if the user was not blocked."""
    await unblock_user(db, current_user, user_id)
    return Response(status_code=204)

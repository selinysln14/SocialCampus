from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.club import UserFollowResponse
from app.services.clubs import (
    follow_user,
    list_followed_users,
    list_user_followers,
    unfollow_user,
)

router = APIRouter(
    prefix="/users",
    tags=["Follows"],
)


@router.get("/me/following", response_model=list[UserFollowResponse])
async def get_users_i_follow(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List users followed by the authenticated user."""
    return await list_followed_users(db, current_user)


@router.post("/{user_id}/follow", response_model=UserFollowResponse, status_code=201)
async def follow_a_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Follow another user."""
    return await follow_user(db, current_user, user_id)


@router.delete("/{user_id}/follow", status_code=204)
async def unfollow_a_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Unfollow a user."""
    await unfollow_user(db, current_user, user_id)
    return Response(status_code=204)


@router.get("/{user_id}/followers", response_model=list[UserFollowResponse])
async def get_followers_of_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List followers of a user."""
    return await list_user_followers(db, user_id, current_user)

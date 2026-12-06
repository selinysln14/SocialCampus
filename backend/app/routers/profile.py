from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User

from app.schemas.profile import (
    ProfileUpdate,
    PrivateProfileResponse,
    PublicProfileResponse
)

from app.services.profile import (
    update_profile,
    get_user_profile
)

router = APIRouter(
    prefix="/users",
    tags= ["User Profile"]
)

@router.get("/me/profile", response_model=PrivateProfileResponse)
async def get_my_profile(
    current_user: User = Depends(get_current_user)
    ):
    return current_user

@router.patch("/me/profile", response_model=PrivateProfileResponse)
async def edit_my_profile(
    data: ProfileUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    updated_user = await update_profile(db, current_user, data)
    return updated_user

@router.get("/{user_id}/profile", response_model=PublicProfileResponse)
async def view_user_profile(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user = await get_user_profile(db, user_id, current_user)
    return user

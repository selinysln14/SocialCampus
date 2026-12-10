from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.schemas.profile import ProfileUpdate
from app.services.blocking import block_state

async def update_profile(db: AsyncSession, user: User, data: ProfileUpdate) -> User:
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)

    await db.commit()
    await db.refresh(user)
    return user

async def get_user_profile(db: AsyncSession, user_id: int, current_user: User) -> User:
    user = await db.get(User, user_id)

    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")

    if user.id != current_user.id and not user.is_profile_public:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")

    # ghost-block: blocked relations see a missing profile
    if user.id != current_user.id and any(
        await block_state(db, current_user.id, user.id)
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")

    return user
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from app.models.user import User
from app.schemas.auth import RegisterRequest, LoginRequest
from app.security import hash_password, verify_password


async def get_user_by_email(
    db: AsyncSession, email: str) -> User | None:

    result = await db.execute(select(User).where(User.email == email.lower()))

    return result.scalar_one_or_none()


async def register_user(
    db: AsyncSession, data: RegisterRequest) -> User:

    existing_user = await get_user_by_email(db, data.email)

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered."
        )

    hashed_password = await run_in_threadpool(hash_password, data.password)

    user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        email=data.email.lower(),
        password_hash=hashed_password
    )

    db.add(user)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()

        if await get_user_by_email(db, data.email) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already registered."
            )
        raise

    await db.refresh(user)

    return user


async def authenticate_user(
    db: AsyncSession, data: LoginRequest) -> User:

    user = await get_user_by_email(db, data.email)

    if user is None or not await run_in_threadpool(
        verify_password, data.password, user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )

    return user
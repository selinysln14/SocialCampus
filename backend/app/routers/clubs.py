from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user, get_optional_user
from app.models.user import User
from app.schemas.club import (
    ClubAccountRegisterRequest,
    ClubAccountRegisterResponse,
    ClubCreate,
    ClubDetailResponse,
    ClubFollowResponse,
    ClubResponse,
    ClubUpdate,
)
from app.schemas.event import ClubEventCreate, EventPrivate, EventPublic
from app.services.event_privacy import present_events, to_private
from app.services.clubs import (
    create_club,
    follow_club,
    get_club_detail,
    list_club_followers,
    list_followed_clubs,
    list_my_clubs,
    list_public_clubs,
    register_club_account,
    unfollow_club,
    update_club,
)
from app.services.participation import create_event_for_actor, list_club_events

router = APIRouter(
    prefix="/clubs",
    tags=["Clubs"],
)


@router.post(
    "/register",
    response_model=ClubAccountRegisterResponse,
    status_code=201,
)
async def register_new_club_account(
    data: ClubAccountRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """Register a dedicated club owner account and submit a pending club application."""
    user, club = await register_club_account(db, data)
    return ClubAccountRegisterResponse(user=user, club=club)


@router.post("", response_model=ClubResponse, status_code=201)
async def apply_for_club(
    data: ClubCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit a new club application (starts as 'pending' until admin approval)."""
    return await create_club(db, current_user, data)


@router.get("", response_model=list[ClubResponse])
async def get_clubs(
    category: str | None = Query(None, max_length=100),
    official_only: bool = Query(False),
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """List approved university clubs."""
    return await list_public_clubs(
        db, current_user, category=category, official_only=official_only
    )


@router.get("/me", response_model=list[ClubResponse])
async def get_my_clubs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List clubs owned by the authenticated user (including pending/rejected)."""
    return await list_my_clubs(db, current_user)


@router.get("/following", response_model=list[ClubResponse])
async def get_followed_clubs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List clubs followed by the authenticated user."""
    return await list_followed_clubs(db, current_user)


@router.get("/{club_id}", response_model=ClubDetailResponse)
async def get_club(
    club_id: int,
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve club details, Official Club badge, and follower count."""
    return await get_club_detail(db, club_id, current_user)


@router.patch("/{club_id}", response_model=ClubResponse)
async def edit_club(
    club_id: int,
    data: ClubUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update club profile details (club owner or admin)."""
    return await update_club(db, club_id, current_user, data)


@router.post("/{club_id}/follow", response_model=ClubFollowResponse, status_code=201)
async def follow_a_club(
    club_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Follow an approved club to receive notifications for its new events."""
    return await follow_club(db, current_user, club_id)


@router.delete("/{club_id}/follow", status_code=204)
async def unfollow_a_club(
    club_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Unfollow a club."""
    await unfollow_club(db, current_user, club_id)
    return Response(status_code=204)


@router.get("/{club_id}/followers", response_model=list[ClubFollowResponse])
async def get_club_followers(
    club_id: int,
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """List followers of a club."""
    return await list_club_followers(db, club_id, current_user)


@router.post("/{club_id}/events", response_model=EventPrivate, status_code=201)
async def create_club_event(
    club_id: int,
    event_data: ClubEventCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Publish an event on behalf of an approved club and notify followers."""
    event = await create_event_for_actor(
        db, current_user, event_data, club_id_override=club_id
    )
    return to_private(event)


@router.get("/{club_id}/events", response_model=list[EventPrivate | EventPublic])
async def get_club_events(
    club_id: int,
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """List events published by a club (privacy applied)."""
    events = await list_club_events(db, club_id, current_user)
    return await present_events(db, current_user, events)
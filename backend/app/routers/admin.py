from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import require_admin
from app.models.user import User
from app.schemas.club import (
    ClubApprovalRequest,
    ClubResponse,
    OfficialBadgeUpdate,
)
from app.services.clubs import (
    approve_club,
    list_clubs_for_admin,
    reject_club,
    set_official_badge,
)

router = APIRouter(
    prefix="/admin",
    tags=["Admin - Clubs"],
)


@router.get("/clubs", response_model=list[ClubResponse])
async def admin_list_clubs(
    status: Literal["pending", "approved", "rejected"] | None = Query(None),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """List club applications for admin review (optionally filtered by status)."""
    return await list_clubs_for_admin(db, status_filter=status)


@router.post("/clubs/{club_id}/approve", response_model=ClubResponse)
async def admin_approve_club(
    club_id: int,
    body: ClubApprovalRequest = ClubApprovalRequest(),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Approve a pending club and grant the Official Club badge by default."""
    return await approve_club(
        db, admin, club_id, grant_official_badge=body.grant_official_badge
    )


@router.post("/clubs/{club_id}/reject", response_model=ClubResponse)
async def admin_reject_club(
    club_id: int,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Reject a club application and revoke any Official Club badge."""
    return await reject_club(db, admin, club_id)


@router.patch("/clubs/{club_id}/official", response_model=ClubResponse)
async def admin_toggle_official_badge(
    club_id: int,
    body: OfficialBadgeUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Grant or revoke the Official Club badge on an approved club."""
    return await set_official_badge(db, admin, club_id, body.is_official)

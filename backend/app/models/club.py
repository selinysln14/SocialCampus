from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ClubStatus:
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


OFFICIAL_CLUB_BADGE = "Official Club"


class Club(Base):
    """University student club account / profile.

    Starts in 'pending' status until an admin reviews it. Approved official
    clubs carry the 'Official Club' badge and can publish club events.
    """

    __tablename__ = "clubs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_clubs_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)

    description: Mapped[str] = mapped_column(Text, nullable=False)

    category: Mapped[str | None] = mapped_column(String(100), nullable=True)

    logo_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)

    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default=ClubStatus.PENDING,
        server_default=ClubStatus.PENDING,
        nullable=False,
    )

    is_official: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False,
    )

    approved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    @property
    def badge(self) -> str | None:
        return OFFICIAL_CLUB_BADGE if self.is_official else None

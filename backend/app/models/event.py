from datetime import datetime
from sqlalchemy import CheckConstraint, Float, String, Text, DateTime, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base
from sqlalchemy import JSON, text


class EventJoinMode:
    OPEN = "open"
    REQUEST = "request"


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "join_mode IN ('open', 'request')",
            name="ck_events_join_mode",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    title: Mapped[str] = mapped_column(String(150), nullable=False)

    description: Mapped[str] = mapped_column(Text, nullable=False)

    # Kesin adres: sadece organizatör ve onaylanan katılımcılar görür
    location: Mapped[str] = mapped_column(String(255), nullable=False)

    # Herkese açık genel bölge (örn. "Kadıköy")
    area: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Kesin koordinatlar: sadece organizatör ve onaylanan katılımcılar görür
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)

    category: Mapped[str] = mapped_column(String(100), nullable=False)

    tags: Mapped[list[str]] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )

    start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    end_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    capacity: Mapped[int] = mapped_column(Integer, nullable=False)

    age_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    age_max: Mapped[int | None] = mapped_column(Integer, nullable=True)

    organizer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    club_id: Mapped[int | None] = mapped_column(
        ForeignKey("clubs.id", name="fk_events_club_id_clubs", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    join_mode: Mapped[str] = mapped_column(
        String(20),
        default=EventJoinMode.OPEN,
        server_default=EventJoinMode.OPEN,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
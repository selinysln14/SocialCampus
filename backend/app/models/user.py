from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, false, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.orm import DeclarativeBase
from app.models.base import Base
from datetime import date
from sqlalchemy import Date, Integer, JSON, text

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    first_name: Mapped[str] = mapped_column(String(100), nullable = False)

    last_name: Mapped[str] = mapped_column(String(100), nullable = False)

    email: Mapped[str] = mapped_column(String(255), unique = True, nullable = False)

    password_hash: Mapped[str] = mapped_column(String(255), nullable = False)
    department: Mapped[str | None] = mapped_column(
    String(100),
    nullable=True
    )

    year_of_study: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    birth_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    bio: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    interests: Mapped[list[str]] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )

    profile_photo_url: Mapped[str | None] = mapped_column(
        String(2048),
        nullable=True
    )

    is_profile_public: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False
    )


    is_verified: Mapped[bool] = mapped_column(
    Boolean,
    default= False,
    server_default= false(),
    nullable= False
    )

    is_admin: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    server_default =func.now(),
    nullable= False
    )
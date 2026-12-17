from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.auth import UserResponse


def _strip_non_blank(value: str, label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{label} cannot be blank.")
    return cleaned


class ClubCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(min_length=1, max_length=2000)
    category: str | None = Field(default=None, max_length=100)
    logo_url: str | None = Field(default=None, max_length=2048)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = _strip_non_blank(value, "Club name")
        if len(cleaned) < 2:
            raise ValueError("Club name must be at least 2 characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        return _strip_non_blank(value, "Club description")


class ClubAccountRegisterRequest(ClubCreate):
    """Register a dedicated club owner account and submit a club application."""

    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email_domain(cls, email: str) -> str:
        if not email.lower().endswith("@std.yeditepe.edu.tr"):
            raise ValueError("Only Yeditepe University student email addresses (@std.yeditepe.edu.tr) are allowed.")
        return email.lower()


class ClubUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, min_length=1, max_length=2000)
    category: str | None = Field(default=None, max_length=100)
    logo_url: str | None = Field(default=None, max_length=2048)

    @field_validator("name")
    @classmethod
    def validate_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Club name cannot be null.")
        cleaned = _strip_non_blank(value, "Club name")
        if len(cleaned) < 2:
            raise ValueError("Club name must be at least 2 characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def validate_optional_description(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Club description cannot be null.")
        return _strip_non_blank(value, "Club description")


class ClubApprovalRequest(BaseModel):
    grant_official_badge: bool = True


class OfficialBadgeUpdate(BaseModel):
    is_official: bool


class ClubResponse(BaseModel):
    id: int
    name: str
    description: str
    category: str | None
    logo_url: str | None
    owner_id: int
    status: str
    is_official: bool
    badge: str | None
    approved_by_id: int | None
    approved_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClubDetailResponse(ClubResponse):
    followers_count: int = 0
    is_following: bool = False


class ClubAccountRegisterResponse(BaseModel):
    user: UserResponse
    club: ClubResponse


class ClubFollowResponse(BaseModel):
    follower_id: int
    club_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserFollowResponse(BaseModel):
    follower_id: int
    following_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

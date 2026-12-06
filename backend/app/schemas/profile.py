from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProfileUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)

    department: str | None = Field(default=None, max_length=100)
    year_of_study: int | None = Field(default=None, ge=1, le=6)
    birth_date: date | None = None
    bio: str | None = Field(default=None, max_length=500)
    interests: list[str] | None = Field(default=None, max_length=20)
    profile_photo_url: str | None = Field(default=None, max_length=2048)
    is_profile_public: bool | None = None

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, value: date | None):
        if value is not None and value >= date.today():
            raise ValueError("Birth date must be in the past.")

        return value

    @field_validator("first_name", "last_name", "interests", "is_profile_public")
    @classmethod
    def validate_non_nullable_fields(cls, value):
        if value is None:
            raise ValueError("This field cannot be null.")
        return value

class PublicProfileResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    department: str | None
    year_of_study: int | None
    bio: str | None
    interests: list[str]
    profile_photo_url: str | None

    model_config = ConfigDict(from_attributes=True)


class PrivateProfileResponse(PublicProfileResponse):
    email: str
    birth_date: date | None
    is_profile_public: bool
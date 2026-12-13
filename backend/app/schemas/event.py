from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


# ---------- Girdi (oluşturma / güncelleme) ----------

class EventBase(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1)
    location: str = Field(min_length=1, max_length=255)
    area: str | None = Field(None, min_length=1, max_length=100)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    category: str = Field(min_length=1, max_length=100)
    start_time: AwareDatetime
    end_time: AwareDatetime
    capacity: int = Field(gt=0)
    age_min: int | None = Field(None, ge=0, le=120)
    age_max: int | None = Field(None, ge=0, le=120)
    tags: list[str] = Field(default_factory=list)
    join_mode: Literal["open", "request"] = "open"

    @model_validator(mode="after")
    def validate_event(self):
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must be provided together")
        if (
            self.age_min is not None
            and self.age_max is not None
            and self.age_min > self.age_max
        ):
            raise ValueError("age_min cannot be greater than age_max")
        return self


class EventCreate(EventBase):
    club_id: int | None = None


class ClubEventCreate(EventBase):
    pass


class EventUpdate(EventBase):
    pass


# ---------- Çıktı: gizlilik ----------

class EventPublic(BaseModel):
    """Onaylanmamış kullanıcı görünümü: kesin saat, adres ve koordinat YOK."""
    id: int
    title: str
    description: str
    category: str
    tags: list[str]
    capacity: int
    join_mode: str
    area: str | None
    start_date: date
    age_min: int | None
    age_max: int | None
    organizer_id: int
    club_id: int | None
    created_at: datetime
    details_visible: bool = False


class EventPrivate(EventPublic):
    """Organizatör ve onaylanan katılımcı görünümü: kesin detaylar dahil."""
    location: str
    latitude: float | None
    longitude: float | None
    start_time: datetime
    end_time: datetime
    details_visible: bool = True


class EventFeedPublic(EventPublic):
    match_score: int = 0
    matched_tags: list[str] = Field(default_factory=list)


class EventFeedPrivate(EventPrivate):
    match_score: int = 0
    matched_tags: list[str] = Field(default_factory=list)


class EventParticipantResponse(BaseModel):
    id: int
    event_id: int
    user_id: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
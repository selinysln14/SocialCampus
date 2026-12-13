from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class EventBase(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1)
    location: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=100)
    start_time: AwareDatetime
    end_time: AwareDatetime
    capacity: int = Field(gt=0)
    tags: list[str] = Field(default_factory=list)
    join_mode: Literal["open", "request"] = "open"

    @model_validator(mode="after")
    def validate_event_time(self):
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        return self


class EventCreate(EventBase):
    club_id: int | None = None


class ClubEventCreate(EventBase):
    pass


class EventUpdate(EventBase):
    pass


class EventResponse(EventBase):
    id: int
    organizer_id: int
    club_id: int | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EventParticipantResponse(BaseModel):
    id: int
    event_id: int
    user_id: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class EventFeedItem(EventResponse):
    match_score: int = 0
    matched_tags: list[str] = Field(default_factory=list)
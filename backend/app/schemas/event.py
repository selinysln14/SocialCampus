from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, AwareDatetime, model_validator


class EventBase(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1)
    location: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=100)
    start_time: AwareDatetime
    end_time: AwareDatetime
    capacity: int = Field(gt=0)
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_event_time(self):
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        return self


class EventCreate(EventBase):
    pass


class EventUpdate(EventBase):
    pass


class EventResponse(EventBase):
    id: int
    organizer_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
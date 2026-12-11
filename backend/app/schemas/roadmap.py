from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RoadmapCategory = Literal["aptitude", "dsa", "core_cs", "coding"]
RoadmapStatus = Literal["pending", "in_progress", "completed"]


class RoadmapItemBase(BaseModel):
    """Shared validated attributes for student roadmap items."""

    topic: str = Field(min_length=1, max_length=120)
    category: RoadmapCategory
    priority: int = Field(default=1, ge=1, le=10)
    status: RoadmapStatus = "pending"
    mastery_score: float = Field(default=0.0, ge=0.0, le=100.0)
    notes: str | None = None

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Topic must not be blank")
        return cleaned


class RoadmapItemCreate(RoadmapItemBase):
    """Request payload for creating a roadmap item for a student."""


class RoadmapItemUpdate(BaseModel):
    """Request payload for updating a student's roadmap item."""

    topic: str | None = Field(default=None, min_length=1, max_length=120)
    category: RoadmapCategory | None = None
    priority: int | None = Field(default=None, ge=1, le=10)
    status: RoadmapStatus | None = None
    mastery_score: float | None = Field(default=None, ge=0.0, le=100.0)
    notes: str | None = None

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Topic must not be blank")
        return cleaned


class RoadmapItemRead(RoadmapItemBase):
    """Response payload representing a RoadmapItem record."""

    id: int
    student_id: int
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

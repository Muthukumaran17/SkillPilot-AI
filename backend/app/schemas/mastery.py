from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MasteryCategory = Literal["aptitude", "dsa", "core_cs", "coding", "programming"]
MasteryClassification = Literal["weak", "developing", "strong"]


class TopicMasteryBase(BaseModel):
    """Shared validated attributes for student topic mastery records."""

    topic: str = Field(min_length=1, max_length=120)
    category: MasteryCategory
    subject_area: str | None = Field(default=None, max_length=64)
    attempts_count: int = Field(default=0, ge=0)
    correct_count: int = Field(default=0, ge=0)
    mastery_score: float = Field(default=0.0, ge=0.0, le=100.0)
    classification: MasteryClassification = "developing"

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Topic must not be blank")
        return cleaned

    @model_validator(mode="after")
    def validate_counts(self) -> "TopicMasteryBase":
        if self.correct_count > self.attempts_count:
            raise ValueError("correct_count cannot exceed attempts_count")
        return self


class TopicMasteryCreate(TopicMasteryBase):
    """Request payload for creating a topic mastery record."""


class TopicMasteryUpdate(BaseModel):
    """Request payload for partially updating a topic mastery record."""

    topic: str | None = Field(default=None, min_length=1, max_length=120)
    category: MasteryCategory | None = None
    subject_area: str | None = Field(default=None, max_length=64)
    attempts_count: int | None = Field(default=None, ge=0)
    correct_count: int | None = Field(default=None, ge=0)
    mastery_score: float | None = Field(default=None, ge=0.0, le=100.0)
    classification: MasteryClassification | None = None

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Topic must not be blank")
        return cleaned


class TopicMasteryRead(TopicMasteryBase):
    """Response payload representing a TopicMastery record."""

    id: int
    student_id: int
    last_practiced_at: datetime

    model_config = ConfigDict(from_attributes=True)

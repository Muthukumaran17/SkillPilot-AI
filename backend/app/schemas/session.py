from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DifficultyLevel = Literal["easy", "medium", "hard"]
TeachingStrategy = Literal["step_by_step", "concise", "example_driven", "balanced"]


class LearningSessionBase(BaseModel):
    """Shared attributes for LearningSession schemas."""

    focus_topic: str | None = Field(default=None, max_length=120)
    difficulty_level: DifficultyLevel = "medium"
    teaching_strategy: TeachingStrategy = "balanced"
    summary: str | None = None


class LearningSessionCreate(LearningSessionBase):
    """Request payload for starting a new learning session for a student."""

    session_number: int | None = Field(default=None, ge=1)
    ended_at: datetime | None = None


class LearningSessionUpdate(BaseModel):
    """Request payload for updating an existing learning session."""

    focus_topic: str | None = Field(default=None, max_length=120)
    difficulty_level: DifficultyLevel | None = None
    teaching_strategy: TeachingStrategy | None = None
    summary: str | None = None
    ended_at: datetime | None = None


class LearningSessionRead(LearningSessionBase):
    """Response payload representing a LearningSession record."""

    id: int
    student_id: int
    session_number: int
    started_at: datetime
    ended_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)

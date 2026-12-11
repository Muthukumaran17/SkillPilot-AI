from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PaceFeedback = Literal["too_fast", "just_right", "too_slow"]
StylePreference = Literal[
    "more_examples", "deeper_theory", "concise_hints", "step_by_step"
]


class UserFeedbackBase(BaseModel):
    """Shared validated attributes for UserFeedback schemas."""

    session_id: int | None = Field(default=None, ge=1)
    rating: int = Field(ge=1, le=5)
    pace_feedback: PaceFeedback | None = None
    style_preference: StylePreference | None = None
    comment: str | None = None
    applied_adaptation: str | None = None


class UserFeedbackCreate(UserFeedbackBase):
    """Request payload for submitting student feedback."""


class UserFeedbackUpdate(BaseModel):
    """Request payload for updating a student feedback record."""

    session_id: int | None = Field(default=None, ge=1)
    rating: int | None = Field(default=None, ge=1, le=5)
    pace_feedback: PaceFeedback | None = None
    style_preference: StylePreference | None = None
    comment: str | None = None
    applied_adaptation: str | None = None


class UserFeedbackRead(UserFeedbackBase):
    """Response payload representing a UserFeedback record."""

    id: int
    student_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

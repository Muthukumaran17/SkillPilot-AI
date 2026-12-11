from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

QuestionCategory = Literal["aptitude", "programming"]
DifficultyLevel = Literal["easy", "medium", "hard"]


class QuestionAttemptBase(BaseModel):
    """Shared validated attributes for QuestionAttempt schemas."""

    session_id: int | None = Field(default=None, ge=1)
    generated_question_id: int | None = Field(default=None, ge=1)
    topic: str = Field(min_length=1, max_length=120)
    subtopic: str | None = Field(default=None, max_length=120)
    category: QuestionCategory
    difficulty: DifficultyLevel = "medium"
    question_text: str = Field(min_length=1)
    student_answer: str | None = None
    is_correct: bool = False
    score: float = Field(default=0.0, ge=0.0, le=100.0)
    response_time_seconds: float | None = Field(default=None, ge=0.0)
    hints_used: int = Field(default=0, ge=0, le=10)
    evaluation_feedback: str | None = None

    @field_validator("hints_used", mode="before")
    @classmethod
    def coerce_hints_used(cls, value: int | None) -> int:
        return 0 if value is None else int(value)

    @field_validator("topic", "question_text")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank")
        return cleaned


class QuestionAttemptCreate(QuestionAttemptBase):
    """Request payload for recording a question attempt for a student."""


class QuestionAttemptUpdate(BaseModel):
    """Request payload for updating a question attempt or evaluation."""

    session_id: int | None = Field(default=None, ge=1)
    student_answer: str | None = None
    is_correct: bool | None = None
    score: float | None = Field(default=None, ge=0.0, le=100.0)
    evaluation_feedback: str | None = None


class QuestionAttemptRead(QuestionAttemptBase):
    """Response payload representing a QuestionAttempt record."""

    id: int
    student_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

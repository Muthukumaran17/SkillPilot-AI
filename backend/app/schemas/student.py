from datetime import datetime
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

LearningLevel = Literal["beginner", "intermediate", "advanced"]
TeachingStyle = Literal["step_by_step", "concise", "example_driven", "balanced"]


class StudentBase(BaseModel):
    """Shared validated attributes for Student schemas."""

    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    target_role: str | None = Field(default=None, max_length=120)
    target_companies: list[str] | None = None
    learning_goal: str | None = None
    current_level: LearningLevel = "beginner"
    preferred_style: TeachingStyle = "balanced"

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name must not be blank")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Invalid email address format")
        return cleaned

    @field_validator("target_companies")
    @classmethod
    def validate_target_companies(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return [item.strip() for item in value if item and item.strip()]


class StudentCreate(StudentBase):
    """Request payload for creating a student."""


class StudentUpdate(BaseModel):
    """Request payload for partially updating a student."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    target_role: str | None = Field(default=None, max_length=120)
    target_companies: list[str] | None = None
    learning_goal: str | None = None
    current_level: LearningLevel | None = None
    preferred_style: TeachingStyle | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name must not be blank")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Invalid email address format")
        return cleaned


class StudentRead(StudentBase):
    """Response payload representing a Student record."""

    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

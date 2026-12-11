from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MemoryType = Literal["weakness", "strength", "preference", "milestone", "adaptation_rule"]


class AgentMemoryBase(BaseModel):
    """Shared validated attributes for AgentMemory schemas."""

    session_id: int | None = Field(default=None, ge=1)
    memory_type: MemoryType
    topic: str | None = Field(default=None, max_length=120)
    content: str = Field(min_length=1)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Memory content must not be blank")
        return cleaned


class AgentMemoryCreate(AgentMemoryBase):
    """Request payload for storing a persistent memory for a student."""


class AgentMemoryUpdate(BaseModel):
    """Request payload for updating an existing agent memory."""

    session_id: int | None = Field(default=None, ge=1)
    memory_type: MemoryType | None = None
    topic: str | None = Field(default=None, max_length=120)
    content: str | None = Field(default=None, min_length=1)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Memory content must not be blank")
        return cleaned


class AgentMemoryRead(AgentMemoryBase):
    """Response payload representing an AgentMemory record."""

    id: int
    student_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

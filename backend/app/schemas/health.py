from typing import Literal
from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    """Database connection status payload."""

    status: Literal["connected", "disconnected"]
    database: str
    detail: str | None = None


class DatabaseDetailedHealth(BaseModel):
    """Detailed database diagnostic response for GET /api/health/db."""

    status: Literal["connected", "disconnected"]
    driver: str
    database: str
    tables: list[str] = []
    detail: str | None = None


class LLMHealthStatus(BaseModel):
    """Runtime status for Qwen 2.5 1.5B (Ollama Local) vs Deterministic Fallback."""

    configured_provider: str
    active_provider: str
    model: str
    base_url: str = "http://127.0.0.1:11434"
    ollama_connected: bool = False
    model_available: bool = False
    generation_verified: bool = False
    external_connected: bool
    fallback_active: bool
    status_code: str = "fallback"
    available_providers: list[str] = Field(default_factory=lambda: ["ollama", "fallback"])
    detail: str | None = None
    checked_at: str | None = None


class LLMProviderSelectRequest(BaseModel):
    """Safe provider selector permitting ONLY local Ollama (qwen2.5:1.5b) or Deterministic Fallback."""

    provider: str = Field(..., min_length=1, max_length=32)


class HealthResponse(BaseModel):
    """Response payload for GET /api/health."""

    status: Literal["healthy", "degraded"]
    app_name: str
    version: str
    environment: str
    database: DatabaseHealth
    llm_provider: str
    llm_status: LLMHealthStatus | None = None

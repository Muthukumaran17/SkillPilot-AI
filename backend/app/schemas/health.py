from typing import Literal
from pydantic import BaseModel


class DatabaseHealth(BaseModel):
    """Database connection status payload."""

    status: Literal["connected", "disconnected"]
    database: str
    detail: str | None = None


class HealthResponse(BaseModel):
    """Response payload for GET /api/health."""

    status: Literal["healthy", "degraded"]
    app_name: str
    version: str
    environment: str
    database: DatabaseHealth
    llm_provider: str

from fastapi import APIRouter

from app.core.config import get_settings
from app.database.session import check_database_health
from app.schemas.health import DatabaseHealth, HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return application status, version, and live MySQL connection status."""
    settings = get_settings()
    db_ok, db_error = check_database_health()

    return HealthResponse(
        status="healthy" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database=DatabaseHealth(
            status="connected" if db_ok else "disconnected",
            database=settings.db_name,
            detail=db_error,
        ),
        llm_provider=settings.llm_provider,
    )

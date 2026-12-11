from fastapi import APIRouter, HTTPException, status

from app.core.config import get_settings
from app.database.session import (
    DatabaseConnectionError,
    check_database_health,
    engine,
    get_existing_tables,
)
from app.schemas.health import (
    DatabaseDetailedHealth,
    DatabaseHealth,
    HealthResponse,
    LLMHealthStatus,
    LLMProviderSelectRequest,
)
from app.services.llm_provider import LLMProvider, set_runtime_provider_override

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return application status, version, live MySQL status, and verified Ollama/Qwen status."""
    settings = get_settings()
    db_ok, db_error = check_database_health()
    llm_check = LLMProvider(settings=settings).verify_external_connection(force=False)
    llm_status = LLMHealthStatus(**llm_check)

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
        llm_provider=llm_status.active_provider,
        llm_status=llm_status,
    )


@router.post("/health/llm/test", response_model=LLMHealthStatus)
def test_llm_connection() -> LLMHealthStatus:
    """Force live /api/tags and actual generation test against Qwen 2.5 1.5B via Ollama."""
    settings = get_settings()
    llm_check = LLMProvider(settings=settings).verify_external_connection(force=True)
    return LLMHealthStatus(**llm_check)


@router.post("/health/llm/provider", response_model=LLMHealthStatus)
def select_safe_llm_provider(payload: LLMProviderSelectRequest) -> LLMHealthStatus:
    """Safely switch runtime provider between local Qwen 2.5 ('ollama') and Deterministic Fallback ('fallback')."""
    try:
        set_runtime_provider_override(payload.provider)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    settings = get_settings()
    llm_check = LLMProvider(settings=settings).verify_external_connection(force=True)
    return LLMHealthStatus(**llm_check)


@router.get("/health/db", response_model=DatabaseDetailedHealth)
def database_health_check() -> DatabaseDetailedHealth:
    """Return detailed MySQL driver, schema, and table readiness status."""
    settings = get_settings()
    db_ok, db_error = check_database_health()
    if not db_ok:
        return DatabaseDetailedHealth(
            status="disconnected",
            driver=engine.url.drivername,
            database=settings.db_name,
            tables=[],
            detail=db_error,
        )

    try:
        tables = get_existing_tables()
    except DatabaseConnectionError as exc:
        return DatabaseDetailedHealth(
            status="disconnected",
            driver=engine.url.drivername,
            database=settings.db_name,
            tables=[],
            detail=str(exc),
        )

    return DatabaseDetailedHealth(
        status="connected",
        driver=engine.url.drivername,
        database=settings.db_name,
        tables=tables,
        detail=None,
    )

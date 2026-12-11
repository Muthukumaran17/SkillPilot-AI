from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.router import api_router
from app.core.config import get_settings
from app.database.init_db import create_tables
from app.database.session import DatabaseConnectionError, format_database_error
from app.services.common import (
    DomainValidationError,
    ResourceConflictError,
    ResourceNotFoundError,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize MySQL schema on startup while tolerating temporary DB outages."""
    try:
        create_tables()
    except DatabaseConnectionError as exc:
        logger.warning("Startup table initialization skipped (MySQL unavailable): %s", exc)
    yield


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    cors_regex = (
        r"^http://(127\.0\.0\.1|localhost):(517\d|4173)$"
        if settings.environment.strip().lower() == "development"
        else None
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=cors_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(DatabaseConnectionError)
    async def database_connection_exception_handler(
        _: Request, exc: DatabaseConnectionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database service unavailable", "error": str(exc)},
        )

    @application.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(_: Request, exc: SQLAlchemyError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": "Database operation failed",
                "error": format_database_error(exc),
            },
        )

    @application.exception_handler(ResourceNotFoundError)
    async def not_found_exception_handler(_: Request, exc: ResourceNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @application.exception_handler(ResourceConflictError)
    async def conflict_exception_handler(_: Request, exc: ResourceConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @application.exception_handler(DomainValidationError)
    async def domain_validation_exception_handler(
        _: Request, exc: DomainValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": str(exc)},
        )

    application.include_router(api_router, prefix=settings.api_prefix)
    return application


app = create_application()

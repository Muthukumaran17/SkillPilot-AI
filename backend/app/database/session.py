from collections.abc import Generator
from contextlib import contextmanager
import logging

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

if settings.database_url.drivername != "mysql+pymysql":
    raise ValueError(
        f"Unsupported database driver '{settings.database_url.drivername}'. "
        "SkillPilot AI requires mysql+pymysql."
    )

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_size=5,
    max_overflow=10,
    connect_args={"connect_timeout": 5},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for SQLAlchemy ORM models."""


class DatabaseConnectionError(Exception):
    """Raised when MySQL connectivity or schema initialization fails."""


def format_database_error(exc: Exception) -> str:
    """Return a concise error description without leaking connection secrets."""
    orig = getattr(exc, "orig", exc)
    return f"{orig.__class__.__name__}: {orig}"


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency providing a transactional database session per request."""
    db = SessionLocal()
    try:
        yield db
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database session rolled back due to SQLAlchemyError: %s", format_database_error(exc))
        raise
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Context manager for standalone service or background database transactions."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise DatabaseConnectionError(format_database_error(exc)) from exc
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_health() -> tuple[bool, str | None]:
    """Verify MySQL connectivity safely without exposing credentials."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True, None
    except SQLAlchemyError as exc:
        return False, format_database_error(exc)
    except Exception as exc:  # noqa: BLE001
        return False, format_database_error(exc)


def get_existing_tables() -> list[str]:
    """Return table names currently present in the configured MySQL database."""
    try:
        inspector = inspect(engine)
        return sorted(inspector.get_table_names())
    except SQLAlchemyError as exc:
        raise DatabaseConnectionError(format_database_error(exc)) from exc

from unittest.mock import MagicMock

from fastapi import Depends
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.database.init_db import create_tables
from app.database.session import (
    Base,
    DatabaseConnectionError,
    engine,
    get_db,
    session_scope,
)
from app.main import app


def test_sqlalchemy_uses_mysql_pymysql_driver() -> None:
    """Configured SQLAlchemy engine must use mysql+pymysql and never SQLite."""
    assert engine.url.drivername == "mysql+pymysql"
    assert engine.url.database == "skillpilot_db"


def test_expected_orm_tables_registered() -> None:
    """All core SkillPilot AI tables are registered on SQLAlchemy Base metadata."""
    expected_tables = {
        "students",
        "roadmap_items",
        "topic_masteries",
        "learning_sessions",
        "question_attempts",
        "agent_memories",
        "user_feedback",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))


def test_get_db_rolls_back_and_closes_on_sqlalchemy_error(monkeypatch) -> None:
    """get_db rolls back on SQLAlchemyError and always closes the session."""
    mock_session = MagicMock(spec=Session)
    monkeypatch.setattr("app.database.session.SessionLocal", lambda: mock_session)

    gen = get_db()
    yielded = next(gen)
    assert yielded is mock_session

    with pytest.raises(OperationalError):
        gen.throw(OperationalError("SELECT 1", {}, Exception("lost connection")))

    mock_session.rollback.assert_called_once()
    mock_session.close.assert_called_once()


def test_session_scope_commits_and_rolls_back_properly(monkeypatch) -> None:
    """session_scope commits on clean exit and wraps SQLAlchemyError into DatabaseConnectionError."""
    mock_session = MagicMock(spec=Session)
    monkeypatch.setattr("app.database.session.SessionLocal", lambda: mock_session)

    with session_scope() as db:
        assert db is mock_session

    mock_session.commit.assert_called_once()
    mock_session.close.assert_called_once()

    mock_session_err = MagicMock(spec=Session)
    mock_session_err.commit.side_effect = OperationalError("COMMIT", {}, Exception("timeout"))
    monkeypatch.setattr("app.database.session.SessionLocal", lambda: mock_session_err)

    with pytest.raises(DatabaseConnectionError, match="timeout"):
        with session_scope():
            pass

    mock_session_err.rollback.assert_called_once()
    mock_session_err.close.assert_called_once()


def test_create_tables_raises_when_mysql_unreachable(monkeypatch) -> None:
    """create_tables fails cleanly with DatabaseConnectionError when MySQL is unavailable."""
    monkeypatch.setattr(
        "app.database.init_db.check_database_health",
        lambda: (False, "OperationalError: connection refused"),
    )
    with pytest.raises(DatabaseConnectionError, match="connection refused"):
        create_tables()


def test_detailed_db_health_endpoint_reports_tables(monkeypatch) -> None:
    """GET /api/health/db reports driver, database, and inspected tables when connected."""
    monkeypatch.setattr("app.api.health.check_database_health", lambda: (True, None))
    monkeypatch.setattr(
        "app.api.health.get_existing_tables",
        lambda: ["agent_memories", "learning_sessions", "students"],
    )

    client = TestClient(app)
    response = client.get("/api/health/db")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "connected"
    assert payload["driver"] == "mysql+pymysql"
    assert payload["database"] == "skillpilot_db"
    assert payload["tables"] == ["agent_memories", "learning_sessions", "students"]


def test_database_connection_error_handler_returns_503() -> None:
    """Unhandled DatabaseConnectionError returns HTTP 503 with structured JSON."""

    def failing_dep() -> Session:
        raise DatabaseConnectionError("MySQL server unreachable")

    @app.get("/api/_test-db-error")
    def _test_route(_: Session = Depends(failing_dep)):
        return {"ok": True}

    try:
        client = TestClient(app)
        response = client.get("/api/_test-db-error")
        assert response.status_code == 503
        payload = response.json()
        assert payload["detail"] == "Database service unavailable"
        assert "MySQL server unreachable" in payload["error"]
    finally:
        app.router.routes = [
            route
            for route in app.router.routes
            if getattr(route, "path", None) != "/api/_test-db-error"
        ]

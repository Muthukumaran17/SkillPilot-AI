from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_returns_structured_payload(monkeypatch) -> None:
    """GET /api/health reports healthy status when database check succeeds."""
    monkeypatch.setattr("app.api.health.check_database_health", lambda: (True, None))
    client = TestClient(app)

    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["version"] == "0.1.0"
    assert payload["database"]["status"] == "connected"
    assert payload["database"]["database"] == "skillpilot_db"


def test_health_endpoint_reports_database_failure_gracefully(monkeypatch) -> None:
    """GET /api/health reports degraded status instead of crashing on DB error."""
    monkeypatch.setattr(
        "app.api.health.check_database_health",
        lambda: (False, "OperationalError: connection refused"),
    )
    client = TestClient(app)

    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"]["status"] == "disconnected"
    assert "connection refused" in payload["database"]["detail"]

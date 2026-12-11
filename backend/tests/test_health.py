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


def test_cors_preflight_and_get_allow_local_dev_origins(monkeypatch) -> None:
    """OPTIONS preflight and GET responses allow Vite dev origins without wildcards."""
    monkeypatch.setattr("app.api.health.check_database_health", lambda: (True, None))
    client = TestClient(app)

    for origin in (
        "http://127.0.0.1:5174",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ):
        preflight = client.options(
            "/api/students",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "accept,content-type",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == origin
        assert preflight.headers.get("access-control-allow-credentials") == "true"

        get_resp = client.get("/api/health", headers={"Origin": origin})
        assert get_resp.status_code == 200
        assert get_resp.headers.get("access-control-allow-origin") == origin
        assert get_resp.headers.get("access-control-allow-origin") != "*"

    disallowed = client.options(
        "/api/students",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert disallowed.status_code == 400
    assert "access-control-allow-origin" not in disallowed.headers

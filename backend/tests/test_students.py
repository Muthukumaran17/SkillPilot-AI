from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.database.session import get_db
from app.main import app
from app.models.student import Student
from app.services.common import ResourceConflictError, ResourceNotFoundError


def _make_student(student_id: int = 1, email: str = "arjun@college.edu") -> Student:
    now = datetime.now(timezone.utc)
    return Student(
        id=student_id,
        name="Arjun Kumar",
        email=email,
        target_role="Software Engineer",
        target_companies=["TCS", "Zoho"],
        learning_goal="Crack campus placements in 8 weeks",
        current_level="beginner",
        preferred_style="balanced",
        created_at=now,
        updated_at=now,
    )


def _override_db():
    db = MagicMock()
    try:
        yield db
    finally:
        pass


def test_create_student_success(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db
    monkeypatch.setattr(
        "app.api.students.student_service.create_student",
        lambda _db, _payload: _make_student(),
    )
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students",
            json={
                "name": "Arjun Kumar",
                "email": "Arjun@College.edu",
                "target_role": "Software Engineer",
                "target_companies": ["TCS", "Zoho"],
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["id"] == 1
        assert data["email"] == "arjun@college.edu"
    finally:
        app.dependency_overrides.clear()


def test_create_student_validation_error_invalid_email() -> None:
    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students",
            json={"name": "Arjun", "email": "not-an-email"},
        )
        assert resp.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_create_student_duplicate_email_returns_409(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db

    def raise_conflict(_db, _payload):
        raise ResourceConflictError("Student with email 'arjun@college.edu' already exists")

    monkeypatch.setattr("app.api.students.student_service.create_student", raise_conflict)
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students",
            json={"name": "Arjun", "email": "arjun@college.edu"},
        )
        assert resp.status_code == 409
        assert "already exists" in resp.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_list_get_update_delete_student(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db
    student = _make_student()
    monkeypatch.setattr(
        "app.api.students.student_service.list_students",
        lambda _db, skip=0, limit=50: [student],
    )
    monkeypatch.setattr(
        "app.api.students.student_service.get_student",
        lambda _db, student_id: student if student_id == 1 else (_ for _ in ()).throw(ResourceNotFoundError("Student not found")),
    )
    monkeypatch.setattr(
        "app.api.students.student_service.update_student",
        lambda _db, _id, _payload: student,
    )
    monkeypatch.setattr(
        "app.api.students.student_service.delete_student",
        lambda _db, _id: None,
    )

    try:
        client = TestClient(app)
        assert client.get("/api/students").status_code == 200
        assert len(client.get("/api/students").json()) == 1
        assert client.get("/api/students/1").status_code == 200
        assert client.get("/api/students/999").status_code == 404
        assert (
            client.patch("/api/students/1", json={"current_level": "intermediate"}).status_code
            == 200
        )
        assert client.delete("/api/students/1").status_code == 204
    finally:
        app.dependency_overrides.clear()

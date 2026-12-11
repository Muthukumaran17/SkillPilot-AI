from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.database.session import get_db
from app.main import app
from app.models.learning import LearningSession, QuestionAttempt
from app.services.common import ResourceNotFoundError


def _override_db():
    db = MagicMock()
    try:
        yield db
    finally:
        pass


def _make_session(session_id: int = 1, student_id: int = 1, session_number: int = 1) -> LearningSession:
    return LearningSession(
        id=session_id,
        student_id=student_id,
        session_number=session_number,
        focus_topic="Time & Work",
        difficulty_level="medium",
        teaching_strategy="step_by_step",
        summary="Diagnostic session",
        started_at=datetime.now(timezone.utc),
        ended_at=None,
    )


def _make_attempt(attempt_id: int = 1, student_id: int = 1, session_id: int = 1) -> QuestionAttempt:
    return QuestionAttempt(
        id=attempt_id,
        student_id=student_id,
        session_id=session_id,
        topic="Time & Work",
        category="aptitude",
        difficulty="medium",
        question_text="A can do work in 10 days...",
        student_answer="6 days",
        is_correct=True,
        score=100.0,
        evaluation_feedback="Correct approach.",
        created_at=datetime.now(timezone.utc),
    )


def test_learning_sessions_crud_and_isolation(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db
    session = _make_session()

    monkeypatch.setattr(
        "app.api.sessions.session_service.create_learning_session",
        lambda _db, _sid, _payload: session,
    )
    monkeypatch.setattr(
        "app.api.sessions.session_service.list_learning_sessions",
        lambda _db, sid: [session] if sid == 1 else [],
    )
    monkeypatch.setattr(
        "app.api.sessions.session_service.get_learning_session",
        lambda _db, sid, sess_id: session
        if (sid == 1 and sess_id == 1)
        else (_ for _ in ()).throw(ResourceNotFoundError("Learning session not found")),
    )
    monkeypatch.setattr(
        "app.api.sessions.session_service.update_learning_session",
        lambda _db, _sid, _sess_id, _payload: session,
    )
    monkeypatch.setattr(
        "app.api.sessions.session_service.delete_learning_session",
        lambda _db, _sid, _sess_id: None,
    )

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students/1/sessions",
            json={"focus_topic": "Time & Work", "teaching_strategy": "step_by_step"},
        )
        assert resp.status_code == 201
        assert resp.json()["session_number"] == 1

        assert client.get("/api/students/1/sessions").status_code == 200
        assert client.get("/api/students/1/sessions/1").status_code == 200
        assert client.get("/api/students/2/sessions/1").status_code == 404
        assert (
            client.patch("/api/students/1/sessions/1", json={"summary": "Completed"}).status_code
            == 200
        )
        assert client.delete("/api/students/1/sessions/1").status_code == 204
    finally:
        app.dependency_overrides.clear()


def test_question_attempts_crud_and_cross_student_session_check(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db
    attempt = _make_attempt()

    def create_attempt(_db, sid, payload):
        if payload.session_id == 999:
            raise ResourceNotFoundError(
                f"Learning session 999 not found for student {sid}"
            )
        return attempt

    monkeypatch.setattr(
        "app.api.attempts.attempt_service.create_question_attempt",
        create_attempt,
    )
    monkeypatch.setattr(
        "app.api.attempts.attempt_service.list_question_attempts",
        lambda _db, _sid, session_id=None, topic=None, category=None: [attempt],
    )
    monkeypatch.setattr(
        "app.api.attempts.attempt_service.get_question_attempt",
        lambda _db, sid, aid: attempt
        if (sid == 1 and aid == 1)
        else (_ for _ in ()).throw(ResourceNotFoundError("Question attempt not found")),
    )
    monkeypatch.setattr(
        "app.api.attempts.attempt_service.update_question_attempt",
        lambda _db, _sid, _aid, _payload: attempt,
    )
    monkeypatch.setattr(
        "app.api.attempts.attempt_service.delete_question_attempt",
        lambda _db, _sid, _aid: None,
    )

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students/1/attempts",
            json={
                "session_id": 1,
                "topic": "Time & Work",
                "category": "aptitude",
                "question_text": "A can do work in 10 days...",
                "is_correct": True,
                "score": 100.0,
            },
        )
        assert resp.status_code == 201

        # Foreign or nonexistent session_id rejected with 404
        bad_session = client.post(
            "/api/students/1/attempts",
            json={
                "session_id": 999,
                "topic": "Time & Work",
                "category": "aptitude",
                "question_text": "Sample question",
            },
        )
        assert bad_session.status_code == 404

        assert client.get("/api/students/1/attempts").status_code == 200
        assert client.get("/api/students/2/attempts/1").status_code == 404
        assert client.patch("/api/students/1/attempts/1", json={"score": 90.0}).status_code == 200
        assert client.delete("/api/students/1/attempts/1").status_code == 204
    finally:
        app.dependency_overrides.clear()


def test_question_attempt_validation_rejects_out_of_range_score() -> None:
    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students/1/attempts",
            json={
                "topic": "Arrays",
                "category": "programming",
                "question_text": "Two sum",
                "score": 150.0,
            },
        )
        assert resp.status_code == 422
    finally:
        app.dependency_overrides.clear()

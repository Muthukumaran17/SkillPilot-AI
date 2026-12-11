from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.database.session import get_db
from app.main import app
from app.models.learning import AgentMemory, UserFeedback
from app.services.common import ResourceNotFoundError


def _override_db():
    db = MagicMock()
    try:
        yield db
    finally:
        pass


def _make_memory(memory_id: int = 1, student_id: int = 1) -> AgentMemory:
    return AgentMemory(
        id=memory_id,
        student_id=student_id,
        session_id=1,
        memory_type="weakness",
        topic="Dynamic Programming",
        content="Struggles with state transition setup; benefits from tabular examples.",
        confidence=0.9,
        created_at=datetime.now(timezone.utc),
    )


def _make_feedback(feedback_id: int = 1, student_id: int = 1) -> UserFeedback:
    return UserFeedback(
        id=feedback_id,
        student_id=student_id,
        session_id=1,
        rating=5,
        pace_feedback="just_right",
        style_preference="more_examples",
        comment="Dry-run trace helped a lot",
        applied_adaptation="Increased concrete examples per concept",
        created_at=datetime.now(timezone.utc),
    )


def test_agent_memories_crud_and_isolation(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db
    memory = _make_memory()

    monkeypatch.setattr(
        "app.api.memories.memory_service.create_memory",
        lambda _db, _sid, _payload: memory,
    )
    monkeypatch.setattr(
        "app.api.memories.memory_service.list_memories",
        lambda _db, sid, memory_type=None, topic=None, session_id=None: [memory]
        if sid == 1
        else [],
    )
    monkeypatch.setattr(
        "app.api.memories.memory_service.get_memory",
        lambda _db, sid, mid: memory
        if (sid == 1 and mid == 1)
        else (_ for _ in ()).throw(ResourceNotFoundError("Agent memory not found")),
    )
    monkeypatch.setattr(
        "app.api.memories.memory_service.update_memory",
        lambda _db, _sid, _mid, _payload: memory,
    )
    monkeypatch.setattr(
        "app.api.memories.memory_service.delete_memory",
        lambda _db, _sid, _mid: None,
    )

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students/1/memories",
            json={
                "session_id": 1,
                "memory_type": "weakness",
                "topic": "Dynamic Programming",
                "content": "Struggles with state transition setup",
                "confidence": 0.9,
            },
        )
        assert resp.status_code == 201
        assert client.get("/api/students/1/memories").status_code == 200
        assert client.get("/api/students/1/memories/1").status_code == 200
        assert client.get("/api/students/2/memories/1").status_code == 404
        assert (
            client.patch("/api/students/1/memories/1", json={"confidence": 0.95}).status_code
            == 200
        )
        assert client.delete("/api/students/1/memories/1").status_code == 204
    finally:
        app.dependency_overrides.clear()


def test_user_feedback_crud_and_rating_validation(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db
    feedback = _make_feedback()

    monkeypatch.setattr(
        "app.api.feedback.feedback_service.create_feedback",
        lambda _db, _sid, _payload: feedback,
    )
    monkeypatch.setattr(
        "app.api.feedback.feedback_service.list_feedback",
        lambda _db, _sid, session_id=None: [feedback],
    )
    monkeypatch.setattr(
        "app.api.feedback.feedback_service.get_feedback",
        lambda _db, sid, fid: feedback
        if (sid == 1 and fid == 1)
        else (_ for _ in ()).throw(ResourceNotFoundError("User feedback not found")),
    )
    monkeypatch.setattr(
        "app.api.feedback.feedback_service.update_feedback",
        lambda _db, _sid, _fid, _payload: feedback,
    )
    monkeypatch.setattr(
        "app.api.feedback.feedback_service.delete_feedback",
        lambda _db, _sid, _fid: None,
    )

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students/1/feedback",
            json={
                "session_id": 1,
                "rating": 5,
                "pace_feedback": "just_right",
                "style_preference": "more_examples",
            },
        )
        assert resp.status_code == 201
        assert client.get("/api/students/1/feedback").status_code == 200
        assert client.get("/api/students/2/feedback/1").status_code == 404
        assert client.patch("/api/students/1/feedback/1", json={"rating": 4}).status_code == 200
        assert client.delete("/api/students/1/feedback/1").status_code == 204

        invalid = client.post(
            "/api/students/1/feedback",
            json={"rating": 9},
        )
        assert invalid.status_code == 422
    finally:
        app.dependency_overrides.clear()

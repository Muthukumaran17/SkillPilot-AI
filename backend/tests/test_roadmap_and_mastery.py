from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.database.session import get_db
from app.main import app
from app.models.student import RoadmapItem, TopicMastery
from app.services.common import (
    DomainValidationError,
    ResourceConflictError,
    ResourceNotFoundError,
)


def _override_db():
    db = MagicMock()
    try:
        yield db
    finally:
        pass


def _make_roadmap(item_id: int = 1, student_id: int = 1) -> RoadmapItem:
    return RoadmapItem(
        id=item_id,
        student_id=student_id,
        topic="Dynamic Programming",
        category="dsa",
        priority=1,
        status="in_progress",
        mastery_score=45.0,
        notes="Focus on memoization first",
        updated_at=datetime.now(timezone.utc),
    )


def _make_mastery(mastery_id: int = 1, student_id: int = 1) -> TopicMastery:
    return TopicMastery(
        id=mastery_id,
        student_id=student_id,
        topic="Time & Work",
        category="aptitude",
        attempts_count=10,
        correct_count=4,
        mastery_score=40.0,
        classification="weak",
        last_practiced_at=datetime.now(timezone.utc),
    )


def test_roadmap_crud_and_student_isolation(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db
    item = _make_roadmap()

    monkeypatch.setattr(
        "app.api.roadmap.roadmap_service.create_roadmap_item",
        lambda _db, _sid, _payload: item,
    )
    monkeypatch.setattr(
        "app.api.roadmap.roadmap_service.list_roadmap_items",
        lambda _db, sid, status_filter=None, category=None: [item] if sid == 1 else [],
    )
    monkeypatch.setattr(
        "app.api.roadmap.roadmap_service.get_roadmap_item",
        lambda _db, sid, iid: item
        if (sid == 1 and iid == 1)
        else (_ for _ in ()).throw(ResourceNotFoundError("Roadmap item not found")),
    )
    monkeypatch.setattr(
        "app.api.roadmap.roadmap_service.update_roadmap_item",
        lambda _db, _sid, _iid, _payload: item,
    )
    monkeypatch.setattr(
        "app.api.roadmap.roadmap_service.delete_roadmap_item",
        lambda _db, _sid, _iid: None,
    )

    try:
        client = TestClient(app)
        create_resp = client.post(
            "/api/students/1/roadmap",
            json={"topic": "Dynamic Programming", "category": "dsa", "priority": 1},
        )
        assert create_resp.status_code == 201
        assert create_resp.json()["student_id"] == 1

        assert client.get("/api/students/1/roadmap").status_code == 200
        assert client.get("/api/students/1/roadmap/1").status_code == 200
        # Student 2 cannot access Student 1's roadmap item
        assert client.get("/api/students/2/roadmap/1").status_code == 404
        assert (
            client.patch("/api/students/1/roadmap/1", json={"status": "completed"}).status_code
            == 200
        )
        assert client.delete("/api/students/1/roadmap/1").status_code == 204
    finally:
        app.dependency_overrides.clear()


def test_roadmap_validation_rejects_invalid_priority() -> None:
    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students/1/roadmap",
            json={"topic": "Graphs", "category": "dsa", "priority": 99},
        )
        assert resp.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_mastery_crud_and_validation(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db
    mastery = _make_mastery()

    monkeypatch.setattr(
        "app.api.mastery.mastery_service.create_topic_mastery",
        lambda _db, _sid, _payload: mastery,
    )
    monkeypatch.setattr(
        "app.api.mastery.mastery_service.list_topic_masteries",
        lambda _db, _sid, classification=None, category=None: [mastery],
    )
    monkeypatch.setattr(
        "app.api.mastery.mastery_service.get_topic_mastery",
        lambda _db, sid, mid: mastery
        if (sid == 1 and mid == 1)
        else (_ for _ in ()).throw(ResourceNotFoundError("Topic mastery not found")),
    )
    monkeypatch.setattr(
        "app.api.mastery.mastery_service.delete_topic_mastery",
        lambda _db, _sid, _mid: None,
    )

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/students/1/mastery",
            json={
                "topic": "Time & Work",
                "category": "aptitude",
                "attempts_count": 10,
                "correct_count": 4,
                "mastery_score": 40.0,
                "classification": "weak",
            },
        )
        assert resp.status_code == 201
        assert client.get("/api/students/1/mastery").status_code == 200
        assert client.get("/api/students/1/mastery/1").status_code == 200
        assert client.get("/api/students/2/mastery/1").status_code == 404
        assert client.delete("/api/students/1/mastery/1").status_code == 204

        # correct_count > attempts_count fails schema validation
        invalid_resp = client.post(
            "/api/students/1/mastery",
            json={
                "topic": "Graphs",
                "category": "dsa",
                "attempts_count": 2,
                "correct_count": 5,
            },
        )
        assert invalid_resp.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_mastery_conflict_and_domain_validation_errors(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db
    monkeypatch.setattr(
        "app.api.mastery.mastery_service.create_topic_mastery",
        lambda _db, _sid, _payload: (_ for _ in ()).throw(
            ResourceConflictError("Topic mastery already exists")
        ),
    )
    monkeypatch.setattr(
        "app.api.mastery.mastery_service.update_topic_mastery",
        lambda _db, _sid, _mid, _payload: (_ for _ in ()).throw(
            DomainValidationError("correct_count cannot exceed attempts_count")
        ),
    )
    try:
        client = TestClient(app)
        conflict = client.post(
            "/api/students/1/mastery",
            json={"topic": "Time & Work", "category": "aptitude"},
        )
        assert conflict.status_code == 409

        bad_update = client.patch(
            "/api/students/1/mastery/1",
            json={"correct_count": 25},
        )
        assert bad_update.status_code == 422
    finally:
        app.dependency_overrides.clear()

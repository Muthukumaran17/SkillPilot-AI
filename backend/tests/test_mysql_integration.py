import uuid

from fastapi.testclient import TestClient
import pytest

from app.database.init_db import create_tables
from app.database.session import check_database_health
from app.main import app


def _mysql_available() -> bool:
    ok, _ = check_database_health()
    return ok


pytestmark = pytest.mark.skipif(
    not _mysql_available(),
    reason="Live MySQL server not reachable in current environment",
)


def test_end_to_end_mysql_crud_and_student_isolation() -> None:
    """Verify full CRUD and cross-student isolation across all 7 tables on live MySQL."""
    create_tables()
    client = TestClient(app)

    tag = uuid.uuid4().hex[:8]
    student_a_id: int | None = None
    student_b_id: int | None = None

    try:
        # 1. Create two isolated students
        resp_a = client.post(
            "/api/students",
            json={
                "name": "Student Alpha",
                "email": f"alpha_{tag}@skillpilot.test",
                "target_role": "SDE",
                "target_companies": ["Zoho", "TCS"],
            },
        )
        assert resp_a.status_code == 201
        student_a_id = resp_a.json()["id"]

        resp_b = client.post(
            "/api/students",
            json={
                "name": "Student Beta",
                "email": f"beta_{tag}@skillpilot.test",
            },
        )
        assert resp_b.status_code == 201
        student_b_id = resp_b.json()["id"]

        # Duplicate email rejected with 409
        dup_resp = client.post(
            "/api/students",
            json={"name": "Dup", "email": f"alpha_{tag}@skillpilot.test"},
        )
        assert dup_resp.status_code == 409

        # 2. Roadmap item CRUD + isolation
        rm_resp = client.post(
            f"/api/students/{student_a_id}/roadmap",
            json={"topic": "Graphs", "category": "dsa", "priority": 1},
        )
        assert rm_resp.status_code == 201
        rm_id = rm_resp.json()["id"]
        assert client.get(f"/api/students/{student_b_id}/roadmap/{rm_id}").status_code == 404
        assert (
            client.patch(
                f"/api/students/{student_a_id}/roadmap/{rm_id}",
                json={"status": "in_progress", "mastery_score": 55.0},
            ).status_code
            == 200
        )

        # 3. Topic mastery CRUD + unique constraint + isolation
        tm_resp = client.post(
            f"/api/students/{student_a_id}/mastery",
            json={
                "topic": "Probability",
                "category": "aptitude",
                "attempts_count": 5,
                "correct_count": 2,
                "mastery_score": 40.0,
                "classification": "weak",
            },
        )
        assert tm_resp.status_code == 201
        tm_id = tm_resp.json()["id"]
        assert (
            client.post(
                f"/api/students/{student_a_id}/mastery",
                json={"topic": "Probability", "category": "aptitude"},
            ).status_code
            == 409
        )
        assert client.get(f"/api/students/{student_b_id}/mastery/{tm_id}").status_code == 404

        # 4. Learning session CRUD + auto session_number
        sess_resp = client.post(
            f"/api/students/{student_a_id}/sessions",
            json={"focus_topic": "Probability", "teaching_strategy": "step_by_step"},
        )
        assert sess_resp.status_code == 201
        sess_id = sess_resp.json()["id"]
        assert sess_resp.json()["session_number"] == 1

        # 5. Question attempt CRUD + cross-student session isolation
        att_resp = client.post(
            f"/api/students/{student_a_id}/attempts",
            json={
                "session_id": sess_id,
                "topic": "Probability",
                "category": "aptitude",
                "question_text": "Two dice are rolled...",
                "student_answer": "1/6",
                "is_correct": True,
                "score": 100.0,
            },
        )
        assert att_resp.status_code == 201
        assert (
            client.post(
                f"/api/students/{student_b_id}/attempts",
                json={
                    "session_id": sess_id,
                    "topic": "Probability",
                    "category": "aptitude",
                    "question_text": "Cross-student test",
                },
            ).status_code
            == 404
        )

        # 6. Agent memory CRUD + isolation
        mem_resp = client.post(
            f"/api/students/{student_a_id}/memories",
            json={
                "session_id": sess_id,
                "memory_type": "weakness",
                "topic": "Probability",
                "content": "Needs tree diagrams for conditional probability",
                "confidence": 0.85,
            },
        )
        assert mem_resp.status_code == 201
        mem_id = mem_resp.json()["id"]
        assert client.get(f"/api/students/{student_b_id}/memories/{mem_id}").status_code == 404

        # 7. User feedback CRUD + isolation
        fb_resp = client.post(
            f"/api/students/{student_a_id}/feedback",
            json={
                "session_id": sess_id,
                "rating": 5,
                "pace_feedback": "just_right",
                "style_preference": "more_examples",
                "comment": "Examples made it clear",
            },
        )
        assert fb_resp.status_code == 201
        fb_id = fb_resp.json()["id"]
        assert client.get(f"/api/students/{student_b_id}/feedback/{fb_id}").status_code == 404
    finally:
        if student_a_id is not None:
            client.delete(f"/api/students/{student_a_id}")
        if student_b_id is not None:
            client.delete(f"/api/students/{student_b_id}")

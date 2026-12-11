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


def test_fresh_student_end_to_end_lifecycle_and_session5_comparison() -> None:
    """Reproducible fresh-student E2E test verifying Session 1 vs Session 5 on live MySQL."""
    create_tables()
    client = TestClient(app)
    tag = uuid.uuid4().hex[:8]
    student_id: int | None = None

    try:
        # 1. Create a fresh student profile
        create_resp = client.post(
            "/api/students",
            json={
                "name": "Fresh E2E Student",
                "email": f"fresh_{tag}@skillpilot.test",
                "target_role": "Software Engineer",
                "target_companies": ["Zoho", "TCS"],
                "learning_goal": "Prepare for campus placements in 30 days",
                "current_level": "intermediate",
                "preferred_style": "balanced",
            },
        )
        assert create_resp.status_code == 201
        student_id = create_resp.json()["id"]

        # 2. Generate a learning plan
        plan_resp = client.post(
            "/api/agent/plan",
            json={
                "student_id": student_id,
                "goal": "Prepare for campus placements in 30 days",
                "study_hours_per_day": 2.0,
                "timeline_days": 30,
            },
        )
        assert plan_resp.status_code == 200
        assert plan_resp.json()["selected_agent"] == "PlanningAgent"
        assert len(plan_resp.json()["plan"]["persisted_roadmap_items"]) >= 4

        # 3. Start Session 1
        sess1_resp = client.post(
            f"/api/students/{student_id}/sessions",
            json={
                "focus_topic": "Time and Work",
                "difficulty_level": "medium",
                "teaching_strategy": "balanced",
                "summary": "Initial Session 1 baseline",
            },
        )
        assert sess1_resp.status_code == 201
        sess1_id = sess1_resp.json()["id"]
        assert sess1_resp.json()["session_number"] == 1

        # 4. Generate questions (correct_answer hidden)
        learn1_resp = client.post(
            "/api/agent/learn",
            json={
                "student_id": student_id,
                "topic": "Time and Work",
                "subject_area": "quantitative_aptitude",
                "session_id": sess1_id,
                "question_count": 1,
            },
        )
        assert learn1_resp.status_code == 200
        q1 = learn1_resp.json()["learn"]["questions"][0]
        assert "correct_answer" not in q1

        # 5. Submit an incorrect answer
        assess_resp = client.post(
            "/api/agent/assess",
            json={
                "student_id": student_id,
                "question_id": q1["question_id"],
                "session_id": sess1_id,
                "student_answer": "999 incorrect",
            },
        )
        assert assess_resp.status_code == 200
        assess_data = assess_resp.json()["assess"]

        # 6. Verify assessment and mastery updates
        assert assess_data["is_correct"] is False
        assert assess_data["score"] == 0.0
        assert assess_data["updated_mastery"]["classification"] == "weak"
        assert "Time and Work" in assess_data["detected_weak_topics"]

        # 7. Submit learning-style feedback
        fb_resp = client.post(
            f"/api/students/{student_id}/feedback",
            json={
                "session_id": sess1_id,
                "rating": 4,
                "pace_feedback": "too_fast",
                "style_preference": "step_by_step",
                "comment": "Need step-by-step explanations and slower pace",
            },
        )
        assert fb_resp.status_code == 201

        # 8. Run Adaptation Agent
        adapt_resp = client.post(
            "/api/agent/adapt",
            json={
                "student_id": student_id,
                "session_id": sess1_id,
                "focus_topic": "Time and Work",
                "apply_changes": True,
            },
        )
        assert adapt_resp.status_code == 200
        adapt_data = adapt_resp.json()["adapt"]
        assert adapt_data["recommended_teaching_style"] == "step_by_step"
        assert adapt_data["recommended_difficulty"] == "easy"

        # Close Session 1 and progress through Sessions 2..5
        client.patch(
            f"/api/students/{student_id}/sessions/{sess1_id}",
            json={"ended_at": "2026-12-10T10:30:00Z"},
        )
        for num in (2, 3, 4):
            s_resp = client.post(
                f"/api/students/{student_id}/sessions",
                json={
                    "session_number": num,
                    "focus_topic": "Time and Work",
                    "difficulty_level": "easy",
                    "teaching_strategy": "step_by_step",
                    "summary": f"Practice session {num}",
                    "ended_at": f"2026-12-10T1{num}:00:00Z",
                },
            )
            assert s_resp.status_code == 201

        # 9. Start Session 5
        sess5_resp = client.post(
            f"/api/students/{student_id}/sessions",
            json={
                "session_number": 5,
                "focus_topic": "Time and Work",
                "difficulty_level": "easy",
                "teaching_strategy": "step_by_step",
                "summary": "Session 5 adapted follow-up",
            },
        )
        assert sess5_resp.status_code == 201
        sess5_id = sess5_resp.json()["id"]

        # 10. Verify memory retrieval and changed recommendations in Session 5
        learn5_resp = client.post(
            "/api/agent/learn",
            json={
                "student_id": student_id,
                "topic": "Time and Work",
                "session_id": sess5_id,
                "question_count": 1,
            },
        )
        assert learn5_resp.status_code == 200
        learn5 = learn5_resp.json()
        assert learn5["learn"]["teaching_style"] == "step_by_step"
        assert learn5["learn"]["complexity_level"] == "easy"
        assert learn5["learn"]["questions"][0]["question_id"] != q1["question_id"]

        comp_resp = client.get(f"/api/agent/comparison/{student_id}")
        assert comp_resp.status_code == 200
        comp = comp_resp.json()
        assert comp["has_session_5"] is True
        assert comp["initial_session"]["session_number"] == 1
        assert comp["later_session"]["session_number"] == 5
        assert comp["changes"]["difficulty_changed"] is True
        assert comp["changes"]["initial_difficulty"] == "medium"
        assert comp["changes"]["later_difficulty"] == "easy"
        assert comp["changes"]["teaching_style_changed"] is True
        assert comp["changes"]["initial_teaching_style"] == "balanced"
        assert comp["changes"]["later_teaching_style"] == "step_by_step"
        assert len(comp["retrieved_memories"]) >= 2
        assert len(comp["feedback_entries"]) == 1

        # 11. Verify execution logs and database persistence
        logs_resp = client.get(f"/api/agent/execution-logs/{student_id}")
        assert logs_resp.status_code == 200
        assert len(logs_resp.json()) >= 5

        hist_resp = client.get(f"/api/agent/history/{student_id}")
        assert hist_resp.status_code == 200
        assert len(hist_resp.json()["sessions"]) == 5
        assert len(hist_resp.json()["recent_attempts"]) == 1
    finally:
        # Clean up ONLY the test student created by this test
        if student_id is not None:
            client.delete(f"/api/students/{student_id}")


def test_five_questions_and_next_chat_flow_no_duplicates_mysql() -> None:
    """Verify 'Give me five Time and Work questions' and 'next' return distinct persisted questions."""
    create_tables()
    client = TestClient(app)
    tag = uuid.uuid4().hex[:8]
    student_id: int | None = None

    try:
        resp = client.post(
            "/api/students",
            json={
                "name": "Batch Question Student",
                "email": f"batch_{tag}@skillpilot.test",
                "current_level": "intermediate",
            },
        )
        assert resp.status_code == 201
        student_id = resp.json()["id"]

        chat5 = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "message": "Give me five Time and Work questions.",
            },
        )
        assert chat5.status_code == 200
        payload5 = chat5.json()
        assert payload5["selected_agent"] == "LearningAgent"
        questions5 = payload5["learn"]["questions"]
        assert len(questions5) == 5
        ids5 = [q["question_id"] for q in questions5]
        texts5 = [q["question_text"] for q in questions5]
        assert len(set(ids5)) == 5
        assert len(set(texts5)) == 5
        for q in questions5:
            assert q["topic"] == "Time and Work"
            assert q["question_type"] == "mcq"
            assert q["session_id"] == payload5["session_id"]
            assert "correct_answer" not in q

        # Follow up with "next" in the same session -> returns a 6th distinct Time and Work question
        next_chat = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "session_id": payload5["session_id"],
                "message": "next",
            },
        )
        assert next_chat.status_code == 200
        q_next = next_chat.json()["learn"]["questions"][0]
        assert q_next["topic"] == "Time and Work"
        assert q_next["question_id"] not in ids5
        assert q_next["question_text"] not in texts5
    finally:
        if student_id is not None:
            client.delete(f"/api/students/{student_id}")

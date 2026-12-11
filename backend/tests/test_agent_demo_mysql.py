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


def test_multi_agent_demonstration_scenario_mysql() -> None:
    """Reproduce the full 8-step adaptive demonstration workflow against live MySQL."""
    create_tables()
    client = TestClient(app)
    tag = uuid.uuid4().hex[:8]
    student_id: int | None = None

    try:
        # Setup student: Goal = Campus placement preparation, Strong = Percentages, Weak = Time and Work
        student_resp = client.post(
            "/api/students",
            json={
                "name": "Demo Student",
                "email": f"demo_{tag}@skillpilot.test",
                "target_role": "Software Engineer",
                "target_companies": ["Zoho", "TCS"],
                "learning_goal": "Campus placement preparation (2 hours daily)",
                "current_level": "intermediate",
                "preferred_style": "balanced",
            },
        )
        assert student_resp.status_code == 201
        student_id = student_resp.json()["id"]

        # Seed strong topic (Percentages) and weak topic (Time and Work)
        assert (
            client.post(
                f"/api/students/{student_id}/mastery",
                json={
                    "topic": "Percentages",
                    "category": "aptitude",
                    "attempts_count": 5,
                    "correct_count": 5,
                    "mastery_score": 95.0,
                    "classification": "strong",
                },
            ).status_code
            == 201
        )
        assert (
            client.post(
                f"/api/students/{student_id}/mastery",
                json={
                    "topic": "Time and Work",
                    "category": "aptitude",
                    "attempts_count": 4,
                    "correct_count": 1,
                    "mastery_score": 25.0,
                    "classification": "weak",
                },
            ).status_code
            == 201
        )

        # Step 1: Student asks for a placement preparation plan -> PlanningAgent
        plan_resp = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "message": "Create a 30-day campus placement preparation plan",
                "study_hours_per_day": 2.0,
                "timeline_days": 30,
            },
        )
        assert plan_resp.status_code == 200
        plan_data = plan_resp.json()
        assert plan_data["selected_agent"] == "PlanningAgent"
        assert len(plan_data["plan"]["persisted_roadmap_items"]) >= 4

        # Step 2: Student requests aptitude questions -> LearningAgent (no correct_answer leaked)
        learn1_resp = client.post(
            "/api/agent/learn",
            json={
                "student_id": student_id,
                "topic": "Time and Work",
                "subject_area": "quantitative_aptitude",
                "question_count": 1,
            },
        )
        assert learn1_resp.status_code == 200
        learn1 = learn1_resp.json()
        assert learn1["selected_agent"] == "LearningAgent"
        q1 = learn1["learn"]["questions"][0]
        assert "correct_answer" not in q1

        # Step 3 & 4: Student submits wrong answer -> AssessmentAgent identifies weak Time and Work
        assess_resp = client.post(
            "/api/agent/assess",
            json={
                "student_id": student_id,
                "question_id": q1["question_id"],
                "session_id": learn1["session_id"],
                "student_answer": "wrong answer 999",
            },
        )
        assert assess_resp.status_code == 200
        assess_data = assess_resp.json()
        assert assess_data["selected_agent"] == "AssessmentAgent"
        assert assess_data["assess"]["is_correct"] is False
        assert "Time and Work" in assess_data["assess"]["detected_weak_topics"]

        # Step 5: AdaptationAgent recommends targeted practice
        adapt1_resp = client.post(
            "/api/agent/adapt",
            json={"student_id": student_id, "session_id": learn1["session_id"]},
        )
        assert adapt1_resp.status_code == 200
        assert "Time and Work" in adapt1_resp.json()["adapt"]["prioritized_weak_topics"]

        # Step 6: Student provides feedback requesting step-by-step explanations
        fb_resp = client.post(
            f"/api/students/{student_id}/feedback",
            json={
                "session_id": learn1["session_id"],
                "rating": 4,
                "pace_feedback": "too_fast",
                "style_preference": "step_by_step",
                "comment": "Please give step-by-step explanations",
            },
        )
        assert fb_resp.status_code == 201

        # Step 7: AdaptationAgent + Memory Manager persist preference and adaptation rule
        adapt2_resp = client.post(
            "/api/agent/adapt",
            json={"student_id": student_id, "session_id": learn1["session_id"]},
        )
        assert adapt2_resp.status_code == 200
        adapt2 = adapt2_resp.json()["adapt"]
        assert adapt2["recommended_teaching_style"] == "step_by_step"
        assert adapt2["recommended_difficulty"] == "easy"
        assert adapt2["persisted_rule_memory_id"] is not None

        # Close Session 1
        client.patch(
            f"/api/students/{student_id}/sessions/{learn1['session_id']}",
            json={"ended_at": "2026-12-10T10:00:00Z"},
        )

        # Step 8: Student starts a new session -> retrieves stored memories & adapts behavior
        sess2_resp = client.post(
            f"/api/students/{student_id}/sessions",
            json={"focus_topic": "Time and Work"},
        )
        assert sess2_resp.status_code == 201
        sess2_id = sess2_resp.json()["id"]

        learn2_resp = client.post(
            "/api/agent/learn",
            json={
                "student_id": student_id,
                "topic": "Time and Work",
                "session_id": sess2_id,
                "question_count": 1,
            },
        )
        assert learn2_resp.status_code == 200
        learn2 = learn2_resp.json()
        assert learn2["learn"]["teaching_style"] == "step_by_step"
        assert learn2["learn"]["complexity_level"] == "easy"
        # Non-repetitive question in Session 2
        assert learn2["learn"]["questions"][0]["question_id"] != q1["question_id"]

        # Verify persisted agent history and execution logs in MySQL
        logs_resp = client.get(f"/api/agent/execution-logs/{student_id}")
        assert logs_resp.status_code == 200
        assert len(logs_resp.json()) >= 6

        hist_resp = client.get(f"/api/agent/history/{student_id}")
        assert hist_resp.status_code == 200
        assert len(hist_resp.json()["memories"]) >= 2
        assert len(hist_resp.json()["feedback_entries"]) == 1
    finally:
        if student_id is not None:
            client.delete(f"/api/students/{student_id}")

import uuid

from fastapi.testclient import TestClient
import pytest

from app.agents.orchestrator import classify_chat_intent
from app.core.config import Settings
from app.database.init_db import create_tables
from app.database.session import check_database_health
from app.evaluation.evaluator import evaluate_student_answer
from app.evaluation.questions import (
    QuestionTemplate,
    QuestionValidationError,
    validate_generated_question,
)
from app.main import app
from app.services.llm_provider import LLMProvider, set_runtime_provider_override
from pydantic import BaseModel


def _mysql_available() -> bool:
    ok, _ = check_database_health()
    return ok


def test_intent_classification_all_natural_language_patterns() -> None:
    assert classify_chat_intent("Give me five aptitude questions.") == "learn"
    assert classify_chat_intent("Ask me Time and Work questions.") == "learn"
    assert classify_chat_intent("Explain percentages.") == "learn"
    assert classify_chat_intent("Teach me Python loops.") == "learn"
    assert classify_chat_intent("Create a 30-day placement preparation plan.") == "plan"
    assert classify_chat_intent("Give me another question.") == "learn"
    assert classify_chat_intent("give me another one") == "learn"
    assert classify_chat_intent("continue") == "learn"
    assert classify_chat_intent("ask me the next question") == "learn"
    assert classify_chat_intent("Check my answer: 6 days") == "assess"
    assert classify_chat_intent("Explain why my answer is incorrect.") == "explain_mistake"
    assert classify_chat_intent("Explain my answer.") == "explain_mistake"
    assert classify_chat_intent("Make the questions easier.") == "adapt"
    assert classify_chat_intent("Give me a harder question.") == "learn"
    assert classify_chat_intent("Show my learning progress.") == "progress"
    assert classify_chat_intent("What is the weather in Tokyo today?") == "clarify"


def test_numerical_question_validation_and_evaluation() -> None:
    valid_num = QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Percentages",
        category="aptitude",
        difficulty="medium",
        question_format="numerical",
        question_text="A candidate scored 144 out of 180. What is the percentage?",
        options=None,
        correct_answer="80%",
        explanation="144 / 180 = 0.8 = 80%",
        learning_objective="Compute percentages",
        hints=["Divide 144 by 180"],
    )
    validate_generated_question(valid_num)

    invalid_num = QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Percentages",
        category="aptitude",
        difficulty="easy",
        question_format="numerical",
        question_text="What is the numeric result of 10 + 20?",
        options=None,
        correct_answer="thirty",
        explanation="10 + 20 = 30",
        learning_objective="Add numbers",
        hints=[],
    )
    with pytest.raises(QuestionValidationError, match="numeric value"):
        validate_generated_question(invalid_num)

    ok_outcome = evaluate_student_answer(
        question_text=valid_num.question_text,
        correct_answer=valid_num.correct_answer,
        explanation=valid_num.explanation,
        student_answer="80",
        question_format="numerical",
    )
    assert ok_outcome.is_correct is True
    assert ok_outcome.score == 100.0

    bad_outcome = evaluate_student_answer(
        question_text=valid_num.question_text,
        correct_answer=valid_num.correct_answer,
        explanation=valid_num.explanation,
        student_answer="72",
        question_format="numerical",
    )
    assert bad_outcome.is_correct is False
    assert bad_outcome.score == 0.0


def test_llm_provider_ollama_fallback_when_unavailable() -> None:
    class _Out(BaseModel):
        msg: str

    settings_offline = Settings(
        llm_provider="ollama",
        ollama_base_url="",
        ollama_model="qwen2.5:1.5b",
    )
    res_offline = LLMProvider(settings=settings_offline).generate_structured(
        system_prompt="Return JSON",
        user_prompt="Hello",
        response_model=_Out,
        fallback_builder=lambda: _Out(msg="honest-fallback"),
    )
    assert res_offline.used_fallback is True
    assert res_offline.provider_used == "fallback"
    assert res_offline.data.msg == "honest-fallback"


@pytest.mark.skipif(
    not _mysql_available(),
    reason="Live MySQL server not reachable in current environment",
)
def test_complete_repair_workflows_live_mysql() -> None:
    """Verify full chat orchestration, persistence across refresh, duplicate guard, and deterministic bank limits."""
    create_tables()
    set_runtime_provider_override("fallback")
    client = TestClient(app)
    tag = uuid.uuid4().hex[:8]
    student_id: int | None = None

    try:
        s_resp = client.post(
            "/api/students",
            json={
                "name": "Repair Audit Student",
                "email": f"repair_{tag}@skillpilot.test",
                "learning_goal": "Campus placement preparation",
                "current_level": "beginner",
                "preferred_style": "balanced",
            },
        )
        assert s_resp.status_code == 201
        student_id = s_resp.json()["id"]

        # 1. Unsupported message -> OrchestratorAgent clarification (not random Time and Work question)
        clarify = client.post(
            "/api/agent/chat",
            json={"student_id": student_id, "message": "What is the weather outside?"},
        )
        assert clarify.status_code == 200
        assert clarify.json()["selected_agent"] == "OrchestratorAgent"
        assert clarify.json()["learn"] is None

        # 2. Teach me Python loops -> LearningAgent on Python Loops & Control Flow
        loops = client.post(
            "/api/agent/chat",
            json={"student_id": student_id, "message": "Teach me Python loops."},
        )
        assert loops.status_code == 200
        loops_data = loops.json()
        assert loops_data["selected_agent"] == "LearningAgent"
        assert loops_data["learn"]["topic"] == "Python Loops & Control Flow"
        assert len(loops_data["learn"]["questions"]) == 1
        session_id = loops_data["session_id"]

        # 3. Verify pending_questions and active_session persist in /history for F5 refresh recovery
        hist1 = client.get(f"/api/agent/history/{student_id}")
        assert hist1.status_code == 200
        hist1_data = hist1.json()
        assert hist1_data["active_session"]["id"] == session_id
        assert len(hist1_data["pending_questions"]) == 1
        q_loop = hist1_data["pending_questions"][0]
        assert "correct_answer" not in q_loop

        # 4. Submit incorrect answer -> AssessmentAgent persists QuestionAttempt.generated_question_id
        assess1 = client.post(
            "/api/agent/assess",
            json={
                "student_id": student_id,
                "question_id": q_loop["question_id"],
                "session_id": session_id,
                "student_answer": "999",
            },
        )
        assert assess1.status_code == 200
        assert assess1.json()["assess"]["is_correct"] is False
        assert assess1.json()["assess"]["next_recommendation"]

        # 5. Duplicate submission on same question_id rejected with HTTP 409 Conflict
        dup_assess = client.post(
            "/api/agent/assess",
            json={
                "student_id": student_id,
                "question_id": q_loop["question_id"],
                "session_id": session_id,
                "student_answer": "6",
            },
        )
        assert dup_assess.status_code == 409

        # 6. "Explain why my answer is incorrect." reviews persisted attempt without creating duplicate
        explain = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "session_id": session_id,
                "message": "Explain why my answer is incorrect.",
            },
        )
        assert explain.status_code == 200
        assert "999" in explain.json()["response_message"]
        attempts_after_explain = client.get(f"/api/students/{student_id}/attempts").json()
        assert len(attempts_after_explain) == 1
        assert attempts_after_explain[0]["generated_question_id"] == q_loop["question_id"]

        # 7. "Make the questions easier." routes to AdaptationAgent
        easier = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "session_id": session_id,
                "message": "Make the questions easier.",
            },
        )
        assert easier.status_code == 200
        assert easier.json()["selected_agent"] == "AdaptationAgent"
        assert easier.json()["adapt"]["recommended_difficulty"] == "easy"

        # 8. "Show my learning progress." returns real MySQL progress summary
        progress = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "session_id": session_id,
                "message": "Show my learning progress.",
            },
        )
        assert progress.status_code == 200
        assert progress.json()["selected_agent"] == "OrchestratorAgent"
        assert "Python Loops & Control Flow" in progress.json()["response_message"]

        # 9. Request 5 Time and Work MCQs -> returns 5 distinct MCQs + continues cleanly via "give me another one"
        tw5 = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "session_id": session_id,
                "message": "Give me five Time and Work questions with multiple-choice options.",
            },
        )
        assert tw5.status_code == 200
        tw5_qs = tw5.json()["learn"]["questions"]
        assert len(tw5_qs) == 5
        tw5_ids = {q["question_id"] for q in tw5_qs}
        assert len(tw5_ids) == 5
        assert all(q["question_type"] == "mcq" and q["options"] for q in tw5_qs)

        another = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "session_id": session_id,
                "message": "give me another one",
            },
        )
        assert another.status_code == 200
        q_another = another.json()["learn"]["questions"][0]
        assert q_another["question_id"] not in tw5_ids

        # 10. Request 5 questions on a narrower topic ("Number Series" has 2) -> NO cross-topic substitution!
        ns5 = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "session_id": session_id,
                "message": "Give me five Number Series questions.",
            },
        )
        assert ns5.status_code == 200
        ns5_payload = ns5.json()["learn"]
        assert 1 <= len(ns5_payload["questions"]) == 2
        assert all(q["topic"] == "Number Series" for q in ns5_payload["questions"])
        assert all(q["subject_area"] == "logical_reasoning" for q in ns5_payload["questions"])
        assert all("correct_answer" not in q for q in ns5_payload["questions"])
        assert ns5_payload["bank_limitation_note"] is not None
        assert "Number Series" in ns5_payload["bank_limitation_note"]

        # 11. Exhaust remaining Time and Work MCQs -> refuses Coding-Decoding substitution honestly
        tw_more = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "session_id": session_id,
                "message": "Give me five Time and Work multiple-choice questions.",
            },
        )
        assert tw_more.status_code == 200
        tw_more_payload = tw_more.json()["learn"]
        assert all(q["topic"] == "Time and Work" for q in tw_more_payload["questions"])
        tw_empty = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_id,
                "session_id": session_id,
                "message": "Give me one Time and Work multiple-choice question.",
            },
        )
        assert tw_empty.status_code == 200
        assert tw_empty.json()["learn"]["questions"] == []
        assert "No matching" in tw_empty.json()["response_message"]

        # 12. Percentages, Logical Reasoning, and Programming Fundamentals each stay strictly on topic/subject
        for prompt, expected_subject, expected_topic in (
            ("Give me a Percentages question.", "quantitative_aptitude", "Percentages"),
            ("Give me a Logical Reasoning aptitude question.", "logical_reasoning", None),
            ("Give me a Programming Fundamentals question.", "programming_fundamentals", None),
        ):
            r = client.post(
                "/api/agent/chat",
                json={
                    "student_id": student_id,
                    "session_id": session_id,
                    "message": prompt,
                },
            )
            assert r.status_code == 200
            qs = r.json()["learn"]["questions"]
            assert len(qs) == 1
            assert qs[0]["subject_area"] == expected_subject
            if expected_topic is not None:
                assert qs[0]["topic"] == expected_topic
            assert "correct_answer" not in qs[0]
    finally:
        set_runtime_provider_override(None)
        if student_id is not None:
            client.delete(f"/api/students/{student_id}")

from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import pytest

from app.agents.orchestrator import (
    MainOrchestrator,
    _infer_question_count,
    classify_chat_intent,
)
from app.database.session import get_db
from app.evaluation.questions import (
    QUESTION_BANK,
    QuestionTemplate,
    QuestionValidationError,
    select_non_repetitive_question,
    select_non_repetitive_questions_batch,
    validate_generated_question,
    validate_question_selection,
)
from app.main import app
from app.memory.manager import retrieve_relevant_memories
from app.models.learning import AgentMemory
from app.schemas.agent import (
    AdaptationPayload,
    AgentActivityTrace,
    AgentOrchestrationResponse,
    AssessPayload,
    DailyStudyTask,
    GeneratedQuestionPublic,
    LearnPayload,
    PlanPayload,
    ToolExecutionSummary,
)
from app.schemas.mastery import TopicMasteryRead


def _override_db():
    db = MagicMock()
    try:
        yield db
    finally:
        pass


def test_orchestrator_chat_intent_routing() -> None:
    assert classify_chat_intent("Create a 30 days placement study plan") == "plan"
    assert classify_chat_intent("Give me an aptitude question on Time and Work") == "learn"
    assert classify_chat_intent("next") == "learn"
    assert classify_chat_intent("next question") == "learn"
    assert classify_chat_intent("another question") == "learn"
    assert classify_chat_intent("Check my answer: 6 days") == "assess"
    assert classify_chat_intent("6 days", has_question_id=True) == "assess"
    assert classify_chat_intent("Lessons are too fast, please adapt to step-by-step") == "adapt"
    assert _infer_question_count("Give me five Time and Work questions.") == 5
    assert _infer_question_count("Give me 3 coding questions") == 3
    assert _infer_question_count("next") == 1


def test_question_validation_and_non_repetitive_selection() -> None:
    for template in QUESTION_BANK:
        validate_generated_question(template)

    bad_mcq = QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Percentages",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text="What is 10% of 200?",
        options=["10", "20", "30"],
        correct_answer="99",  # Not in options!
        explanation="10% of 200 is 20.",
        learning_objective="Compute percentages",
        hints=[],
    )
    with pytest.raises(QuestionValidationError, match="must match one of the provided options"):
        validate_generated_question(bad_mcq)

    first = select_non_repetitive_question(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        difficulty="easy",
        seen_question_texts=set(),
    )
    second = select_non_repetitive_question(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        difficulty="easy",
        seen_question_texts={first.question_text.strip()},
    )
    assert first.question_text != second.question_text


def test_question_selection_strict_topic_subject_difficulty_no_substitution() -> None:
    # 1. Exhaust all Time and Work MCQs -> MUST NOT silently substitute Coding-Decoding or Percentages
    all_tw_texts = {q.question_text.strip() for q in QUESTION_BANK if q.topic == "Time and Work"}
    exhausted_batch, note = select_non_repetitive_questions_batch(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        difficulty="medium",
        count=1,
        seen_question_texts=all_tw_texts,
        prefer_mcq=True,
    )
    assert exhausted_batch == []
    assert note is not None
    assert "No matching unseen question is available" in note

    # 2. Unknown topic returns empty list + explicit note (never falls back to general QUESTION_BANK)
    unknown_batch, unknown_note = select_non_repetitive_questions_batch(
        subject_area="quantitative_aptitude",
        topic="Quantum Gravity",
        difficulty="easy",
        count=1,
        seen_question_texts=set(),
    )
    assert unknown_batch == []
    assert unknown_note is not None
    assert "No matching question is available" in unknown_note

    # 3. Conflicting subject_area + topic returns empty list cleanly
    conflict_batch, conflict_note = select_non_repetitive_questions_batch(
        subject_area="logical_reasoning",
        topic="Time and Work",
        difficulty="easy",
        count=1,
        seen_question_texts=set(),
    )
    assert conflict_batch == []
    assert conflict_note is not None

    # 4. Separate validation tests for Time and Work, Percentages, Logical Reasoning, Programming Fundamentals
    subjects_and_topics = [
        ("quantitative_aptitude", "Time and Work", "easy"),
        ("quantitative_aptitude", "Percentages", "medium"),
        ("logical_reasoning", None, "easy"),
        ("programming_fundamentals", None, "medium"),
    ]
    for subj, top, diff in subjects_and_topics:
        items, _ = select_non_repetitive_questions_batch(
            subject_area=subj,  # type: ignore[arg-type]
            topic=top,
            difficulty=diff,  # type: ignore[arg-type]
            count=2,
            seen_question_texts=set(),
            strict_difficulty=True,
        )
        assert len(items) >= 1
        for item in items:
            validate_question_selection(
                item,
                expected_subject_area=subj,
                expected_topic=top,
                expected_difficulty=diff,
                strict_difficulty=True,
            )

    # 5. Direct validator catches subject, topic, and strict difficulty mismatches
    coding_q = next(q for q in QUESTION_BANK if q.topic == "Coding-Decoding")
    with pytest.raises(QuestionValidationError, match="Subject mismatch"):
        validate_question_selection(coding_q, expected_subject_area="quantitative_aptitude")
    with pytest.raises(QuestionValidationError, match="Topic mismatch"):
        validate_question_selection(coding_q, expected_topic="Time and Work")
    with pytest.raises(QuestionValidationError, match="Difficulty mismatch"):
        validate_question_selection(coding_q, expected_difficulty="hard", strict_difficulty=True)


def test_memory_retrieval_ranks_topic_and_rules_first(monkeypatch) -> None:
    now = datetime.now(timezone.utc)
    memories = [
        AgentMemory(
            id=1,
            student_id=1,
            session_id=None,
            memory_type="milestone",
            topic="General",
            content="Started placement prep",
            confidence=0.8,
            created_at=now,
        ),
        AgentMemory(
            id=2,
            student_id=1,
            session_id=1,
            memory_type="weakness",
            topic="Time and Work",
            content="Struggles with LCM unit-work setup",
            confidence=0.9,
            created_at=now,
        ),
    ]
    monkeypatch.setattr(
        "app.memory.manager.memory_service.list_memories",
        lambda _db, _sid: memories,
    )

    ranked = retrieve_relevant_memories(
        MagicMock(),
        1,
        query_text="Help me practice Time and Work",
        topic="Time and Work",
    )
    assert ranked[0].id == 2


def test_agent_endpoints_and_authorization_guard(monkeypatch) -> None:
    app.dependency_overrides[get_db] = _override_db

    activity = AgentActivityTrace(
        selected_agent="LearningAgent",
        request_type="learn",
        retrieved_context_summary="Student=Demo",
        tools_executed=[
            ToolExecutionSummary(
                tool_name="generate_questions",
                status="success",
                summary="Generated 1 question",
            )
        ],
        decision="Generated 1 easy question",
        rationale="Weak topic focus",
        provider_used="fallback",
        used_fallback=True,
        fallback_reason="LLM_PROVIDER is set to fallback",
        execution_time_ms=12,
    )

    learn_response = AgentOrchestrationResponse(
        student_id=1,
        session_id=10,
        request_type="learn",
        selected_agent="LearningAgent",
        response_message="Prepared 1 easy practice question on Time and Work.",
        recommended_next_actions=["Submit your answer"],
        learn=LearnPayload(
            topic="Time and Work",
            explanation="Step-by-step guide",
            complexity_level="easy",
            teaching_style="step_by_step",
            questions=[
                GeneratedQuestionPublic(
                    question_id=42,
                    session_id=10,
                    subject_area="quantitative_aptitude",
                    topic="Time and Work",
                    category="aptitude",
                    difficulty="easy",
                    question_type="mcq",
                    question_format="mcq",
                    question_text="A can do a job in 10 days...",
                    options=["5 days", "6 days", "8 days", "12 days"],
                    hints=["Use LCM"],
                    learning_objective="Compute work rates",
                )
            ],
        ),
        agent_activity=activity,
    )

    plan_response = AgentOrchestrationResponse(
        student_id=1,
        request_type="plan",
        selected_agent="PlanningAgent",
        response_message="Plan ready",
        plan=PlanPayload(
            goal_summary="30-day plan",
            study_hours_per_day=2.0,
            timeline_days=30,
            prioritized_subjects=["Quantitative Aptitude"],
            daily_tasks=[
                DailyStudyTask(
                    day_range="Days 1-7",
                    subject_area="Quantitative Aptitude",
                    topic="Time and Work",
                    duration_minutes=45,
                    objective="Master unit rates",
                    priority=1,
                )
            ],
        ),
        agent_activity=activity.model_copy(
            update={"selected_agent": "PlanningAgent", "request_type": "plan"}
        ),
    )

    assess_response = AgentOrchestrationResponse(
        student_id=1,
        request_type="assess",
        selected_agent="AssessmentAgent",
        response_message="Correct!",
        assess=AssessPayload(
            attempt_id=5,
            topic="Time and Work",
            is_correct=True,
            score=100.0,
            correct_answer="6 days",
            explanation="LCM(10,15)=30...",
            mistakes_identified=[],
            updated_mastery=TopicMasteryRead(
                id=1,
                student_id=1,
                topic="Time and Work",
                category="aptitude",
                attempts_count=1,
                correct_count=1,
                mastery_score=100.0,
                classification="strong",
                last_practiced_at=datetime.now(timezone.utc),
            ),
            detected_weak_topics=[],
            detected_strong_topics=["Time and Work"],
            next_recommendation="Advance to medium",
        ),
        agent_activity=activity.model_copy(
            update={"selected_agent": "AssessmentAgent", "request_type": "assess"}
        ),
    )

    adapt_response = AgentOrchestrationResponse(
        student_id=1,
        request_type="adapt",
        selected_agent="AdaptationAgent",
        response_message="Adapted to step_by_step",
        adapt=AdaptationPayload(
            recommended_difficulty="easy",
            recommended_teaching_style="step_by_step",
            prioritized_weak_topics=["Time and Work"],
            recommendations=["Focus on Time and Work"],
            adaptation_reason="Feedback requested step-by-step explanations.",
            memories_used=2,
            feedback_entries_used=1,
        ),
        agent_activity=activity.model_copy(
            update={"selected_agent": "AdaptationAgent", "request_type": "adapt"}
        ),
    )

    mock_orch = MagicMock(spec=MainOrchestrator)
    mock_orch.run_chat.return_value = learn_response
    mock_orch.run_plan.return_value = plan_response
    mock_orch.run_learn.return_value = learn_response
    mock_orch.run_assess.return_value = assess_response
    mock_orch.run_adapt.return_value = adapt_response

    monkeypatch.setattr("app.api.agent.get_orchestrator", lambda: mock_orch)
    monkeypatch.setattr("app.api.agent.list_execution_logs", lambda _db, _sid, limit=30: [])
    monkeypatch.setattr(
        "app.api.agent.get_agent_history",
        lambda _db, sid: {
            "student_id": sid,
            "sessions": [],
            "recent_attempts": [],
            "memories": [],
            "feedback_entries": [],
            "recent_executions": [],
        },
    )
    monkeypatch.setattr(
        "app.api.agent.get_session_comparison",
        lambda _db, sid: {
            "student_id": sid,
            "student_name": "Demo",
            "initial_goal": "Placements",
            "target_role": "SDE",
            "current_level": "intermediate",
            "preferred_style": "step_by_step",
            "total_sessions": 0,
            "has_session_5": False,
            "initial_session": None,
            "later_session": None,
            "topic_masteries": [],
            "assessment_attempts": [],
            "feedback_entries": [],
            "retrieved_memories": [],
            "changes": {
                "difficulty_changed": False,
                "initial_difficulty": None,
                "later_difficulty": None,
                "teaching_style_changed": False,
                "initial_teaching_style": None,
                "later_teaching_style": None,
                "prioritized_topics": [],
                "comparison_note": "No learning sessions recorded yet.",
            },
        },
    )

    try:
        client = TestClient(app)

        # Learn endpoint MUST expose required question fields and MUST NOT expose correct_answer
        learn_res = client.post("/api/agent/learn", json={"student_id": 1, "topic": "Time and Work"})
        assert learn_res.status_code == 200
        q_payload = learn_res.json()["learn"]["questions"][0]
        assert q_payload["question_id"] == 42
        assert q_payload["question_text"] == "A can do a job in 10 days..."
        assert q_payload["topic"] == "Time and Work"
        assert q_payload["difficulty"] == "easy"
        assert q_payload["question_type"] == "mcq"
        assert q_payload["options"] == ["5 days", "6 days", "8 days", "12 days"]
        assert q_payload["hints"] == ["Use LCM"]
        assert q_payload["session_id"] == 10
        assert "correct_answer" not in q_payload

        assert client.post("/api/agent/chat", json={"student_id": 1, "message": "Practice"}).status_code == 200
        assert client.post("/api/agent/plan", json={"student_id": 1, "goal": "Placements"}).status_code == 200
        assert (
            client.post(
                "/api/agent/assess",
                json={"student_id": 1, "question_id": 42, "student_answer": "6 days"},
            ).status_code
            == 200
        )
        assert client.post("/api/agent/adapt", json={"student_id": 1}).status_code == 200
        assert client.get("/api/agent/history/1").status_code == 200
        assert client.get("/api/agent/execution-logs/1").status_code == 200
        assert client.get("/api/agent/comparison/1").status_code == 200

        # Cross-student authorization header mismatch rejected with 403
        forbidden_post = client.post(
            "/api/agent/plan",
            headers={"X-Authenticated-Student-Id": "2"},
            json={"student_id": 1, "goal": "Unauthorized"},
        )
        assert forbidden_post.status_code == 403

        forbidden_get = client.get(
            "/api/agent/history/1",
            headers={"X-Authenticated-Student-Id": "2"},
        )
        assert forbidden_get.status_code == 403
    finally:
        app.dependency_overrides.clear()

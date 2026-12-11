from datetime import datetime, timezone
import json
import uuid

from fastapi.testclient import TestClient
import httpx
import pytest
from pydantic import BaseModel

from app.agents.learning_agent import compute_adaptive_difficulty, extract_weak_concepts
from app.agents.tools import AgentToolbox, _LLMQuestionBatch, _LLMQuestionDraft, _validate_qwen_draft_to_template
from app.core.config import Settings
from app.database.init_db import create_tables
from app.database.session import SessionLocal, check_database_health
from app.main import app
from app.memory.manager import StudentContext, build_student_context
from app.models.learning import AgentMemory, QuestionAttempt
from app.models.student import Student, TopicMastery
from app.services.llm_provider import (
    ALLOWED_OLLAMA_MODEL,
    LLMProvider,
    reset_llm_verification_cache,
    set_runtime_provider_override,
)


def _live_mysql_and_ollama_ready() -> bool:
    db_ok, _ = check_database_health()
    if not db_ok:
        return False
    try:
        r = httpx.get("http://127.0.0.1:11434/api/tags", timeout=3.0)
        if r.status_code != 200:
            return False
        models = r.json().get("models", [])
        return any(
            str(m.get("name") or m.get("model") or "").strip().lower() == ALLOWED_OLLAMA_MODEL
            for m in models
            if isinstance(m, dict)
        )
    except Exception:  # noqa: BLE001
        return False


def test_ollama_connection_tags_and_generation_verification(monkeypatch) -> None:
    """Verify /api/tags inspection, qwen2.5:1.5b verification, qwen3:4b blocking, and missing-model reporting."""
    reset_llm_verification_cache()
    seen_chat_payloads: list[dict] = []

    class _Resp:
        def __init__(self, status_code: int, body: dict) -> None:
            self.status_code = status_code
            self._body = body

        def json(self) -> dict:
            return self._body

    def _mock_get(_self, url, **_kw):
        assert url.endswith("/api/tags")
        return _Resp(
            200,
            {
                "models": [
                    {"name": "qwen3:4b"},
                    {"name": "qwen2.5:1.5b"},
                ]
            },
        )

    def _mock_post(_self, url, json=None, **_kw):  # noqa: A002
        assert url.endswith("/api/chat")
        seen_chat_payloads.append(dict(json or {}))
        return _Resp(
            200,
            {
                "model": "qwen2.5:1.5b",
                "message": {"role": "assistant", "content": '{"ok": true}'},
                "done": True,
            },
        )

    monkeypatch.setattr(httpx.Client, "get", _mock_get)
    monkeypatch.setattr(httpx.Client, "post", _mock_post)

    settings = Settings(
        llm_provider="ollama",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen2.5:1.5b",
        ollama_timeout_seconds=120.0,
    )
    status = LLMProvider(settings=settings).verify_external_connection(force=True)
    assert status["external_connected"] is True
    assert status["ollama_connected"] is True
    assert status["model_available"] is True
    assert status["generation_verified"] is True
    assert status["active_provider"] == "ollama"
    assert status["model"] == "qwen2.5:1.5b"
    assert status["status_code"] == "ok"
    assert seen_chat_payloads[0]["model"] == "qwen2.5:1.5b"
    assert seen_chat_payloads[0]["stream"] is False
    assert seen_chat_payloads[0]["format"] == "json"

    # Missing qwen2.5:1.5b even when qwen3:4b is installed -> stays honest, refuses to use qwen3:4b or auto-pull
    reset_llm_verification_cache()
    monkeypatch.setattr(
        httpx.Client,
        "get",
        lambda _self, _url, **_kw: _Resp(200, {"models": [{"name": "qwen3:4b"}]}),
    )
    missing_status = LLMProvider(settings=settings).verify_external_connection(force=True)
    assert missing_status["external_connected"] is False
    assert missing_status["ollama_connected"] is True
    assert missing_status["model_available"] is False
    assert missing_status["status_code"] == "model_missing"
    assert "ollama pull qwen2.5:1.5b" in str(missing_status["detail"])

    # Port reachable but generation fails -> must NOT report connected
    reset_llm_verification_cache()
    monkeypatch.setattr(httpx.Client, "get", _mock_get)
    monkeypatch.setattr(
        httpx.Client,
        "post",
        lambda *_a, **_kw: _Resp(500, {"error": "runner crashed"}),
    )
    gen_fail = LLMProvider(settings=settings, max_retries=0).verify_external_connection(force=True)
    assert gen_fail["external_connected"] is False
    assert gen_fail["generation_verified"] is False
    assert gen_fail["active_provider"] == "fallback"


def test_ollama_multi_turn_malformed_json_timeout_and_unavailable_fallback(monkeypatch) -> None:
    """Verify multi-turn history forwarding, malformed JSON safety, timeouts, and offline Ollama fallback."""

    class _ChatOut(BaseModel):
        reply: str

    settings = Settings(
        llm_provider="ollama",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen2.5:1.5b",
        ollama_max_retries=0,
    )

    # 1. Multi-turn chat preserves history concisely
    captured_payloads: list[dict] = []

    class _OkResp:
        status_code = 200

        def __init__(self, content: str) -> None:
            self._content = content

        def json(self) -> dict:
            return {
                "model": "qwen2.5:1.5b",
                "message": {"role": "assistant", "content": self._content},
                "done": True,
            }

    def _capture_post(_self, _url, json=None, **_kw):  # noqa: A002
        captured_payloads.append(dict(json or {}))
        return _OkResp('{"reply": "LEFT JOIN keeps unmatched rows from the left table."}')

    monkeypatch.setattr(httpx.Client, "post", _capture_post)
    chat_res = LLMProvider(settings=settings).generate_chat_structured(
        system_prompt="Concise tutor",
        messages=[
            {"role": "user", "content": "Explain SQL JOIN"},
            {"role": "assistant", "content": "INNER JOIN keeps matching rows."},
            {"role": "user", "content": "What about LEFT JOIN?"},
        ],
        response_model=_ChatOut,
        fallback_builder=lambda: _ChatOut(reply="Fallback"),
    )
    assert chat_res.used_fallback is False
    assert chat_res.provider_used == "ollama"
    assert chat_res.model_used == "qwen2.5:1.5b"
    assert len(captured_payloads[0]["messages"]) == 4  # system + 3 turns

    # 2. Malformed JSON -> safe deterministic fallback (never leaks corrupt output)
    monkeypatch.setattr(httpx.Client, "post", lambda *_a, **_kw: _OkResp("{bad json"))
    bad_res = LLMProvider(settings=settings).generate_structured(
        system_prompt="Return JSON",
        user_prompt="Explain C++",
        response_model=_ChatOut,
        fallback_builder=lambda: _ChatOut(reply="Safe JSON fallback"),
    )
    assert bad_res.used_fallback is True
    assert bad_res.provider_used == "fallback"
    assert bad_res.data.reply == "Safe JSON fallback"

    # 3. Network timeout -> transparent fallback
    def _raise_timeout(*_a, **_kw):
        raise httpx.ReadTimeout("Timed out")

    monkeypatch.setattr(httpx.Client, "post", _raise_timeout)
    to_res = LLMProvider(settings=settings, max_retries=0).generate_structured(
        system_prompt="Return JSON",
        user_prompt="Explain Java",
        response_model=_ChatOut,
        fallback_builder=lambda: _ChatOut(reply="Timeout fallback"),
    )
    assert to_res.used_fallback is True
    assert to_res.provider_used == "fallback"
    assert "timed out" in (to_res.fallback_reason or "").lower()


def test_adaptive_difficulty_lock_and_strict_question_validation() -> None:
    """Verify Python adaptive difficulty engine uses MySQL data and blocks invalid/off-topic Qwen drafts."""
    student = Student(
        id=9,
        name="Neha",
        email="neha@example.com",
        learning_goal="Placement prep",
        current_level="intermediate",
        preferred_style="step_by_step",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    weak_ctx = StudentContext(
        student=student,
        roadmap_items=[],
        topic_masteries=[
            TopicMastery(
                id=1,
                student_id=9,
                topic="Time and Work",
                category="aptitude",
                attempts_count=3,
                correct_count=0,
                mastery_score=20.0,
                classification="weak",
            )
        ],
        sessions=[],
        recent_attempts=[
            QuestionAttempt(
                id=1,
                student_id=9,
                topic="Time and Work",
                category="aptitude",
                difficulty="medium",
                question_text="Q",
                student_answer="10",
                is_correct=False,
                score=0.0,
                evaluation_feedback="Missed LCM rate step",
            )
        ],
        relevant_memories=[
            AgentMemory(
                id=1,
                student_id=9,
                memory_type="weakness",
                topic="Time and Work",
                content="Struggles with combined work rate using LCM.",
                confidence=0.9,
            )
        ],
        recent_feedback=[],
    )
    diff, reason = compute_adaptive_difficulty(weak_ctx, topic="Time and Work")
    assert diff == "easy"
    assert "weak" in reason.lower()
    weak_concepts = extract_weak_concepts(weak_ctx, topic="Time and Work")
    assert len(weak_concepts) >= 1

    # Strong mastery drives adaptive difficulty UP to hard deterministically
    strong_ctx = StudentContext(
        student=student,
        roadmap_items=[],
        topic_masteries=[
            TopicMastery(
                id=2,
                student_id=9,
                topic="Percentages",
                category="aptitude",
                attempts_count=5,
                correct_count=5,
                mastery_score=92.0,
                classification="strong",
            )
        ],
        sessions=[],
        recent_attempts=[],
        relevant_memories=[],
        recent_feedback=[],
    )
    strong_diff, _ = compute_adaptive_difficulty(strong_ctx, topic="Percentages")
    assert strong_diff == "hard"

    # Reject off-topic SQL inside Time & Work draft
    off_topic = _LLMQuestionDraft(
        question_text="Write an SQL SELECT query using INNER JOIN on two tables.",
        options=["INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "CROSS JOIN"],
        correct_answer="INNER JOIN",
        explanation="INNER JOIN matches rows in both tables.",
    )
    assert (
        _validate_qwen_draft_to_template(
            off_topic,
            subject_area="quantitative_aptitude",
            topic="Time and Work",
            difficulty="easy",
            prefer_mcq=True,
        )
        is None
    )

    # Reject MCQ whose correct_answer is not among options
    bad_mcq = _LLMQuestionDraft(
        question_text="A completes a task in 6 days and B in 12 days. Combined time?",
        options=["3 days", "4 days", "5 days", "6 days"],
        correct_answer="99 days",
        explanation="Rate is 1/6 + 1/12 = 1/4, so 4 days.",
    )
    assert (
        _validate_qwen_draft_to_template(
            bad_mcq,
            subject_area="quantitative_aptitude",
            topic="Time and Work",
            difficulty="easy",
            prefer_mcq=True,
        )
        is None
    )

    # Accept valid topic-accurate Time & Work MCQ cleanly at locked difficulty
    valid_mcq = _LLMQuestionDraft(
        question_text="A completes a task in 6 days and B in 12 days. How long working together?",
        options=["A. 3 days", "B. 4 days", "C. 5 days", "D. 6 days"],
        correct_answer="B",
        explanation="LCM(6, 12) = 12 units. Combined rate = 2 + 1 = 3 units/day -> 12/3 = 4 days.",
        hints=["Assume 12 units of total work."],
    )
    validated = _validate_qwen_draft_to_template(
        valid_mcq,
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        difficulty="easy",
        prefer_mcq=True,
    )
    assert validated is not None
    assert validated.correct_answer == "4 days"
    assert validated.difficulty == "easy"
    assert validated.topic == "Time and Work"


def test_structured_single_json_retry_and_plain_chat_no_json(monkeypatch) -> None:
    """Verify generate_chat_text omits format=json while generate_structured retries invalid JSON at most once."""

    class _Schema(BaseModel):
        topic: str

    settings = Settings(
        llm_provider="ollama",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen2.5:1.5b",
        ollama_max_retries=0,
    )
    provider = LLMProvider(settings=settings)
    seen_payloads: list[dict] = []

    class _Resp:
        status_code = 200

        def __init__(self, text: str) -> None:
            self._text = text

        def json(self) -> dict:
            return {
                "model": "qwen2.5:1.5b",
                "message": {"role": "assistant", "content": self._text},
                "done": True,
            }

    responses = [
        "Here is Java OOP:\nclass Shape {}\nclass Circle extends Shape {}",
        "{not valid json",
        '{"topic": "Time and Work"}',
        "{still invalid",
        "{also invalid",
    ]

    def _mock_post(_self, _url, json=None, **_kw):  # noqa: A002
        seen_payloads.append(dict(json or {}))
        return _Resp(responses.pop(0))

    monkeypatch.setattr(httpx.Client, "post", _mock_post)

    # 1. Ordinary conversation does NOT set format='json' and accepts code blocks directly
    txt = provider.generate_chat_text(
        system_prompt="Concise tutor",
        messages=[{"role": "user", "content": "Explain Java OOP"}],
        fallback_builder=lambda: "Fallback",
    )
    assert txt.used_fallback is False
    assert txt.provider_used == "ollama"
    assert "format" not in seen_payloads[0]
    assert "class Circle" in txt.text

    # 2. Invalid JSON triggers exactly 1 correction retry and succeeds when corrected
    ok_struct = provider.generate_structured(
        system_prompt="Return JSON",
        user_prompt="Topic",
        response_model=_Schema,
        fallback_builder=lambda: _Schema(topic="Fallback"),
    )
    assert ok_struct.used_fallback is False
    assert ok_struct.data.topic == "Time and Work"
    assert seen_payloads[1]["format"] == "json"
    assert seen_payloads[2]["format"] == "json"

    # 3. Still invalid after 1 retry -> falls back cleanly (total 2 calls, no infinite retries)
    bad_struct = provider.generate_structured(
        system_prompt="Return JSON",
        user_prompt="Topic",
        response_model=_Schema,
        fallback_builder=lambda: _Schema(topic="Fallback"),
    )
    assert bad_struct.used_fallback is True
    assert bad_struct.provider_used == "fallback"
    assert bad_struct.data.topic == "Fallback"
    assert len(seen_payloads) == 5


@pytest.mark.skipif(
    not check_database_health()[0],
    reason="Live MySQL server not reachable in current environment",
)
def test_adaptive_anti_oscillation_and_cross_subject_isolation_mysql() -> None:
    """Verify single-attempt stability, multi-attempt scaling, hints/time persistence, and SQL vs Quant isolation."""
    create_tables()
    set_runtime_provider_override("fallback")
    client = TestClient(app)
    tag = uuid.uuid4().hex[:8]
    student_a_id: int | None = None
    student_b_id: int | None = None

    try:
        student_a_id = client.post(
            "/api/students",
            json={
                "name": "Adaptive Engine A",
                "email": f"adapta_{tag}@skillpilot.test",
                "current_level": "intermediate",
            },
        ).json()["id"]
        student_b_id = client.post(
            "/api/students",
            json={
                "name": "Adaptive Engine B",
                "email": f"adaptb_{tag}@skillpilot.test",
                "current_level": "intermediate",
            },
        ).json()["id"]

        # 1. Start Session on medium difficulty; 1 wrong answer MUST NOT oscillate difficulty
        q1 = client.post(
            "/api/agent/learn",
            json={"student_id": student_a_id, "topic": "Time and Work", "question_count": 1},
        ).json()["learn"]["questions"][0]
        sess_id = q1["session_id"]

        client.post(
            "/api/agent/assess",
            json={
                "student_id": student_a_id,
                "question_id": q1["question_id"],
                "session_id": sess_id,
                "student_answer": "wrong_answer_1",
                "response_time_seconds": 14.2,
                "hints_used": 2,
                "subtopic": "Combined work rates",
            },
        )
        with SessionLocal() as db:
            ctx1 = build_student_context(db, student_a_id, focus_topic="Time and Work")
            d1, reason1 = compute_adaptive_difficulty(
                ctx1, topic="Time and Work", current_difficulty="medium"
            )
            assert d1 == "medium"
            assert "fewer than 2" in reason1.lower()

        # Verify hints_used, response_time_seconds, subtopic persisted in MySQL
        attempts = client.get(f"/api/students/{student_a_id}/attempts").json()
        assert len(attempts) == 1
        assert attempts[0]["hints_used"] == 2
        assert attempts[0]["response_time_seconds"] == pytest.approx(14.2, abs=0.2)
        assert attempts[0]["subtopic"] == "Combined work rates"

        # 2. Submit a 2nd wrong answer -> repeated incorrect answers reduce difficulty to easy
        q2 = client.post(
            "/api/agent/learn",
            json={
                "student_id": student_a_id,
                "topic": "Time and Work",
                "session_id": sess_id,
                "question_count": 1,
            },
        ).json()["learn"]["questions"][0]
        client.post(
            "/api/agent/assess",
            json={
                "student_id": student_a_id,
                "question_id": q2["question_id"],
                "session_id": sess_id,
                "student_answer": "wrong_answer_2",
            },
        )
        with SessionLocal() as db:
            ctx2 = build_student_context(db, student_a_id, focus_topic="Time and Work")
            d2, _ = compute_adaptive_difficulty(
                ctx2, topic="Time and Work", current_difficulty="medium"
            )
            assert d2 == "easy"

        # 3. Record 100% SQL attempts -> SQL mastery NEVER alters Time and Work Quantitative Aptitude mastery
        tw_before = next(
            m for m in client.get(f"/api/students/{student_a_id}/mastery").json() if m["topic"] == "Time and Work"
        )
        for idx in range(2):
            assert (
                client.post(
                    "/api/agent/assess",
                    json={
                        "student_id": student_a_id,
                        "topic": "SQL Joins",
                        "question_text": f"What does INNER JOIN return ({idx})?",
                        "correct_answer": "matching rows",
                        "student_answer": "matching rows",
                    },
                ).status_code
                == 200
            )
        masteries_after = client.get(f"/api/students/{student_a_id}/mastery").json()
        tw_after = next(m for m in masteries_after if m["topic"] == "Time and Work")
        sql_mastery = next(m for m in masteries_after if m["topic"] == "SQL Joins")
        assert tw_after["mastery_score"] == tw_before["mastery_score"]
        assert tw_after["attempts_count"] == tw_before["attempts_count"]
        assert sql_mastery["mastery_score"] == 100.0
        assert sql_mastery["subject_area"] == "programming_fundamentals"

        # Student A's SQL strong performance escalates SQL Joins difficulty without touching Time and Work or Student B
        with SessionLocal() as db:
            ctx_sql = build_student_context(db, student_a_id, focus_topic="SQL Joins")
            d_sql, _ = compute_adaptive_difficulty(ctx_sql, topic="SQL Joins", current_difficulty="medium")
            assert d_sql == "hard"
            assert client.get(f"/api/students/{student_b_id}/mastery").json() == []
    finally:
        set_runtime_provider_override(None)
        if student_a_id is not None:
            client.delete(f"/api/students/{student_a_id}")
        if student_b_id is not None:
            client.delete(f"/api/students/{student_b_id}")


def test_safe_provider_endpoint_only_allows_ollama_and_fallback() -> None:
    """POST /api/health/llm/provider permits only ollama (qwen2.5:1.5b) or fallback."""
    client = TestClient(app)
    try:
        for disallowed in ("gemini", "openai_compatible", "bedrock_nova", "qwen3:4b"):
            resp = client.post("/api/health/llm/provider", json={"provider": disallowed})
            assert resp.status_code == 400
            assert "only local 'ollama'" in resp.json()["detail"].lower()

        fb = client.post("/api/health/llm/provider", json={"provider": "fallback"})
        assert fb.status_code == 200
        fb_data = fb.json()
        assert fb_data["configured_provider"] == "fallback"
        assert fb_data["active_provider"] == "fallback"
        assert fb_data["available_providers"] == ["ollama", "fallback"]
    finally:
        set_runtime_provider_override(None)


@pytest.mark.skipif(
    not _live_mysql_and_ollama_ready(),
    reason="Requires live MySQL skillpilot_db and local Ollama with qwen2.5:1.5b running",
)
def test_live_ollama_qwen25_end_to_end_mysql() -> None:
    """Real live test against running Ollama qwen2.5:1.5b + live MySQL (zero mocks)."""
    create_tables()
    set_runtime_provider_override(None)
    reset_llm_verification_cache()
    client = TestClient(app)
    tag = uuid.uuid4().hex[:8]
    student_a_id: int | None = None
    student_b_id: int | None = None

    try:
        # 1. Verify live Qwen 2.5 connection & generation
        llm_test = client.post("/api/health/llm/test")
        assert llm_test.status_code == 200
        llm_data = llm_test.json()
        assert llm_data["external_connected"] is True
        assert llm_data["active_provider"] == "ollama"
        assert llm_data["model"] == "qwen2.5:1.5b"
        assert llm_data["generation_verified"] is True

        # Create isolated test students
        s_a = client.post(
            "/api/students",
            json={
                "name": "Qwen Live Student A",
                "email": f"qwen_a_{tag}@skillpilot.test",
                "target_role": "Software Engineer",
                "learning_goal": "Campus placement preparation",
                "current_level": "intermediate",
                "preferred_style": "step_by_step",
            },
        )
        assert s_a.status_code == 201
        student_a_id = s_a.json()["id"]

        s_b = client.post(
            "/api/students",
            json={
                "name": "Qwen Live Student B",
                "email": f"qwen_b_{tag}@skillpilot.test",
                "current_level": "beginner",
            },
        )
        assert s_b.status_code == 201
        student_b_id = s_b.json()["id"]

        # Seed weak Time and Work mastery -> adaptive engine MUST lock difficulty='easy'
        assert (
            client.post(
                f"/api/students/{student_a_id}/mastery",
                json={
                    "topic": "Time and Work",
                    "category": "aptitude",
                    "attempts_count": 3,
                    "correct_count": 0,
                    "mastery_score": 25.0,
                    "classification": "weak",
                },
            ).status_code
            == 201
        )

        # 2. Live Greeting via Qwen 2.5
        hi = client.post("/api/agent/chat", json={"student_id": student_a_id, "message": "Hi"})
        assert hi.status_code == 200
        hi_data = hi.json()
        assert hi_data["selected_agent"] == "ConversationAgent"
        assert hi_data["agent_activity"]["provider_used"] == "ollama"
        assert hi_data["agent_activity"]["used_fallback"] is False
        assert len(hi_data["response_message"].strip()) >= 5

        # 3. Live SQL, Java OOP, and C++ explanations via plain-text Qwen 2.5 (no JSON errors!)
        for prompt_text, expected_word in (
            ("Explain SQL INNER JOIN vs LEFT JOIN with a concise example.", "join"),
            ("Explain Java OOP concepts concisely.", "java"),
            ("Explain C++ polymorphism briefly.", "polymorphism"),
        ):
            r = client.post(
                "/api/agent/chat",
                json={"student_id": student_a_id, "message": prompt_text},
            )
            assert r.status_code == 200
            r_data = r.json()
            assert r_data["selected_agent"] == "ConversationAgent"
            assert r_data["agent_activity"]["provider_used"] == "ollama"
            assert r_data["agent_activity"]["used_fallback"] is False
            assert expected_word in r_data["response_message"].lower()

        # 4. Adaptive Learning Question Generation -> Python forces easy difficulty from MySQL mastery
        learn_res = client.post(
            "/api/agent/learn",
            json={
                "student_id": student_a_id,
                "topic": "Time and Work",
                "subject_area": "quantitative_aptitude",
                "question_count": 1,
                "prefer_mcq": True,
            },
        )
        assert learn_res.status_code == 200
        learn_data = learn_res.json()
        assert learn_data["selected_agent"] == "LearningAgent"
        assert learn_data["learn"]["complexity_level"] == "easy"
        assert len(learn_data["learn"]["questions"]) == 1
        q1 = learn_data["learn"]["questions"][0]
        assert q1["topic"] == "Time and Work"
        assert q1["difficulty"] == "easy"
        assert "correct_answer" not in q1

        # 5. AssessmentAgent + weak topics query + PlanningAgent + AdaptationAgent
        assess_res = client.post(
            "/api/agent/assess",
            json={
                "student_id": student_a_id,
                "question_id": q1["question_id"],
                "session_id": learn_data["session_id"],
                "student_answer": "999_wrong",
                "response_time_seconds": 9.5,
                "hints_used": 1,
            },
        )
        assert assess_res.status_code == 200
        assert assess_res.json()["selected_agent"] == "AssessmentAgent"

        weak_res = client.post(
            "/api/agent/chat",
            json={"student_id": student_a_id, "message": "What are my weak topics?"},
        )
        assert weak_res.status_code == 200
        assert "Time and Work" in weak_res.json()["response_message"]

        plan_res = client.post(
            "/api/agent/chat",
            json={"student_id": student_a_id, "message": "Create a personalized study plan"},
        )
        assert plan_res.status_code == 200
        assert plan_res.json()["selected_agent"] == "PlanningAgent"
        assert len(plan_res.json()["plan"]["persisted_roadmap_items"]) >= 4

        adapt_res = client.post(
            "/api/agent/adapt",
            json={"student_id": student_a_id, "focus_topic": "Time and Work", "apply_changes": True},
        )
        assert adapt_res.status_code == 200
        assert adapt_res.json()["selected_agent"] == "AdaptationAgent"

        # 6. Cross-student authorization isolation
        forbidden = client.get(
            f"/api/agent/history/{student_a_id}",
            headers={"X-Authenticated-Student-Id": str(student_b_id)},
        )
        assert forbidden.status_code == 403
    finally:
        set_runtime_provider_override(None)
        if student_a_id is not None:
            client.delete(f"/api/students/{student_a_id}")
        if student_b_id is not None:
            client.delete(f"/api/students/{student_b_id}")

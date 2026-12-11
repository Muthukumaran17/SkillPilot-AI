import uuid

from fastapi.testclient import TestClient
import httpx
from pydantic import BaseModel
import pytest

from app.core.config import Settings
from app.database.init_db import create_tables
from app.database.session import check_database_health
from app.main import app
from app.services.llm_provider import (
    LLMProvider,
    reset_llm_verification_cache,
    set_runtime_provider_override,
)


def _mysql_available() -> bool:
    ok, _ = check_database_health()
    return ok


def test_llm_provider_multi_turn_external_and_rate_limit_fallback(monkeypatch) -> None:
    """Verify multi-turn Ollama Qwen 2.5 chat mode and transparent fallback on errors."""

    class _ChatOut(BaseModel):
        reply: str

    settings = Settings(
        llm_provider="ollama",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen2.5:1.5b",
    )
    provider = LLMProvider(settings=settings, max_retries=0)
    monkeypatch.setattr(
        provider,
        "_call_ollama_messages",
        lambda _sys, msgs, **_kw: '{"reply": "Qwen multi-turn answer (' + str(len(msgs)) + ' msgs)"}',
    )

    ok_res = provider.generate_chat_structured(
        system_prompt="Be helpful",
        messages=[
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello!"},
            {"role": "user", "content": "Explain OOP"},
        ],
        response_model=_ChatOut,
        fallback_builder=lambda: _ChatOut(reply="Fallback"),
    )
    assert ok_res.used_fallback is False
    assert ok_res.provider_used == "ollama"
    assert ok_res.model_used == "qwen2.5:1.5b"
    assert "3 msgs" in ok_res.data.reply

    # Simulate Ollama 404 model missing -> honest fallback without pulling another model
    reset_llm_verification_cache()

    class _MissingModelResponse:
        status_code = 404

        @staticmethod
        def json():
            return {"error": "model 'qwen2.5:1.5b' not found"}

    monkeypatch.setattr(httpx.Client, "post", lambda *_args, **_kwargs: _MissingModelResponse())
    limited_provider = LLMProvider(settings=settings, max_retries=0)
    limited = limited_provider.generate_chat_structured(
        system_prompt="Be helpful",
        messages=[{"role": "user", "content": "Explain OOP"}],
        response_model=_ChatOut,
        fallback_builder=lambda: _ChatOut(reply="Safe missing-model fallback"),
    )
    assert limited.used_fallback is True
    assert limited.provider_used == "fallback"
    assert "not found" in (limited.fallback_reason or "").lower()
    assert limited.data.reply == "Safe missing-model fallback"

    # Verify strict qwen2.5:1.5b model policy blocks qwen3:4b
    reset_llm_verification_cache()
    blocked_settings = Settings(
        llm_provider="ollama",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen3:4b",
    )
    blocked_status = LLMProvider(settings=blocked_settings).verify_external_connection(force=True)
    assert blocked_status["external_connected"] is False
    assert blocked_status["fallback_active"] is True
    assert blocked_status["status_code"] == "model_blocked"


def test_sql_python_java_cpp_routing_and_grounding_privacy(monkeypatch) -> None:
    """Verify SQL/Java/C++ queries reach ConversationAgent and prompt omits private email."""
    from unittest.mock import MagicMock
    from datetime import datetime, timezone
    from app.agents.orchestrator import MainOrchestrator
    from app.models.student import Student
    from app.schemas.agent import AgentChatRequest

    captured_system_prompts: list[str] = []
    settings = Settings(
        llm_provider="ollama",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen2.5:1.5b",
    )
    orch = MainOrchestrator(llm_provider=LLMProvider(settings=settings))

    student = Student(
        id=1,
        name="Arjun Mehta",
        email="private.email@example.com",
        target_role="Backend Engineer",
        target_companies=["Zoho"],
        learning_goal="Master SQL and Python",
        current_level="intermediate",
        preferred_style="step_by_step",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    monkeypatch.setattr("app.memory.manager.student_service.get_student", lambda _db, _sid: student)
    monkeypatch.setattr("app.memory.manager.roadmap_service.list_roadmap_items", lambda _db, _sid: [])
    monkeypatch.setattr("app.memory.manager.mastery_service.list_topic_masteries", lambda _db, _sid: [])
    monkeypatch.setattr("app.memory.manager.session_service.list_learning_sessions", lambda _db, _sid: [])
    monkeypatch.setattr("app.memory.manager.attempt_service.list_question_attempts", lambda _db, _sid: [])
    monkeypatch.setattr("app.memory.manager.memory_service.list_memories", lambda _db, _sid, **_kw: [])
    monkeypatch.setattr("app.memory.manager.feedback_service.list_feedback", lambda _db, _sid: [])

    fake_db = MagicMock()
    fake_db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []

    def _fake_chat(sys_prompt: str, _messages: list[dict[str, str]], **_kwargs) -> str:
        captured_system_prompts.append(sys_prompt)
        return "SQL INNER JOIN matches rows across both tables."

    monkeypatch.setattr(orch.llm_provider, "_call_ollama_messages", _fake_chat)

    res_sql = orch.run_chat(
        fake_db,
        AgentChatRequest(student_id=1, message="Explain SQL joins with an example."),
    )
    assert res_sql.selected_agent == "ConversationAgent"
    assert res_sql.agent_activity.used_fallback is False
    assert res_sql.agent_activity.provider_used == "ollama"
    assert "INNER JOIN" in res_sql.response_message
    assert "private.email@example.com" not in captured_system_prompts[0]
    assert "Never invent MySQL scores" in captured_system_prompts[0]

    res_cpp = orch.run_chat(
        fake_db,
        AgentChatRequest(student_id=1, message="Explain polymorphism in Java and C++."),
    )
    assert res_cpp.selected_agent == "ConversationAgent"
    assert res_cpp.learn is None


@pytest.mark.skipif(
    not _mysql_available(),
    reason="Live MySQL server not reachable in current environment",
)
def test_conversational_chatbot_12_scenarios_and_student_isolation_mysql() -> None:
    """Verify deterministic conversational routing, follow-up context memory, and student isolation."""
    create_tables()
    set_runtime_provider_override("fallback")
    client = TestClient(app)
    tag = uuid.uuid4().hex[:8]
    student_a_id: int | None = None
    student_b_id: int | None = None

    try:
        resp_a = client.post(
            "/api/students",
            json={
                "name": "ChatBot Student A",
                "email": f"chata_{tag}@skillpilot.test",
                "target_role": "Software Engineer",
                "learning_goal": "Campus placement preparation",
                "current_level": "intermediate",
                "preferred_style": "balanced",
            },
        )
        assert resp_a.status_code == 201
        student_a_id = resp_a.json()["id"]

        resp_b = client.post(
            "/api/students",
            json={
                "name": "ChatBot Student B",
                "email": f"chatb_{tag}@skillpilot.test",
                "learning_goal": "Data Analyst prep",
                "current_level": "beginner",
                "preferred_style": "concise",
            },
        )
        assert resp_b.status_code == 201
        student_b_id = resp_b.json()["id"]

        # 1. "Hi" -> natural greeting (no casual greeting stored in permanent agent_memories)
        hi = client.post("/api/agent/chat", json={"student_id": student_a_id, "message": "Hi"})
        assert hi.status_code == 200
        assert hi.json()["selected_agent"] == "ConversationAgent"
        assert hi.json()["learn"] is None
        assert "SkillPilot" in hi.json()["response_message"]
        assert client.get(f"/api/students/{student_a_id}/memories").json() == []

        # 2. "How are you?" -> conversational answer
        how = client.post(
            "/api/agent/chat", json={"student_id": student_a_id, "message": "How are you?"}
        )
        assert how.status_code == 200
        assert how.json()["selected_agent"] == "ConversationAgent"

        # 3. "What can you do?" -> capabilities explanation
        caps = client.post(
            "/api/agent/chat", json={"student_id": student_a_id, "message": "What can you do?"}
        )
        assert caps.status_code == 200
        assert "study plan" in caps.json()["response_message"].lower()

        # 4. "Explain percentages." -> educational explanation (with formula & worked example)
        pct = client.post(
            "/api/agent/chat",
            json={"student_id": student_a_id, "message": "Explain percentages."},
        )
        assert pct.status_code == 200
        assert "formula" in pct.json()["response_message"].lower()
        assert pct.json()["learn"]["topic"] == "Percentages"

        # 5. Multi-turn onboarding & follow-up conversation memory:
        # "I am preparing for campus placements." -> "Aptitude." -> "Time and Work." -> "Explain it with an easy example." -> "Give me one easy question."
        history = []
        for user_text in (
            "I am preparing for campus placements.",
            "Aptitude.",
            "Time and Work.",
            "Explain it with an easy example.",
        ):
            r = client.post(
                "/api/agent/chat",
                json={
                    "student_id": student_a_id,
                    "message": user_text,
                    "conversation_history": history,
                },
            )
            assert r.status_code == 200
            assert r.json()["selected_agent"] == "ConversationAgent"
            history.append({"role": "user", "content": user_text})
            history.append({"role": "assistant", "content": r.json()["response_message"]})

        assert "which area" in history[1]["content"].lower()
        assert "which quantitative aptitude topic" in history[3]["content"].lower()
        assert "time and work" in history[5]["content"].lower()
        assert "lcm" in history[7]["content"].lower()

        # 6. Follow-up question inherits "Time and Work" from conversation memory
        tw_q = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_a_id,
                "message": "Give me one easy Time and Work multiple-choice question.",
                "conversation_history": history,
            },
        )
        assert tw_q.status_code == 200
        assert tw_q.json()["selected_agent"] == "LearningAgent"
        q1 = tw_q.json()["learn"]["questions"][0]
        assert q1["topic"] == "Time and Work"
        assert q1["difficulty"] == "easy"
        assert "correct_answer" not in q1
        session_id = tw_q.json()["session_id"]

        # 7. "Make it easier" -> contextual difficulty adaptation (on Time and Work)
        easier = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_a_id,
                "session_id": session_id,
                "message": "Make it easier",
                "conversation_history": history,
            },
        )
        assert easier.status_code == 200
        assert easier.json()["adapt"]["recommended_difficulty"] == "easy"

        # 8. "Check my answer: 6 days" with question_id -> AssessmentAgent evaluates active question
        assess = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_a_id,
                "session_id": session_id,
                "question_id": q1["question_id"],
                "message": f"Check my answer: {q1['options'][0]}",
            },
        )
        assert assess.status_code == 200
        assert assess.json()["selected_agent"] == "AssessmentAgent"
        assert assess.json()["assess"]["topic"] == "Time and Work"

        # 9. "Create a 30-day placement plan" -> PlanningAgent
        plan = client.post(
            "/api/agent/chat",
            json={"student_id": student_a_id, "message": "Create a 30-day placement plan"},
        )
        assert plan.status_code == 200
        assert plan.json()["selected_agent"] == "PlanningAgent"
        assert len(plan.json()["plan"]["persisted_roadmap_items"]) >= 4

        # 10. "Show my progress" & "What are my weak areas?" -> actual MySQL data
        prog = client.post(
            "/api/agent/chat",
            json={"student_id": student_a_id, "message": "Show my progress"},
        )
        assert prog.status_code == 200
        assert "Time and Work" in prog.json()["response_message"]

        # 11. "What should I study next?" -> AdaptationAgent recommendation
        next_study = client.post(
            "/api/agent/chat",
            json={"student_id": student_a_id, "message": "What should I study next?"},
        )
        assert next_study.status_code == 200
        assert next_study.json()["selected_agent"] == "AdaptationAgent"
        assert len(next_study.json()["adapt"]["recommendations"]) >= 1

        # 11b. Switching from Time and Work history to SQL / Java / C++ stays on SQL / Java / C++ (no Time and Work fallback)
        sql_chat = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_a_id,
                "session_id": session_id,
                "message": "Explain SQL joins with an example.",
                "conversation_history": history,
            },
        )
        assert sql_chat.status_code == 200
        assert sql_chat.json()["selected_agent"] == "ConversationAgent"
        assert "sql" in sql_chat.json()["response_message"].lower()
        assert "time and work" not in sql_chat.json()["response_message"].lower()

        cpp_chat = client.post(
            "/api/agent/chat",
            json={
                "student_id": student_a_id,
                "session_id": session_id,
                "message": "Explain polymorphism in Java and C++.",
                "conversation_history": history,
            },
        )
        assert cpp_chat.status_code == 200
        assert cpp_chat.json()["selected_agent"] == "ConversationAgent"
        assert "polymorphism" in cpp_chat.json()["response_message"].lower()
        assert "time and work" not in cpp_chat.json()["response_message"].lower()

        # 12. Student B cannot access Student A's private conversation, logs, or memories
        hist_b = client.get(f"/api/agent/history/{student_b_id}").json()
        assert hist_b["recent_executions"] == []
        assert hist_b["sessions"] == []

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

import httpx
from pydantic import BaseModel

from app.core.config import Settings
from app.services.llm_provider import LLMProvider


class _SampleOutput(BaseModel):
    topic: str
    summary: str


def test_llm_provider_uses_deterministic_fallback_when_set_to_fallback() -> None:
    settings = Settings(llm_provider="fallback")
    provider = LLMProvider(settings=settings)

    result = provider.generate_structured(
        system_prompt="Return JSON",
        user_prompt="Explain percentages",
        response_model=_SampleOutput,
        fallback_builder=lambda: _SampleOutput(topic="Percentages", summary="Fallback summary"),
    )

    assert result.used_fallback is True
    assert result.provider_used == "fallback"
    assert result.model_used == "deterministic-educational-engine"
    assert result.data.topic == "Percentages"


def test_llm_provider_parses_ollama_qwen_response_when_configured(monkeypatch) -> None:
    settings = Settings(
        llm_provider="ollama",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen2.5:1.5b",
    )
    provider = LLMProvider(settings=settings)
    monkeypatch.setattr(
        provider,
        "_call_ollama_messages",
        lambda _sys, _msgs, **_kw: '{"topic": "Time and Work", "summary": "Qwen 2.5 generated"}',
    )

    result = provider.generate_structured(
        system_prompt="Return JSON",
        user_prompt="Explain Time and Work",
        response_model=_SampleOutput,
        fallback_builder=lambda: _SampleOutput(topic="Fallback", summary="Should not use"),
    )

    assert result.used_fallback is False
    assert result.provider_used == "ollama"
    assert result.model_used == "qwen2.5:1.5b"
    assert result.data.summary == "Qwen 2.5 generated"


def test_llm_provider_falls_back_transparently_when_ollama_unreachable(monkeypatch) -> None:
    settings = Settings(
        llm_provider="ollama",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen2.5:1.5b",
    )
    provider = LLMProvider(settings=settings, ollama_max_retries=0) if False else LLMProvider(settings=settings, max_retries=0)

    def fail_post(*_args, **_kwargs):
        raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(httpx.Client, "post", fail_post)

    result = provider.generate_structured(
        system_prompt="Return JSON",
        user_prompt="Explain Time and Work",
        response_model=_SampleOutput,
        fallback_builder=lambda: _SampleOutput(topic="Time and Work", summary="Safe fallback"),
    )

    assert result.used_fallback is True
    assert result.provider_used == "fallback"
    assert result.model_used == "deterministic-educational-engine"
    assert "unreachable" in (result.fallback_reason or "").lower()
    assert result.data.summary == "Safe fallback"

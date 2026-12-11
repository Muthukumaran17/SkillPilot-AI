from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import logging
import time
from typing import Callable, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

ModelT = TypeVar("ModelT", bound=BaseModel)

SAFE_PROVIDERS: tuple[str, ...] = ("ollama", "fallback")
ALLOWED_OLLAMA_MODEL = "qwen2.5:1.5b"

# Cached runtime connection verification keyed by hashed config fingerprint (no credentials used)
_VERIFICATION_CACHE: dict[str, dict[str, object]] = {}

# Process-local safe provider toggle ("ollama" | "fallback") for Settings UI
_RUNTIME_PROVIDER_OVERRIDE: str | None = None


def reset_llm_verification_cache() -> None:
    """Clear cached LLM runtime verification state (useful when settings change or in tests)."""
    _VERIFICATION_CACHE.clear()


def get_runtime_provider_override() -> str | None:
    """Return active runtime provider override ('ollama' or 'fallback'), if set."""
    return _RUNTIME_PROVIDER_OVERRIDE


def set_runtime_provider_override(provider: str | None) -> str | None:
    """Safely switch runtime provider between 'ollama' (Qwen 2.5 Local) and 'fallback' only."""
    global _RUNTIME_PROVIDER_OVERRIDE
    if provider is None:
        _RUNTIME_PROVIDER_OVERRIDE = None
        reset_llm_verification_cache()
        return None
    normalized = provider.strip().lower()
    if normalized not in SAFE_PROVIDERS:
        raise ValueError(
            f"Unsupported provider '{provider}'. Only local 'ollama' (qwen2.5:1.5b) or 'fallback' are allowed."
        )
    _RUNTIME_PROVIDER_OVERRIDE = normalized
    reset_llm_verification_cache()
    return _RUNTIME_PROVIDER_OVERRIDE


def validate_ollama_model_name(model_name: str) -> str:
    """Enforce strictly using qwen2.5:1.5b — block qwen3:4b, external/paid models, and auto-switching."""
    normalized = model_name.strip()
    if normalized.lower() != ALLOWED_OLLAMA_MODEL:
        raise LLMProviderError(
            f"Strict local model policy: only '{ALLOWED_OLLAMA_MODEL}' is permitted "
            f"(configured '{normalized}' is blocked; qwen3:4b and external/paid models are disabled).",
            retryable=False,
            status_code="model_blocked",
        )
    return ALLOWED_OLLAMA_MODEL


class _HealthPingOutput(BaseModel):
    ok: bool = True


class LLMProviderError(Exception):
    """Raised when local Ollama fails, model is unavailable, or output validation fails."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        status_code: str = "error",
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code


@dataclass
class LLMGenerationResult:
    """Structured outcome from local Qwen 2.5 (Ollama) or deterministic fallback invocation."""

    data: BaseModel
    provider_used: str
    model_used: str
    used_fallback: bool
    fallback_reason: str | None = None


@dataclass
class LLMTextResult:
    """Natural-language conversational outcome from Qwen 2.5 (Ollama) or deterministic fallback."""

    text: str
    provider_used: str
    model_used: str
    used_fallback: bool
    fallback_reason: str | None = None


class LLMProvider:
    """Local LLM client using Qwen 2.5 1.5B via Ollama + transparent Deterministic Fallback (₹0 external cost)."""

    def __init__(
        self,
        settings: Settings | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        global_settings = get_settings()
        self._honor_runtime_override = settings is None or settings is global_settings
        self.settings = settings or global_settings
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else float(getattr(self.settings, "ollama_timeout_seconds", 120.0))
        )
        self.max_retries = (
            max_retries
            if max_retries is not None
            else int(getattr(self.settings, "ollama_max_retries", 1))
        )

    def effective_provider(self) -> str:
        """Return configured provider, honoring safe Settings toggle when using global app settings."""
        if self._honor_runtime_override and _RUNTIME_PROVIDER_OVERRIDE in SAFE_PROVIDERS:
            return _RUNTIME_PROVIDER_OVERRIDE  # type: ignore[return-value]
        return self.settings.llm_provider.strip().lower() or "fallback"

    def ollama_base_url(self) -> str:
        return (getattr(self.settings, "ollama_base_url", "http://127.0.0.1:11434") or "").strip().rstrip("/")

    def configured_model_name(self) -> str:
        if self.effective_provider() == "ollama":
            return (getattr(self.settings, "ollama_model", ALLOWED_OLLAMA_MODEL) or "").strip()
        return "deterministic-educational-engine"

    def _config_fingerprint(self) -> str:
        raw = "|".join(
            [
                self.effective_provider(),
                self.ollama_base_url(),
                self.configured_model_name(),
            ]
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def _record_runtime_state(
        self,
        *,
        external_connected: bool,
        ollama_connected: bool,
        model_available: bool,
        generation_verified: bool,
        status_code: str,
        detail: str | None,
    ) -> None:
        configured = self.effective_provider()
        _VERIFICATION_CACHE[self._config_fingerprint()] = {
            "configured_provider": configured,
            "active_provider": "ollama" if external_connected else "fallback",
            "model": ALLOWED_OLLAMA_MODEL if external_connected else "deterministic-educational-engine",
            "base_url": self.ollama_base_url() or "http://127.0.0.1:11434",
            "ollama_connected": ollama_connected,
            "model_available": model_available,
            "generation_verified": generation_verified,
            "external_connected": external_connected,
            "fallback_active": not external_connected,
            "status_code": status_code,
            "available_providers": list(SAFE_PROVIDERS),
            "detail": detail,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "checked_ts": time.monotonic(),
        }

    def is_external_llm_configured(self) -> bool:
        """Return True only when local Ollama ('ollama') with valid base URL is selected."""
        provider = self.effective_provider()
        if provider == "ollama":
            return bool(self.ollama_base_url())
        return False

    def _inspect_ollama_tags(self) -> tuple[bool, bool, str | None]:
        """Check GET /api/tags and verify exact presence of qwen2.5:1.5b (never pulls or uses qwen3:4b)."""
        base_url = self.ollama_base_url()
        if not base_url:
            return False, False, "OLLAMA_BASE_URL is empty."

        try:
            with httpx.Client(timeout=min(float(self.timeout_seconds), 8.0)) as client:
                response = client.get(f"{base_url}/api/tags")
        except httpx.TimeoutException:
            return (
                False,
                False,
                f"Timed out checking Ollama tags at {base_url}. Ensure Ollama is running locally.",
            )
        except httpx.HTTPError as exc:
            return (
                False,
                False,
                f"Ollama is unreachable at {base_url} ({exc.__class__.__name__}). Start Ollama locally.",
            )

        if response.status_code >= 400:
            return (
                False,
                False,
                f"Ollama /api/tags returned HTTP {response.status_code}.",
            )

        try:
            payload = response.json()
        except ValueError:
            return False, False, "Ollama /api/tags returned invalid JSON."

        models = payload.get("models") if isinstance(payload, dict) else None
        installed_names: list[str] = []
        if isinstance(models, list):
            for entry in models:
                if not isinstance(entry, dict):
                    continue
                for key in ("name", "model"):
                    val = str(entry.get(key) or "").strip()
                    if val:
                        installed_names.append(val)

        has_qwen25 = any(name.lower() == ALLOWED_OLLAMA_MODEL for name in installed_names)
        if not has_qwen25:
            return (
                True,
                False,
                f"Model '{ALLOWED_OLLAMA_MODEL}' is not installed in Ollama. "
                f"Install it locally with: `ollama pull {ALLOWED_OLLAMA_MODEL}` (automatic downloads are disabled).",
            )

        return True, True, None

    def verify_external_connection(self, *, force: bool = False) -> dict[str, object]:
        """Verify Ollama is running, qwen2.5:1.5b is in /api/tags, AND an actual /api/chat generation succeeds."""
        configured = self.effective_provider()
        base_url = self.ollama_base_url() or "http://127.0.0.1:11434"
        now_iso = datetime.now(timezone.utc).isoformat()

        if configured == "fallback":
            return {
                "configured_provider": "fallback",
                "active_provider": "fallback",
                "model": "deterministic-educational-engine",
                "base_url": base_url,
                "ollama_connected": False,
                "model_available": False,
                "generation_verified": False,
                "external_connected": False,
                "fallback_active": True,
                "status_code": "fallback",
                "available_providers": list(SAFE_PROVIDERS),
                "detail": "Deterministic Fallback mode selected.",
                "checked_at": now_iso,
            }

        if configured != "ollama":
            return {
                "configured_provider": configured,
                "active_provider": "fallback",
                "model": "deterministic-educational-engine",
                "base_url": base_url,
                "ollama_connected": False,
                "model_available": False,
                "generation_verified": False,
                "external_connected": False,
                "fallback_active": True,
                "status_code": "provider_blocked",
                "available_providers": list(SAFE_PROVIDERS),
                "detail": (
                    f"Provider '{configured}' is disabled. SkillPilot AI permits only local Ollama "
                    f"({ALLOWED_OLLAMA_MODEL}) or Deterministic Fallback."
                ),
                "checked_at": now_iso,
            }

        fp = self._config_fingerprint()
        cached = _VERIFICATION_CACHE.get(fp)
        if (
            not force
            and cached is not None
            and (time.monotonic() - float(cached.get("checked_ts", 0))) < 300.0
        ):
            return {k: v for k, v in cached.items() if k != "checked_ts"}

        try:
            validate_ollama_model_name(self.configured_model_name())
        except LLMProviderError as exc:
            self._record_runtime_state(
                external_connected=False,
                ollama_connected=False,
                model_available=False,
                generation_verified=False,
                status_code=exc.status_code,
                detail=str(exc),
            )
            return {k: v for k, v in _VERIFICATION_CACHE[fp].items() if k != "checked_ts"}

        ollama_up, model_present, tags_error = self._inspect_ollama_tags()
        if not ollama_up:
            self._record_runtime_state(
                external_connected=False,
                ollama_connected=False,
                model_available=False,
                generation_verified=False,
                status_code="ollama_unavailable",
                detail=tags_error,
            )
            return {k: v for k, v in _VERIFICATION_CACHE[fp].items() if k != "checked_ts"}

        if not model_present:
            self._record_runtime_state(
                external_connected=False,
                ollama_connected=True,
                model_available=False,
                generation_verified=False,
                status_code="model_missing",
                detail=tags_error,
            )
            return {k: v for k, v in _VERIFICATION_CACHE[fp].items() if k != "checked_ts"}

        try:
            raw, returned_model = self._call_ollama_chat_raw(
                [{"role": "system", "content": "Return strict JSON only."}, {"role": "user", "content": 'Reply with JSON: {"ok": true}'}],
                max_tokens=48,
                temperature=0.1,
            )
            self._parse_json_payload(raw, _HealthPingOutput)
            self._record_runtime_state(
                external_connected=True,
                ollama_connected=True,
                model_available=True,
                generation_verified=True,
                status_code="ok",
                detail=f"Verified live generation from Ollama model '{returned_model}'.",
            )
        except LLMProviderError as exc:
            self._record_runtime_state(
                external_connected=False,
                ollama_connected=True,
                model_available=True,
                generation_verified=False,
                status_code=exc.status_code,
                detail=str(exc),
            )

        return {k: v for k, v in _VERIFICATION_CACHE[fp].items() if k != "checked_ts"}

    def describe_active_provider(self) -> dict[str, object]:
        """Return honest runtime Ollama/Fallback capability metadata."""
        configured = self.effective_provider()
        cached = _VERIFICATION_CACHE.get(self._config_fingerprint())
        external_connected = bool(cached.get("external_connected")) if cached else False
        return {
            "configured_provider": configured,
            "active_mode": "ollama_local" if external_connected else "fallback",
            "model": ALLOWED_OLLAMA_MODEL if configured == "ollama" else "deterministic-educational-engine",
            "base_url": self.ollama_base_url(),
            "external_configured": self.is_external_llm_configured(),
            "external_connected": external_connected,
        }

    # ------------------------------------------------------------------
    # Ollama Native /api/chat Implementation (qwen2.5:1.5b only)
    # ------------------------------------------------------------------

    @staticmethod
    def _compact_messages(messages: list[dict[str, str]]) -> list[dict[str, str]]:
        """Trim older chat history concisely for fast Qwen 2.5 1.5B inference while preserving context."""
        system_msgs = [m for m in messages if m.get("role") == "system" and (m.get("content") or "").strip()]
        convo = [m for m in messages if m.get("role") != "system" and (m.get("content") or "").strip()]
        # Keep the last 6 non-system messages (up to 3 user/assistant pairs)
        trimmed = convo[-6:]
        compacted: list[dict[str, str]] = []
        for m in system_msgs:
            compacted.append({"role": "system", "content": m["content"].strip()})
        for idx, m in enumerate(trimmed):
            role = "assistant" if m.get("role") in {"assistant", "model"} else "user"
            content = m["content"].strip()
            # Keep most recent turn full, compress earlier history turns slightly to save small-model tokens
            if idx < len(trimmed) - 1 and len(content) > 450:
                content = content[:450].rstrip() + "..."
            compacted.append({"role": role, "content": content})
        return compacted

    def _call_ollama_chat_raw(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int = 480,
        temperature: float = 0.25,
        use_json_format: bool = True,
    ) -> tuple[str, str]:
        """Invoke POST {OLLAMA_BASE_URL}/api/chat with stream=false and strict model verification."""
        model_name = validate_ollama_model_name(self.configured_model_name())
        base_url = self.ollama_base_url()
        if not base_url:
            raise LLMProviderError(
                "OLLAMA_BASE_URL is not configured.",
                retryable=False,
                status_code="ollama_unavailable",
            )

        url = f"{base_url}/api/chat"
        payload: dict[str, object] = {
            "model": model_name,
            "stream": False,
            "keep_alive": "15m",
            "messages": self._compact_messages(messages),
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if use_json_format:
            payload["format"] = "json"

        last_error: LLMProviderError | None = None
        retries = max(int(self.max_retries), 0)
        for attempt in range(retries + 1):
            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(url, json=payload)

                if response.status_code == 404:
                    detail_msg = ""
                    try:
                        detail_msg = str(response.json().get("error") or "").strip()
                    except ValueError:
                        pass
                    raise LLMProviderError(
                        f"Ollama model '{model_name}' not found (HTTP 404). "
                        f"Install it locally via `ollama pull {model_name}` ({detail_msg}).",
                        retryable=False,
                        status_code="model_missing",
                    )

                if response.status_code >= 500:
                    raise LLMProviderError(
                        f"Ollama returned server error (HTTP {response.status_code})",
                        retryable=True,
                        status_code="error",
                    )

                if response.status_code >= 400:
                    raise LLMProviderError(
                        f"Ollama rejected request (HTTP {response.status_code}): {response.text[:180]}",
                        retryable=False,
                        status_code="error",
                    )

                body = response.json()
                returned_model = str(body.get("model") or "").strip()
                if not returned_model or returned_model.lower() != ALLOWED_OLLAMA_MODEL:
                    raise LLMProviderError(
                        f"Ollama returned unexpected model '{returned_model or 'unknown'}' instead of '{ALLOWED_OLLAMA_MODEL}'.",
                        retryable=False,
                        status_code="model_blocked",
                    )

                msg = body.get("message")
                content = msg.get("content") if isinstance(msg, dict) else None
                if not isinstance(content, str) or not content.strip():
                    raise LLMProviderError(
                        "Empty response content from Qwen 2.5 (Ollama)",
                        retryable=False,
                        status_code="invalid_json",
                    )
                return content, returned_model
            except LLMProviderError as exc:
                last_error = exc
                if not exc.retryable:
                    raise
            except httpx.TimeoutException as exc:
                last_error = LLMProviderError(
                    f"Ollama qwen2.5:1.5b request timed out after {self.timeout_seconds}s",
                    retryable=True,
                    status_code="timeout",
                )
                last_error.__cause__ = exc
            except httpx.HTTPError as exc:
                last_error = LLMProviderError(
                    f"Ollama is unreachable at {base_url} ({exc.__class__.__name__})",
                    retryable=False,
                    status_code="ollama_unavailable",
                )
                last_error.__cause__ = exc
                raise last_error
            except (ValueError, KeyError, TypeError) as exc:
                last_error = LLMProviderError(
                    f"Malformed response payload from Ollama: {exc}",
                    retryable=False,
                    status_code="invalid_json",
                )
                raise last_error

            if attempt < retries:
                time.sleep(0.5)

        raise last_error or LLMProviderError("Ollama invocation failed", status_code="error")

    def _call_ollama_messages(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        *,
        max_tokens: int = 480,
        use_json_format: bool = True,
    ) -> str:
        full_messages = [{"role": "system", "content": system_prompt}, *messages]
        content, _returned_model = self._call_ollama_chat_raw(
            full_messages,
            max_tokens=max_tokens,
            use_json_format=use_json_format,
        )
        return content

    @staticmethod
    def _parse_json_payload(raw_text: str, response_model: type[ModelT]) -> ModelT:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        try:
            data = json.loads(cleaned)
            return response_model.model_validate(data)
        except (json.JSONDecodeError, ValidationError):
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start != -1 and end > start:
                try:
                    data = json.loads(cleaned[start : end + 1])
                    return response_model.model_validate(data)
                except (json.JSONDecodeError, ValidationError) as exc:
                    raise LLMProviderError(
                        f"Invalid structured JSON output from qwen2.5:1.5b: {exc}",
                        retryable=False,
                        status_code="invalid_json",
                    ) from exc
            raise LLMProviderError(
                "Invalid structured JSON output from qwen2.5:1.5b: response was not valid JSON",
                retryable=False,
                status_code="invalid_json",
            )

    def _fallback_result(
        self,
        *,
        reason: str,
        fallback_builder: Callable[[], ModelT],
    ) -> LLMGenerationResult:
        """Return local Deterministic Fallback ONLY — never calls external or paid APIs."""
        return LLMGenerationResult(
            data=fallback_builder(),
            provider_used="fallback",
            model_used="deterministic-educational-engine",
            used_fallback=True,
            fallback_reason=reason,
        )

    def _check_provider_before_call(self) -> str | None:
        configured = self.effective_provider()
        if configured == "fallback":
            return "Deterministic Fallback mode is active."
        if configured != "ollama":
            return (
                f"Provider '{configured}' is blocked; only local Ollama ({ALLOWED_OLLAMA_MODEL}) "
                "or Deterministic Fallback are permitted."
            )
        if not self.ollama_base_url():
            return "OLLAMA_BASE_URL is not configured."
        return None

    def _generate_with_single_json_retry(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, str]],
        response_model: type[ModelT],
        max_tokens: int,
    ) -> ModelT:
        """Call Ollama JSON mode and retry at most once with a concise correction prompt if invalid JSON."""
        raw = self._call_ollama_messages(
            system_prompt,
            messages,
            max_tokens=max_tokens,
            use_json_format=True,
        )
        try:
            return self._parse_json_payload(raw, response_model)
        except LLMProviderError as first_exc:
            if first_exc.status_code != "invalid_json":
                raise
            logger.info("Retrying structured JSON output once for %s after invalid JSON.", response_model.__name__)
            retry_messages = [
                *messages[-4:],
                {"role": "assistant", "content": raw[:280]},
                {
                    "role": "user",
                    "content": "Return ONLY valid JSON matching the exact schema keys with no extra commentary.",
                },
            ]
            raw_retry = self._call_ollama_messages(
                system_prompt,
                retry_messages,
                max_tokens=max_tokens,
                use_json_format=True,
            )
            return self._parse_json_payload(raw_retry, response_model)

    def generate_chat_text(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, str]],
        fallback_builder: Callable[[], str],
        max_tokens: int = 380,
    ) -> LLMTextResult:
        """Generate natural plain-text conversational response via Qwen 2.5 without forcing JSON."""
        block_reason = self._check_provider_before_call()
        if block_reason is not None:
            return LLMTextResult(
                text=fallback_builder(),
                provider_used="fallback",
                model_used="deterministic-educational-engine",
                used_fallback=True,
                fallback_reason=block_reason,
            )

        try:
            reply_text = self._call_ollama_messages(
                system_prompt,
                messages,
                max_tokens=max_tokens,
                use_json_format=False,
            ).strip()
            if not reply_text:
                raise LLMProviderError(
                    "Empty response content from Qwen 2.5 (Ollama)",
                    retryable=False,
                    status_code="error",
                )
            self._record_runtime_state(
                external_connected=True,
                ollama_connected=True,
                model_available=True,
                generation_verified=True,
                status_code="ok",
                detail=f"Verified live generation from Ollama model '{ALLOWED_OLLAMA_MODEL}'.",
            )
            return LLMTextResult(
                text=reply_text,
                provider_used="ollama",
                model_used=ALLOWED_OLLAMA_MODEL,
                used_fallback=False,
                fallback_reason=None,
            )
        except LLMProviderError as exc:
            self._record_runtime_state(
                external_connected=False,
                ollama_connected=exc.status_code != "ollama_unavailable",
                model_available=exc.status_code not in {"ollama_unavailable", "model_missing", "model_blocked"},
                generation_verified=False,
                status_code=exc.status_code,
                detail=str(exc),
            )
            logger.warning("Local Ollama chat failed; falling back cleanly: %s", exc)
            return LLMTextResult(
                text=fallback_builder(),
                provider_used="fallback",
                model_used="deterministic-educational-engine",
                used_fallback=True,
                fallback_reason=str(exc),
            )

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[ModelT],
        fallback_builder: Callable[[], ModelT],
        max_tokens: int = 520,
    ) -> LLMGenerationResult:
        """Generate a Pydantic-validated output via Ollama (qwen2.5:1.5b) or transparent deterministic fallback."""
        block_reason = self._check_provider_before_call()
        if block_reason is not None:
            return self._fallback_result(reason=block_reason, fallback_builder=fallback_builder)

        try:
            parsed = self._generate_with_single_json_retry(
                system_prompt=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
                response_model=response_model,
                max_tokens=max_tokens,
            )
            self._record_runtime_state(
                external_connected=True,
                ollama_connected=True,
                model_available=True,
                generation_verified=True,
                status_code="ok",
                detail=f"Verified live generation from Ollama model '{ALLOWED_OLLAMA_MODEL}'.",
            )
            return LLMGenerationResult(
                data=parsed,
                provider_used="ollama",
                model_used=ALLOWED_OLLAMA_MODEL,
                used_fallback=False,
                fallback_reason=None,
            )
        except LLMProviderError as exc:
            if exc.status_code != "invalid_json":
                self._record_runtime_state(
                    external_connected=False,
                    ollama_connected=exc.status_code != "ollama_unavailable",
                    model_available=exc.status_code not in {"ollama_unavailable", "model_missing", "model_blocked"},
                    generation_verified=False,
                    status_code=exc.status_code,
                    detail=str(exc),
                )
            logger.warning("Local Ollama (qwen2.5:1.5b) unavailable/invalid; falling back cleanly: %s", exc)
            return self._fallback_result(reason=str(exc), fallback_builder=fallback_builder)

    def generate_chat_structured(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, str]],
        response_model: type[ModelT],
        fallback_builder: Callable[[], ModelT],
        max_tokens: int = 460,
    ) -> LLMGenerationResult:
        """Generate structured multi-turn output via Ollama (qwen2.5:1.5b) with single JSON retry or fallback."""
        block_reason = self._check_provider_before_call()
        if block_reason is not None:
            return self._fallback_result(reason=block_reason, fallback_builder=fallback_builder)

        try:
            parsed = self._generate_with_single_json_retry(
                system_prompt=system_prompt,
                messages=messages,
                response_model=response_model,
                max_tokens=max_tokens,
            )
            self._record_runtime_state(
                external_connected=True,
                ollama_connected=True,
                model_available=True,
                generation_verified=True,
                status_code="ok",
                detail=f"Verified live generation from Ollama model '{ALLOWED_OLLAMA_MODEL}'.",
            )
            return LLMGenerationResult(
                data=parsed,
                provider_used="ollama",
                model_used=ALLOWED_OLLAMA_MODEL,
                used_fallback=False,
                fallback_reason=None,
            )
        except LLMProviderError as exc:
            if exc.status_code != "invalid_json":
                self._record_runtime_state(
                    external_connected=False,
                    ollama_connected=exc.status_code != "ollama_unavailable",
                    model_available=exc.status_code not in {"ollama_unavailable", "model_missing", "model_blocked"},
                    generation_verified=False,
                    status_code=exc.status_code,
                    detail=str(exc),
                )
            logger.warning("Local Ollama conversational call failed; falling back cleanly: %s", exc)
            return self._fallback_result(reason=str(exc), fallback_builder=fallback_builder)

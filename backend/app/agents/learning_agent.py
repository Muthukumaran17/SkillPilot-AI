from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from app.agents.conversation_agent import build_educational_guide
from app.agents.tools import AgentToolbox
from app.evaluation.questions import (
    SubjectArea,
    infer_subject_area_for_topic,
    map_level_to_difficulty,
    validate_question_selection,
)
from app.memory.manager import StudentContext
from app.schemas.agent import GeneratedQuestionPublic, LearnPayload
from app.schemas.session import LearningSessionRead
from app.schemas.student import TeachingStyle
from app.services.llm_provider import LLMProvider


@dataclass
class LearningOutcome:
    """Result from LearningAgent execution."""

    message: str
    payload: LearnPayload
    session_id: int
    decision: str
    rationale: str
    provider_used: str
    used_fallback: bool
    fallback_reason: str | None


class _LLMExplanationOutput(BaseModel):
    explanation: str


_SUBJECT_DISPLAY_NAMES: dict[SubjectArea, str] = {
    "quantitative_aptitude": "Quantitative Aptitude",
    "logical_reasoning": "Logical Reasoning",
    "verbal_ability": "Verbal Ability",
    "programming_fundamentals": "Programming Fundamentals",
}


def _infer_subject_area(topic: str | None, fallback_area: SubjectArea | None) -> SubjectArea | None:
    if fallback_area is not None:
        return fallback_area
    return infer_subject_area_for_topic(topic)


def compute_adaptive_difficulty(
    context: StudentContext,
    *,
    topic: str | None,
    explicit_difficulty: Literal["easy", "medium", "hard"] | None = None,
    current_difficulty: Literal["easy", "medium", "hard"] | None = None,
) -> tuple[Literal["easy", "medium", "hard"], str]:
    """Deterministic Python adaptive difficulty engine driven by real MySQL student performance.

    - Never flips difficulty from a single answer (requires >= 2 attempts for performance scaling).
    - Increases difficulty after consistent strong performance (>= 80% across >= 2 recent attempts).
    - Decreases difficulty after repeated incorrect answers (< 55% or >= 2 incorrect attempts).
    - Maintains current/baseline difficulty on mixed performance.
    Qwen 2.5 cannot override the selected difficulty; it must generate at this exact level.
    """
    if explicit_difficulty is not None:
        return explicit_difficulty, f"explicitly requested '{explicit_difficulty}' difficulty"

    baseline: Literal["easy", "medium", "hard"] = (
        current_difficulty or map_level_to_difficulty(context.student.current_level)
    )

    # Explicit user-feedback adaptation rule always takes precedence over automatic scaling
    diff_rule = next(
        (
            m
            for m in context.relevant_memories
            if m.memory_type == "adaptation_rule"
            and ("'easy' difficulty" in m.content.lower() or "'hard' difficulty" in m.content.lower())
        ),
        None,
    )
    if diff_rule is not None:
        if "'easy' difficulty" in diff_rule.content.lower():
            return "easy", "adaptive engine honored persisted MySQL adaptation rule ('easy' difficulty)"
        if "'hard' difficulty" in diff_rule.content.lower():
            return "hard", "adaptive engine honored persisted MySQL adaptation rule ('hard' difficulty)"

    t_low = (topic or "").strip().lower()
    topic_attempts = [
        a for a in context.recent_attempts if t_low and a.topic.strip().lower() == t_low
    ][:5]
    score_sample = topic_attempts if topic_attempts else context.recent_attempts[:5]
    matching_mastery = next(
        (m for m in context.topic_masteries if t_low and m.topic.strip().lower() == t_low),
        None,
    )

    # Require >= 2 attempts before escalating or reducing difficulty automatically
    if len(score_sample) >= 2:
        avg_score = sum(a.score for a in score_sample) / len(score_sample)
        recent_two = score_sample[:2]
        wrong_count = sum(1 for a in score_sample if not a.is_correct)
        if avg_score >= 80.0 and all(a.is_correct for a in recent_two):
            stepped: Literal["easy", "medium", "hard"] = (
                "medium" if baseline == "easy" else "hard"
            )
            return (
                stepped,
                f"adaptive engine increased difficulty to '{stepped}' after consistent strong MySQL performance ({avg_score:.0f}%)",
            )
        if wrong_count >= 2 or avg_score < 55.0:
            stepped_down: Literal["easy", "medium", "hard"] = (
                "medium" if baseline == "hard" else "easy"
            )
            return (
                stepped_down,
                f"adaptive engine reduced difficulty to '{stepped_down}' after repeated incorrect MySQL attempts ({avg_score:.0f}%)",
            )
        return (
            baseline,
            f"adaptive engine maintained '{baseline}' difficulty for mixed MySQL performance ({avg_score:.0f}%)",
        )

    if matching_mastery is not None and matching_mastery.attempts_count >= 2:
        if matching_mastery.classification == "weak" or matching_mastery.mastery_score < 55.0:
            return (
                "easy",
                f"adaptive engine chose 'easy' from weak MySQL mastery on {matching_mastery.topic} ({matching_mastery.mastery_score:.0f}%)",
            )
        if matching_mastery.classification == "strong" and matching_mastery.mastery_score >= 85.0:
            return (
                "hard",
                f"adaptive engine chose 'hard' from strong MySQL mastery on {matching_mastery.topic} ({matching_mastery.mastery_score:.0f}%)",
            )

    return baseline, f"maintained '{baseline}' difficulty (fewer than 2 recorded attempts)"


def extract_weak_concepts(context: StudentContext, *, topic: str | None) -> list[str]:
    """Extract concise weak concepts from persisted MySQL weakness memories and wrong attempts."""
    t_low = (topic or "").strip().lower()
    concepts: list[str] = []
    for mem in context.relevant_memories:
        if mem.memory_type == "weakness":
            if not t_low or (mem.topic or "").strip().lower() == t_low or t_low in mem.content.lower():
                concepts.append(mem.content[:120])
    for attempt in context.recent_attempts[:6]:
        if not attempt.is_correct and (not t_low or attempt.topic.strip().lower() == t_low):
            note = (attempt.evaluation_feedback or attempt.topic).strip()[:100]
            if note and note not in concepts:
                concepts.append(note)
    return concepts[:3]


class LearningAgent:
    """Explains concepts adaptively and generates validated, non-repetitive practice questions."""

    name = "LearningAgent"

    def __init__(self, llm_provider: LLMProvider | None = None) -> None:
        self.llm_provider = llm_provider or LLMProvider()

    def execute(
        self,
        *,
        toolbox: AgentToolbox,
        context: StudentContext,
        topic: str | None = None,
        subject_area: SubjectArea | None = None,
        difficulty: Literal["easy", "medium", "hard"] | None = None,
        question_count: int = 1,
        session_id: int | None = None,
        include_explanation: bool = True,
        prefer_mcq: bool = False,
    ) -> LearningOutcome:
        active_session = (
            next((s for s in context.sessions if s.id == session_id), None)
            if session_id is not None
            else context.active_session
        )

        requested_topic = (topic or "").strip() or None
        session_topic = active_session.focus_topic if active_session else None
        weak_topic = context.weak_topics[0].topic if context.weak_topics else None
        roadmap_topic = context.roadmap_items[0].topic if context.roadmap_items else None

        if requested_topic is not None:
            resolved_topic: str | None = requested_topic
            resolved_area = _infer_subject_area(resolved_topic, subject_area)
        elif subject_area is not None:
            candidates_in_area = [
                candidate
                for candidate in (session_topic, weak_topic, roadmap_topic)
                if candidate and infer_subject_area_for_topic(candidate) == subject_area
            ]
            resolved_topic = candidates_in_area[0] if candidates_in_area else None
            resolved_area = subject_area
        else:
            resolved_topic = session_topic or weak_topic or roadmap_topic or "Time and Work"
            resolved_area = _infer_subject_area(resolved_topic, None)

        strict_difficulty = difficulty is not None
        display_topic = resolved_topic or _SUBJECT_DISPLAY_NAMES.get(
            resolved_area or "quantitative_aptitude", "General Practice"
        )

        preferred_style: TeachingStyle = context.student.preferred_style  # type: ignore[assignment]
        style_memory = next(
            (
                m
                for m in context.relevant_memories
                if m.memory_type in {"preference", "adaptation_rule"}
                and any(s in m.content.lower() for s in ("step", "example", "concise"))
            ),
            None,
        )
        if style_memory is not None:
            lowered_mem = style_memory.content.lower()
            if "step" in lowered_mem:
                preferred_style = "step_by_step"
            elif "example" in lowered_mem:
                preferred_style = "example_driven"
            elif "concise" in lowered_mem:
                preferred_style = "concise"

        current_session_diff: Literal["easy", "medium", "hard"] | None = (
            active_session.difficulty_level  # type: ignore[assignment]
            if active_session and active_session.difficulty_level in {"easy", "medium", "hard"}
            else None
        )
        resolved_difficulty, difficulty_reason = compute_adaptive_difficulty(
            context,
            topic=resolved_topic,
            explicit_difficulty=difficulty,
            current_difficulty=current_session_diff,
        )
        weak_concepts = extract_weak_concepts(context, topic=resolved_topic)

        if active_session is None:
            active_session = toolbox.start_learning_session(
                focus_topic=display_topic,
                difficulty_level=resolved_difficulty,
                teaching_strategy=preferred_style,
                summary=f"Guided practice on {display_topic}",
            )

        generated = toolbox.generate_questions(
            subject_area=resolved_area,
            topic=resolved_topic,
            difficulty=resolved_difficulty,
            count=question_count,
            session_id=active_session.id,
            prefer_mcq=prefer_mcq,
            strict_difficulty=strict_difficulty,
            llm_provider=self.llm_provider,
            weak_concepts=weak_concepts,
            teaching_style=preferred_style,
        )
        limitation_note = toolbox.last_generation_limitation
        for q in generated:
            validate_question_selection(
                q,
                expected_subject_area=resolved_area,
                expected_topic=resolved_topic,
                expected_difficulty=resolved_difficulty,
                strict_difficulty=strict_difficulty,
            )

        topic_for_payload = generated[0].topic if generated and resolved_topic is None else display_topic

        def _deterministic_explanation() -> _LLMExplanationOutput:
            if not generated:
                return _LLMExplanationOutput(
                    explanation=limitation_note
                    or f"No matching question is available for '{display_topic}'."
                )
            if not include_explanation:
                return _LLMExplanationOutput(
                    explanation=f"Practice set ready for {topic_for_payload}."
                )
            return _LLMExplanationOutput(
                explanation=build_educational_guide(
                    topic_for_payload,
                    difficulty=resolved_difficulty,
                    teaching_style=preferred_style,
                )
            )

        # Performance optimization for Qwen 2.5 1.5B: avoid a redundant second model call
        if not toolbox.last_generation_used_fallback and generated:
            provider_used = toolbox.last_generation_provider
            used_fallback = False
            fallback_reason = None
            explanation_text = (
                toolbox.last_generation_concept_guide
                or f"Focus on {generated[0].learning_objective}"
            )
        elif toolbox.last_generation_fallback_reason and self.llm_provider.effective_provider() == "ollama":
            # Ollama just failed/timed out during question generation — fall back cleanly without double-waiting
            provider_used = "fallback"
            used_fallback = True
            fallback_reason = toolbox.last_generation_fallback_reason
            explanation_text = _deterministic_explanation().explanation
        else:
            llm_result = self.llm_provider.generate_structured(
                system_prompt=(
                    "You are SkillPilot's Learning Agent. Write a concise 2-sentence concept guide matching the "
                    'style without revealing question answers. Return JSON: {"explanation": "..."}.'
                ),
                user_prompt=(
                    f"Topic: {topic_for_payload} | Difficulty: {resolved_difficulty} | Style: {preferred_style}"
                ),
                response_model=_LLMExplanationOutput,
                fallback_builder=_deterministic_explanation,
                max_tokens=240,
            )
            explanation_text = llm_result.data.explanation  # type: ignore[attr-defined]
            provider_used = llm_result.provider_used
            used_fallback = llm_result.used_fallback
            fallback_reason = llm_result.fallback_reason

        public_questions = [
            GeneratedQuestionPublic(
                question_id=q.id,
                session_id=active_session.id,
                subject_area=q.subject_area,
                topic=q.topic,
                category=q.category,  # type: ignore[arg-type]
                difficulty=q.difficulty,  # type: ignore[arg-type]
                question_type=q.question_format,  # type: ignore[arg-type]
                question_format=q.question_format,  # type: ignore[arg-type]
                question_text=q.question_text,
                options=q.options,
                hints=q.hints or [],
                learning_objective=q.learning_objective,
            )
            for q in generated
        ]

        payload = LearnPayload(
            topic=topic_for_payload,
            explanation=explanation_text,
            complexity_level=resolved_difficulty,
            teaching_style=preferred_style,
            questions=public_questions,
            session=LearningSessionRead.model_validate(active_session),
            requested_count=question_count,
            returned_count=len(public_questions),
            bank_limitation_note=limitation_note,
        )
        if not public_questions:
            reason_text = limitation_note or f"No matching question is available for '{topic_for_payload}'."
            decision = f"No matching questions available for '{topic_for_payload}' (subject={resolved_area or 'any'}, difficulty={resolved_difficulty})."
            rationale = (
                f"Enforced strict subject/topic matching for '{topic_for_payload}' without substituting from unrelated topics; "
                "0 unseen matching items remain."
            )
            return LearningOutcome(
                message=reason_text,
                payload=payload,
                session_id=active_session.id,
                decision=decision,
                rationale=rationale,
                provider_used=provider_used,
                used_fallback=used_fallback,
                fallback_reason=fallback_reason,
            )

        decision = (
            f"Generated {len(public_questions)} {resolved_difficulty} question(s) for "
            f"'{topic_for_payload}' using '{preferred_style}' explanation style ({difficulty_reason})."
        )
        rationale = (
            f"Selected topic '{topic_for_payload}' ({difficulty_reason}); style={preferred_style} from memory/profile."
        )
        summary_msg = (
            f"Prepared {len(public_questions)} {resolved_difficulty} practice question(s) on {topic_for_payload}."
            if not limitation_note
            else f"Prepared {len(public_questions)} {resolved_difficulty} practice question(s) on {topic_for_payload}. Note: {limitation_note}"
        )
        return LearningOutcome(
            message=summary_msg,
            payload=payload,
            session_id=active_session.id,
            decision=decision,
            rationale=rationale,
            provider_used=provider_used,
            used_fallback=used_fallback,
            fallback_reason=fallback_reason,
        )

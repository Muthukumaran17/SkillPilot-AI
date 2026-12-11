from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from app.agents.tools import AgentToolbox
from app.evaluation.questions import map_level_to_difficulty
from app.memory.manager import StudentContext
from app.schemas.agent import AdaptationPayload
from app.schemas.student import TeachingStyle
from app.services.llm_provider import LLMProvider


@dataclass
class AdaptationOutcome:
    """Result from AdaptationAgent execution."""

    message: str
    payload: AdaptationPayload
    decision: str
    rationale: str
    provider_used: str
    used_fallback: bool
    fallback_reason: str | None


class _LLMAdaptationOutput(BaseModel):
    recommendations: list[str]
    adaptation_reason: str


class AdaptationAgent:
    """Analyzes historical performance, memories, and feedback to adapt teaching strategy."""

    name = "AdaptationAgent"

    def __init__(self, llm_provider: LLMProvider | None = None) -> None:
        self.llm_provider = llm_provider or LLMProvider()

    def execute(
        self,
        *,
        toolbox: AgentToolbox,
        context: StudentContext,
        session_id: int | None = None,
        focus_topic: str | None = None,
        requested_difficulty: Literal["easy", "medium", "hard"] | None = None,
        apply_changes: bool = True,
    ) -> AdaptationOutcome:
        weak_topics = [m.topic for m in context.weak_topics]
        strong_topics = [m.topic for m in context.strong_topics]

        # Determine teaching style from latest explicit feedback or memory
        recommended_style: TeachingStyle = context.student.preferred_style  # type: ignore[assignment]
        style_reasons: list[str] = []

        latest_feedback = context.recent_feedback[0] if context.recent_feedback else None
        if latest_feedback is not None:
            if latest_feedback.style_preference == "step_by_step":
                recommended_style = "step_by_step"
                style_reasons.append("user feedback requested step-by-step explanations")
            elif latest_feedback.style_preference == "more_examples":
                recommended_style = "example_driven"
                style_reasons.append("user feedback requested more examples")
            elif latest_feedback.style_preference == "concise_hints":
                recommended_style = "concise"
                style_reasons.append("user feedback requested concise hints")
            elif latest_feedback.comment and "step" in latest_feedback.comment.lower():
                recommended_style = "step_by_step"
                style_reasons.append("feedback comment requested step-by-step guidance")

        # Determine difficulty from performance and pace feedback
        avg_recent_score = (
            sum(a.score for a in context.recent_attempts[:5]) / len(context.recent_attempts[:5])
            if context.recent_attempts
            else None
        )
        recommended_difficulty: Literal["easy", "medium", "hard"] = map_level_to_difficulty(
            context.student.current_level
        )
        diff_reasons: list[str] = []

        if requested_difficulty is not None:
            recommended_difficulty = requested_difficulty
            diff_reasons.append(f"student explicitly requested {requested_difficulty} questions")
        elif latest_feedback and latest_feedback.pace_feedback == "too_fast":
            recommended_difficulty = "easy"
            diff_reasons.append("pace feedback indicated lessons felt too fast")
        elif latest_feedback and latest_feedback.pace_feedback == "too_slow" and (
            avg_recent_score is None or avg_recent_score >= 75.0
        ):
            recommended_difficulty = "hard"
            diff_reasons.append("pace feedback indicated student is ready for faster challenge")
        elif weak_topics and (avg_recent_score is not None and avg_recent_score < 60.0):
            recommended_difficulty = "easy"
            diff_reasons.append(
                f"recent accuracy ({avg_recent_score:.0f}%) and weak topics ({', '.join(weak_topics)}) indicate foundational scaffolding is needed"
            )
        elif not weak_topics and avg_recent_score is not None and avg_recent_score >= 85.0:
            recommended_difficulty = "hard"
            diff_reasons.append(
                f"high recent score ({avg_recent_score:.0f}%) supports advancing to harder problems"
            )

        primary_weak = focus_topic or (weak_topics[0] if weak_topics else None)

        def _deterministic_adapt() -> _LLMAdaptationOutput:
            recs: list[str] = []
            if weak_topics:
                recs.append(
                    f"Prioritize targeted {recommended_difficulty} drills on weak topic(s): {', '.join(weak_topics)}."
                )
            else:
                recs.append(
                    f"Continue {recommended_difficulty} practice across placement core topics."
                )
            recs.append(
                f"Deliver explanations using '{recommended_style}' strategy with progressive hints."
            )
            if strong_topics:
                recs.append(
                    f"Reduce repetitive drills on strong topic(s) ({', '.join(strong_topics)}) to quick weekly refreshers."
                )
            reasons = style_reasons + diff_reasons
            if not reasons:
                reasons.append(
                    f"based on current {context.student.current_level} level and {len(context.relevant_memories)} stored memories"
                )
            reason_text = (
                f"Adapted to '{recommended_style}' style and '{recommended_difficulty}' difficulty because "
                + "; ".join(reasons)
                + "."
            )
            return _LLMAdaptationOutput(recommendations=recs, adaptation_reason=reason_text)

        llm_result = self.llm_provider.generate_structured(
            system_prompt=(
                "You are SkillPilot's Adaptation Agent. Explain concisely WHY recommendations changed. "
                'Return JSON: {"recommendations": list[str], "adaptation_reason": str}.'
            ),
            user_prompt=(
                f"Weak: {weak_topics[:4]} | Strong: {strong_topics[:4]} | Avg score: {avg_recent_score} | "
                f"Style: {recommended_style} | Difficulty: {recommended_difficulty} | "
                f"Memories: {[m.content[:100] for m in context.relevant_memories[:3]]}"
            ),
            response_model=_LLMAdaptationOutput,
            fallback_builder=_deterministic_adapt,
            max_tokens=320,
        )
        parsed = llm_result.data
        assert isinstance(parsed, _LLMAdaptationOutput)

        persisted_memory_id: int | None = None
        if apply_changes:
            mem = toolbox.save_recommendation(
                recommendation_text=parsed.adaptation_reason,
                topic=primary_weak or "Adaptive Strategy",
                session_id=session_id,
                preferred_style=recommended_style,
                difficulty_level=recommended_difficulty,
            )
            persisted_memory_id = mem.id

        payload = AdaptationPayload(
            recommended_difficulty=recommended_difficulty,
            recommended_teaching_style=recommended_style,
            prioritized_weak_topics=weak_topics,
            recommendations=parsed.recommendations,
            adaptation_reason=parsed.adaptation_reason,
            memories_used=len(context.relevant_memories),
            feedback_entries_used=len(context.recent_feedback),
            persisted_rule_memory_id=persisted_memory_id,
        )
        return AdaptationOutcome(
            message=parsed.adaptation_reason,
            payload=payload,
            decision=(
                f"Adjusted teaching strategy to '{recommended_style}' and difficulty to "
                f"'{recommended_difficulty}'; prioritized weak topics: {', '.join(weak_topics) or 'none'}."
            ),
            rationale=parsed.adaptation_reason,
            provider_used=llm_result.provider_used,
            used_fallback=llm_result.used_fallback,
            fallback_reason=llm_result.fallback_reason,
        )

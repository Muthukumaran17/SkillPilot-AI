import re
from dataclasses import dataclass

from app.agents.tools import AgentToolbox
from app.memory.manager import StudentContext
from app.models.agent import GeneratedQuestion
from app.schemas.agent import AssessPayload
from app.schemas.mastery import TopicMasteryRead
from app.services.common import ResourceConflictError, ResourceNotFoundError
from app.services.llm_provider import LLMProvider


@dataclass
class AssessmentOutcome:
    """Result from AssessmentAgent execution."""

    message: str
    payload: AssessPayload
    session_id: int | None
    decision: str
    rationale: str
    provider_used: str
    used_fallback: bool


class AssessmentAgent:
    """Evaluates student answers, updates MySQL mastery, and detects weak/strong topics."""

    name = "AssessmentAgent"

    def __init__(self, llm_provider: LLMProvider | None = None) -> None:
        self.llm_provider = llm_provider or LLMProvider()

    def execute(
        self,
        *,
        toolbox: AgentToolbox,
        context: StudentContext,
        student_answer: str,
        question_id: int | None = None,
        session_id: int | None = None,
        topic: str | None = None,
        subtopic: str | None = None,
        question_text: str | None = None,
        correct_answer: str | None = None,
        response_time_seconds: float | None = None,
        hints_used: int = 0,
    ) -> AssessmentOutcome:
        target_question: GeneratedQuestion | None = None
        if question_id is not None:
            target_question = (
                toolbox.db.query(GeneratedQuestion)
                .filter(
                    GeneratedQuestion.id == question_id,
                    GeneratedQuestion.student_id == context.student.id,
                )
                .first()
            )
            if target_question is None:
                raise ResourceNotFoundError(
                    f"Generated question {question_id} not found for student {context.student.id}"
                )
            if target_question.answered:
                raise ResourceConflictError(
                    f"Question #{question_id} has already been assessed. Click 'Next Question' or request another question."
                )
        elif question_text is None or correct_answer is None:
            # Default to latest unanswered generated question for this student
            target_question = (
                toolbox.db.query(GeneratedQuestion)
                .filter(
                    GeneratedQuestion.student_id == context.student.id,
                    GeneratedQuestion.answered.is_(False),
                )
                .order_by(GeneratedQuestion.id.desc())
                .first()
            )
            if target_question is None:
                raise ResourceNotFoundError(
                    "No pending question found to assess. Generate a question or provide question_id."
                )

        if target_question is not None:
            resolved_topic = target_question.topic
            resolved_category = target_question.category
            resolved_difficulty = target_question.difficulty
            resolved_question_text = target_question.question_text
            resolved_correct = target_question.correct_answer
            resolved_explanation = target_question.explanation
            resolved_format = target_question.question_format
            resolved_options = target_question.options
            resolved_session_id = session_id or target_question.session_id
            resolved_gq_id = target_question.id
        else:
            resolved_topic = (topic or "General Aptitude").strip()
            resolved_category = "aptitude"
            resolved_difficulty = "medium"
            resolved_question_text = question_text or ""
            resolved_correct = correct_answer or ""
            resolved_explanation = f"Expected answer: {resolved_correct}"
            resolved_format = "mcq"
            resolved_options = None
            resolved_session_id = session_id or (
                context.active_session.id if context.active_session else None
            )
            resolved_gq_id = None

        cleaned_student_answer = re.sub(
            r"^(?:check\s+my\s+answer|my\s+answer\s+is|answer\s+is|submit\s+answer|answer)\s*[:\-]?\s*",
            "",
            student_answer.strip(),
            flags=re.IGNORECASE,
        ).strip() or student_answer.strip()

        outcome = toolbox.evaluate_answer(
            question_text=resolved_question_text,
            correct_answer=resolved_correct,
            explanation=resolved_explanation,
            student_answer=cleaned_student_answer,
            question_format=resolved_format,
            options=resolved_options,
            llm_provider=self.llm_provider,
        )

        resolved_subtopic = (
            subtopic.strip()
            if subtopic and subtopic.strip()
            else (target_question.learning_objective[:120] if target_question is not None else None)
        )

        attempt, mastery = toolbox.record_question_attempt(
            session_id=resolved_session_id,
            topic=resolved_topic,
            subtopic=resolved_subtopic,
            category=resolved_category,  # type: ignore[arg-type]
            difficulty=resolved_difficulty,  # type: ignore[arg-type]
            question_text=resolved_question_text,
            student_answer=cleaned_student_answer,
            is_correct=outcome.is_correct,
            score=outcome.score,
            evaluation_feedback=outcome.feedback,
            generated_question_id=resolved_gq_id,
            response_time_seconds=response_time_seconds,
            hints_used=hints_used,
        )

        # Update roadmap mastery progress if matching topic exists
        toolbox.update_roadmap_progress(
            resolved_topic,
            mastery_score=mastery.mastery_score,
            status="completed" if mastery.classification == "strong" else "in_progress",
        )

        # Store concise memory if weak or strong classification was reached
        if mastery.classification == "weak":
            toolbox.save_memory(
                memory_type="weakness",
                topic=mastery.topic,
                content=(
                    f"Weak area detected on {mastery.topic} ({mastery.mastery_score}% across "
                    f"{mastery.attempts_count} attempt(s)). Latest issue: "
                    f"{'; '.join(outcome.mistakes_identified) or 'needs foundational practice'}."
                ),
                session_id=resolved_session_id,
                confidence=0.9,
            )
        elif mastery.classification == "strong":
            toolbox.save_memory(
                memory_type="strength",
                topic=mastery.topic,
                content=(
                    f"Strong mastery in {mastery.topic} ({mastery.mastery_score}% across "
                    f"{mastery.attempts_count} attempt(s)). Ready for higher-difficulty problems."
                ),
                session_id=resolved_session_id,
                confidence=0.9,
            )

        all_masteries = toolbox.get_topic_mastery()
        weak_topics = [m.topic for m in all_masteries if m.classification == "weak"]
        strong_topics = [m.topic for m in all_masteries if m.classification == "strong"]

        next_recommendation = (
            f"Run Adaptation Agent or practice another foundational {mastery.topic} drill with step-by-step hints."
            if not outcome.is_correct or mastery.classification == "weak"
            else f"Great work on {mastery.topic}! Advance to harder problems or tackle weak topic: "
            + (weak_topics[0] if weak_topics else "next roadmap milestone")
            + "."
        )

        payload = AssessPayload(
            attempt_id=attempt.id,
            topic=mastery.topic,
            is_correct=outcome.is_correct,
            score=outcome.score,
            correct_answer=resolved_correct,
            explanation=resolved_explanation,
            mistakes_identified=outcome.mistakes_identified,
            updated_mastery=TopicMasteryRead.model_validate(mastery),
            detected_weak_topics=weak_topics,
            detected_strong_topics=strong_topics,
            next_recommendation=next_recommendation,
        )
        decision = (
            f"Evaluated '{mastery.topic}' answer -> {'Correct' if outcome.is_correct else 'Incorrect'} "
            f"({outcome.score}%); updated topic classification to '{mastery.classification}'."
        )
        rationale = (
            f"Calculated mastery across {mastery.attempts_count} attempt(s) in MySQL "
            f"({mastery.correct_count}/{mastery.attempts_count} correct, {mastery.mastery_score}%)."
        )
        return AssessmentOutcome(
            message=(
                f"{'Correct!' if outcome.is_correct else 'Incorrect.'} Score: {outcome.score:.0f}%. "
                f"Topic '{mastery.topic}' mastery is now {mastery.mastery_score:.1f}% ({mastery.classification})."
            ),
            payload=payload,
            session_id=resolved_session_id,
            decision=decision,
            rationale=rationale,
            provider_used=outcome.provider_used,
            used_fallback=outcome.used_fallback,
        )

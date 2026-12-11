from dataclasses import dataclass
import re

from pydantic import BaseModel, Field

from app.services.llm_provider import LLMProvider


@dataclass
class EvaluationOutcome:
    """Structured answer evaluation outcome."""

    is_correct: bool
    score: float
    mistakes_identified: list[str]
    feedback: str
    provider_used: str
    used_fallback: bool


class _LLMEvaluationSchema(BaseModel):
    is_correct: bool
    score: float = Field(ge=0.0, le=100.0)
    mistakes_identified: list[str] = Field(default_factory=list)
    feedback: str


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _extract_numeric_tokens(text: str) -> list[str]:
    return re.findall(r"-?\d+(?:\.\d+)?", text)


def evaluate_student_answer(
    *,
    question_text: str,
    correct_answer: str,
    explanation: str,
    student_answer: str,
    question_format: str,
    options: list[str] | None = None,
    llm_provider: LLMProvider | None = None,
) -> EvaluationOutcome:
    """Evaluate a student's answer deterministically for MCQ/numeric or with LLM for open-ended."""
    cleaned_student = student_answer.strip()
    if not cleaned_student:
        return EvaluationOutcome(
            is_correct=False,
            score=0.0,
            mistakes_identified=["No answer was submitted."],
            feedback="Please provide an answer or reasoning attempt before submitting.",
            provider_used="deterministic-evaluator",
            used_fallback=True,
        )

    norm_student = _normalize(cleaned_student)
    norm_correct = _normalize(correct_answer)

    # Exact, numeric, or option-letter match for MCQ / numerical / code output
    if question_format in {"mcq", "numerical", "code"}:
        matched_option = False
        if options and len(cleaned_student) == 1 and cleaned_student.upper() in "ABCD":
            idx = ord(cleaned_student.upper()) - ord("A")
            if 0 <= idx < len(options):
                matched_option = _normalize(options[idx]) == norm_correct

        is_exact = norm_student == norm_correct or matched_option
        if not is_exact:
            # Check numeric equivalence (e.g. "6" vs "6 days" or "12.50" vs "12.5%")
            student_nums = _extract_numeric_tokens(norm_student)
            correct_nums = _extract_numeric_tokens(norm_correct)
            if student_nums and correct_nums and len(student_nums) == len(correct_nums):
                try:
                    is_exact = all(
                        abs(float(s_val) - float(c_val)) <= 1e-4
                        for s_val, c_val in zip(student_nums, correct_nums, strict=True)
                    )
                except ValueError:
                    is_exact = student_nums == correct_nums

        if is_exact:
            return EvaluationOutcome(
                is_correct=True,
                score=100.0,
                mistakes_identified=[],
                feedback=f"Correct! {explanation}",
                provider_used="deterministic-evaluator",
                used_fallback=True,
            )

        return EvaluationOutcome(
            is_correct=False,
            score=0.0,
            mistakes_identified=[
                f"Submitted '{cleaned_student}', whereas the expected answer is '{correct_answer}'."
            ],
            feedback=f"Not quite. Review the step-by-step solution:\n{explanation}",
            provider_used="deterministic-evaluator",
            used_fallback=True,
        )

    # Conceptual / open-ended answer: try LLM if configured, else keyword-rubric deterministic check
    def _deterministic_conceptual() -> _LLMEvaluationSchema:
        keywords = [
            token.strip(".,()[]:;")
            for token in norm_correct.split()
            if len(token.strip(".,()[]:;")) >= 4
        ]
        unique_keywords = list(dict.fromkeys(keywords))
        matched = [kw for kw in unique_keywords if kw in norm_student]
        coverage = len(matched) / max(len(unique_keywords), 1)
        score = round(min(100.0, max(15.0, coverage * 130.0)), 1)
        is_correct = score >= 70.0
        mistakes = (
            []
            if is_correct
            else [
                "Answer missed key conceptual terms such as: "
                + ", ".join(kw for kw in unique_keywords[:4] if kw not in matched)
            ]
        )
        feedback = (
            f"Strong conceptual explanation (score {score}%). {explanation}"
            if is_correct
            else f"Partial explanation (score {score}%). Key reference:\n{explanation}"
        )
        return _LLMEvaluationSchema(
            is_correct=is_correct,
            score=score,
            mistakes_identified=mistakes,
            feedback=feedback,
        )

    provider = llm_provider or LLMProvider()
    llm_result = provider.generate_structured(
        system_prompt=(
            "You are an expert technical tutor grading a student's conceptual answer. "
            "Return JSON with fields: is_correct (bool), score (0-100), "
            "mistakes_identified (list of concise strings), feedback (string)."
        ),
        user_prompt=(
            f"Question: {question_text}\n"
            f"Reference Answer: {correct_answer}\n"
            f"Explanation: {explanation}\n"
            f"Student Answer: {cleaned_student}"
        ),
        response_model=_LLMEvaluationSchema,
        fallback_builder=_deterministic_conceptual,
    )
    parsed = llm_result.data
    assert isinstance(parsed, _LLMEvaluationSchema)
    return EvaluationOutcome(
        is_correct=parsed.is_correct,
        score=parsed.score,
        mistakes_identified=parsed.mistakes_identified,
        feedback=parsed.feedback,
        provider_used=llm_result.provider_used,
        used_fallback=llm_result.used_fallback,
    )

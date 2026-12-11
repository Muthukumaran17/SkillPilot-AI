from dataclasses import dataclass, field
import re
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.evaluation.evaluator import EvaluationOutcome, evaluate_student_answer
from app.evaluation.questions import (
    QuestionTemplate,
    QuestionValidationError,
    infer_subject_area_for_topic,
    map_level_to_difficulty,
    select_non_repetitive_question,
    select_non_repetitive_questions_batch,
    validate_generated_question,
    validate_question_selection,
)
from app.memory.manager import retrieve_relevant_memories, store_concise_memory
from app.models.agent import GeneratedQuestion
from app.models.learning import AgentMemory, LearningSession, QuestionAttempt, UserFeedback
from app.models.student import RoadmapItem, Student, TopicMastery
from app.schemas.attempt import QuestionAttemptCreate
from app.schemas.mastery import TopicMasteryCreate, TopicMasteryUpdate
from app.schemas.memory import MemoryType
from app.schemas.roadmap import RoadmapCategory, RoadmapItemCreate, RoadmapItemUpdate, RoadmapStatus
from app.schemas.session import LearningSessionCreate, LearningSessionUpdate
from app.schemas.student import StudentUpdate, TeachingStyle
from app.services import (
    attempt_service,
    feedback_service,
    mastery_service,
    roadmap_service,
    session_service,
    student_service,
)
from app.services.common import ensure_student_exists, ensure_student_session
from app.services.llm_provider import LLMProvider


@dataclass
class ToolTrace:
    """Audit record for a single backend tool invocation during agent execution."""

    tool_name: str
    status: Literal["success", "skipped", "error"]
    summary: str

    def to_dict(self) -> dict[str, str]:
        return {
            "tool_name": self.tool_name,
            "status": self.status,
            "summary": self.summary,
        }


class _LLMQuestionDraft(BaseModel):
    question_text: str
    options: list[str] | None = None
    correct_answer: str
    explanation: str
    learning_objective: str = "Practice core concepts accurately."
    hints: list[str] = Field(default_factory=lambda: ["Break the problem into small logical steps."])


class _LLMQuestionBatch(BaseModel):
    concept_guide: str | None = None
    questions: list[_LLMQuestionDraft] = Field(default_factory=list)


_OPTION_PREFIX_RE = re.compile(r"^[A-Da-d][\)\.\:\-]\s*")


def _strip_option_prefix(value: str) -> str:
    return _OPTION_PREFIX_RE.sub("", value.strip()).strip()


def _question_matches_topic_scope(text: str, *, topic: str | None, subject_area: str | None) -> bool:
    """Reject obvious off-topic hallucinations (e.g., SQL inside Time & Work or vice versa)."""
    low = f" {text.lower()} "
    t_low = (topic or "").lower()
    if "time and work" in t_low or "percent" in t_low or subject_area == "quantitative_aptitude":
        if any(m in low for m in ("select ", " join ", "polymorphism", "varchar", "malloc", "virtual function")):
            return False
    if any(k in t_low for k in ("sql", "java", "c++", "python", "oop", "array", "hash", "recursion")) or subject_area == "programming_fundamentals":
        if any(m in low for m in ("pipes fill", "cistern", "days working together")):
            return False
    return True


def _validate_qwen_draft_to_template(
    draft: _LLMQuestionDraft,
    *,
    subject_area: str,
    topic: str,
    difficulty: Literal["easy", "medium", "hard"],
    prefer_mcq: bool,
) -> QuestionTemplate | None:
    """Convert and strictly validate a Qwen-generated draft; return None if invalid."""
    q_text = (draft.question_text or "").strip()
    if len(q_text) < 15 or "..." in q_text or "[blank" in q_text.lower():
        return None
    if not _question_matches_topic_scope(q_text, topic=topic, subject_area=subject_area):
        return None

    raw_opts = [o.strip() for o in (draft.options or []) if o and o.strip()]
    cleaned_opts = [_strip_option_prefix(o) for o in raw_opts]
    # Keep distinct non-empty options only
    dedup_opts: list[str] = []
    seen_opt_low: set[str] = set()
    for opt in cleaned_opts:
        if opt.lower() not in seen_opt_low:
            seen_opt_low.add(opt.lower())
            dedup_opts.append(opt)

    q_format: Literal["mcq", "numerical", "conceptual", "code"] = (
        "mcq" if (prefer_mcq or len(dedup_opts) >= 3) else "conceptual"
    )
    if q_format == "mcq" and len(dedup_opts) < 3:
        return None

    ans = _strip_option_prefix(draft.correct_answer or "")
    if q_format == "mcq" and len(ans) == 1 and ans.upper() in "ABCD":
        idx = ord(ans.upper()) - ord("A")
        if 0 <= idx < len(dedup_opts):
            ans = dedup_opts[idx]
    if q_format == "mcq":
        # Match exact normalized option cleanly
        matched = next((opt for opt in dedup_opts if opt.lower() == ans.lower()), None)
        if matched is None:
            return None
        ans = matched

    category: Literal["aptitude", "programming"] = (
        "programming" if subject_area == "programming_fundamentals" else "aptitude"
    )
    hints = [h.strip() for h in (draft.hints or []) if h and h.strip()][:2] or [
        f"Focus on the core rule of {topic}."
    ]
    template = QuestionTemplate(
        subject_area=subject_area,  # type: ignore[arg-type]
        topic=topic,
        category=category,
        difficulty=difficulty,
        question_format=q_format,
        question_text=q_text,
        options=dedup_opts if q_format == "mcq" else None,
        correct_answer=ans,
        explanation=(draft.explanation or "").strip(),
        learning_objective=(draft.learning_objective or f"Apply {topic} principles accurately.").strip(),
        hints=hints,
    )
    try:
        validate_generated_question(template)
        validate_question_selection(
            template,
            expected_subject_area=subject_area,
            expected_topic=topic,
            expected_difficulty=difficulty,
            strict_difficulty=True,
        )
        return template
    except QuestionValidationError:
        return None


@dataclass
class AgentToolbox:
    """Reusable, student-isolated backend tools invoked by specialized agents."""

    db: Session
    student_id: int
    traces: list[ToolTrace] = field(default_factory=list)
    last_generation_limitation: str | None = None
    last_generation_provider: str = "fallback"
    last_generation_used_fallback: bool = True
    last_generation_fallback_reason: str | None = None
    last_generation_concept_guide: str | None = None

    def _record(self, tool_name: str, summary: str, status: Literal["success", "skipped", "error"] = "success") -> None:
        self.traces.append(ToolTrace(tool_name=tool_name, status=status, summary=summary))

    def get_student_profile(self) -> Student:
        student = student_service.get_student(self.db, self.student_id)
        self._record("retrieve_student_profile", f"Loaded student #{student.id} ({student.name})")
        return student

    def get_learning_goals(self) -> dict[str, object]:
        student = student_service.get_student(self.db, self.student_id)
        payload = {
            "target_role": student.target_role,
            "target_companies": student.target_companies or [],
            "learning_goal": student.learning_goal,
            "current_level": student.current_level,
            "preferred_style": student.preferred_style,
        }
        self._record("retrieve_learning_goals", f"Goal='{student.learning_goal or 'Not set'}'")
        return payload

    def get_roadmap(self) -> list[RoadmapItem]:
        items = roadmap_service.list_roadmap_items(self.db, self.student_id)
        self._record("retrieve_roadmap", f"Loaded {len(items)} roadmap items")
        return items

    def get_topic_mastery(self) -> list[TopicMastery]:
        masteries = mastery_service.list_topic_masteries(self.db, self.student_id)
        self._record("retrieve_topic_mastery", f"Loaded {len(masteries)} topic mastery entries")
        return masteries

    def create_roadmap_tasks(self, tasks: list[RoadmapItemCreate]) -> list[RoadmapItem]:
        existing = {
            item.topic.strip().lower()
            for item in roadmap_service.list_roadmap_items(self.db, self.student_id)
        }
        created: list[RoadmapItem] = []
        for task in tasks:
            if task.topic.strip().lower() in existing:
                continue
            item = roadmap_service.create_roadmap_item(self.db, self.student_id, task)
            created.append(item)
            existing.add(item.topic.strip().lower())
        self._record(
            "create_roadmap_tasks",
            f"Created {len(created)} new roadmap milestones ({len(tasks) - len(created)} skipped as existing)",
        )
        return created

    def update_roadmap_progress(
        self,
        topic: str,
        *,
        status: RoadmapStatus | None = None,
        mastery_score: float | None = None,
        notes: str | None = None,
    ) -> RoadmapItem | None:
        items = roadmap_service.list_roadmap_items(self.db, self.student_id)
        target = next(
            (item for item in items if item.topic.strip().lower() == topic.strip().lower()),
            None,
        )
        if target is None:
            self._record("update_roadmap_progress", f"No roadmap item matched '{topic}'", status="skipped")
            return None
        updated = roadmap_service.update_roadmap_item(
            self.db,
            self.student_id,
            target.id,
            RoadmapItemUpdate(status=status, mastery_score=mastery_score, notes=notes),
        )
        self._record("update_roadmap_progress", f"Updated roadmap '{updated.topic}' -> {updated.status}")
        return updated

    def start_learning_session(
        self,
        *,
        focus_topic: str | None,
        difficulty_level: Literal["easy", "medium", "hard"],
        teaching_strategy: TeachingStyle,
        summary: str | None = None,
    ) -> LearningSession:
        session = session_service.create_learning_session(
            self.db,
            self.student_id,
            LearningSessionCreate(
                focus_topic=focus_topic,
                difficulty_level=difficulty_level,
                teaching_strategy=teaching_strategy,
                summary=summary,
            ),
        )
        self._record(
            "start_learning_session",
            f"Started Session #{session.session_number} (topic={focus_topic or 'General'}, strategy={teaching_strategy})",
        )
        return session

    def generate_questions(
        self,
        *,
        subject_area: str | None = None,
        topic: str | None = None,
        difficulty: Literal["easy", "medium", "hard"] | None = None,
        count: int = 1,
        session_id: int | None = None,
        prefer_mcq: bool = False,
        strict_difficulty: bool = False,
        llm_provider: LLMProvider | None = None,
        weak_concepts: list[str] | None = None,
        teaching_style: TeachingStyle = "balanced",
    ) -> list[GeneratedQuestion]:
        ensure_student_exists(self.db, self.student_id)
        ensure_student_session(self.db, self.student_id, session_id)

        student = student_service.get_student(self.db, self.student_id)
        target_diff = difficulty or map_level_to_difficulty(student.current_level)
        self.last_generation_limitation = None
        self.last_generation_provider = "fallback"
        self.last_generation_used_fallback = True
        self.last_generation_fallback_reason = None
        self.last_generation_concept_guide = None

        seen_generated = {
            row.question_text.strip()
            for row in self.db.query(GeneratedQuestion)
            .filter(GeneratedQuestion.student_id == self.student_id)
            .all()
        }
        seen_attempted = {
            row.question_text.strip()
            for row in attempt_service.list_question_attempts(self.db, self.student_id)
        }
        seen_texts = seen_generated | seen_attempted

        session_seen = (
            {
                row.question_text.strip()
                for row in self.db.query(GeneratedQuestion)
                .filter(
                    GeneratedQuestion.student_id == self.student_id,
                    GeneratedQuestion.session_id == session_id,
                )
                .all()
            }
            if session_id is not None
            else set()
        )
        working_seen = seen_texts | session_seen

        requested = max(1, min(count, 5))
        selected_templates: list[QuestionTemplate] = []
        limitation_note: str | None = None

        if (
            llm_provider is not None
            and llm_provider.effective_provider() == "ollama"
            and llm_provider.is_external_llm_configured()
        ):
            locked_topic = (topic or "").strip() or (
                "Python Loops & Control Flow"
                if subject_area == "programming_fundamentals"
                else "Number Series"
                if subject_area == "logical_reasoning"
                else "Grammar & Error Spotting"
                if subject_area == "verbal_ability"
                else "Time and Work"
            )
            locked_subject = (
                subject_area
                or infer_subject_area_for_topic(locked_topic)
                or "quantitative_aptitude"
            )
            qwen_target = 1 if requested == 1 else min(requested, 2)
            weak_str = "; ".join((weak_concepts or [])[:2]) or "general core concepts"
            avoid_preview = [t[:80] for t in list(session_seen or seen_texts)[:3]]

            llm_res = llm_provider.generate_structured(
                system_prompt=(
                    "You are SkillPilot's Question Generator. Generate ONLY valid JSON matching:\n"
                    '{"concept_guide": "2 concise sentences", "questions": [{"question_text": "...", '
                    '"options": ["opt1", "opt2", "opt3", "opt4"], "correct_answer": "exact text of one option", '
                    '"explanation": "step-by-step solution", "learning_objective": "...", "hints": ["hint"]}]}\n'
                    f"Strict constraints: subject={locked_subject}, topic={locked_topic}, "
                    f"difficulty={target_diff} (DO NOT change difficulty/topic), style={teaching_style}."
                ),
                user_prompt=(
                    f"Create {qwen_target} distinct {target_diff} MCQ question(s) on '{locked_topic}'. "
                    f"Target weak concepts: {weak_str}. "
                    + (f"Do not repeat questions similar to: {avoid_preview}" if avoid_preview else "")
                ),
                response_model=_LLMQuestionBatch,
                fallback_builder=lambda: _LLMQuestionBatch(),
                max_tokens=560 if qwen_target == 1 else 820,
            )

            if not llm_res.used_fallback:
                batch = llm_res.data
                assert isinstance(batch, _LLMQuestionBatch)
                if batch.concept_guide and batch.concept_guide.strip():
                    self.last_generation_concept_guide = batch.concept_guide.strip()
                valid_from_qwen: list[QuestionTemplate] = []
                for draft in batch.questions:
                    if len(valid_from_qwen) >= requested:
                        break
                    tmpl = _validate_qwen_draft_to_template(
                        draft,
                        subject_area=locked_subject,
                        topic=locked_topic,
                        difficulty=target_diff,
                        prefer_mcq=True,
                    )
                    if tmpl is not None and tmpl.question_text.strip() not in working_seen:
                        valid_from_qwen.append(tmpl)
                        working_seen.add(tmpl.question_text.strip())

                if valid_from_qwen:
                    selected_templates.extend(valid_from_qwen)
                    self.last_generation_provider = "ollama"
                    self.last_generation_used_fallback = False
                else:
                    self.last_generation_provider = "fallback"
                    self.last_generation_used_fallback = True
                    self.last_generation_fallback_reason = (
                        "Qwen 2.5 output failed strict question/topic validation; used verified fallback bank."
                    )
            else:
                self.last_generation_provider = "fallback"
                self.last_generation_used_fallback = True
                self.last_generation_fallback_reason = llm_res.fallback_reason

        remaining = requested - len(selected_templates)
        if remaining > 0:
            bank_templates, limitation_note = select_non_repetitive_questions_batch(
                subject_area=subject_area,
                topic=topic,
                difficulty=target_diff,
                count=remaining,
                seen_question_texts=working_seen,
                session_seen_texts=session_seen,
                prefer_mcq=prefer_mcq,
                strict_difficulty=strict_difficulty,
            )
            selected_templates.extend(bank_templates)
            if selected_templates and len(selected_templates) >= requested:
                limitation_note = None

        self.last_generation_limitation = limitation_note

        created_questions: list[GeneratedQuestion] = []
        for template in selected_templates:
            validate_question_selection(
                template,
                expected_subject_area=subject_area,
                expected_topic=topic,
                expected_difficulty=target_diff,
                strict_difficulty=strict_difficulty,
            )
            record = GeneratedQuestion(
                student_id=self.student_id,
                session_id=session_id,
                subject_area=template.subject_area,
                topic=template.topic,
                category=template.category,
                difficulty=template.difficulty,
                question_format=template.question_format,
                question_text=template.question_text,
                options=template.options,
                hints=template.hints,
                correct_answer=template.correct_answer,
                explanation=template.explanation,
                learning_objective=template.learning_objective,
                answered=False,
            )
            self.db.add(record)
            self.db.commit()
            self.db.refresh(record)
            created_questions.append(record)

        self._record(
            "generate_questions",
            f"Generated and validated {len(created_questions)} question(s) (subject={subject_area or 'any'}, topic={topic or 'any'}, difficulty={target_diff}, source={self.last_generation_provider})"
            + (f" [{limitation_note}]" if limitation_note else ""),
            status="success" if created_questions else "skipped",
        )
        return created_questions

    def evaluate_answer(
        self,
        *,
        question_text: str,
        correct_answer: str,
        explanation: str,
        student_answer: str,
        question_format: str = "mcq",
        options: list[str] | None = None,
        llm_provider: LLMProvider | None = None,
    ) -> EvaluationOutcome:
        outcome = evaluate_student_answer(
            question_text=question_text,
            correct_answer=correct_answer,
            explanation=explanation,
            student_answer=student_answer,
            question_format=question_format,
            options=options,
            llm_provider=llm_provider,
        )
        self._record(
            "evaluate_answers",
            f"Evaluated answer -> correct={outcome.is_correct}, score={outcome.score}%",
        )
        return outcome

    def record_question_attempt(
        self,
        *,
        session_id: int | None,
        topic: str,
        category: Literal["aptitude", "programming"],
        difficulty: Literal["easy", "medium", "hard"],
        question_text: str,
        student_answer: str,
        is_correct: bool,
        score: float,
        evaluation_feedback: str,
        generated_question_id: int | None = None,
        subtopic: str | None = None,
        response_time_seconds: float | None = None,
        hints_used: int = 0,
    ) -> tuple[QuestionAttempt, TopicMastery]:
        ensure_student_session(self.db, self.student_id, session_id)
        derived_subject = infer_subject_area_for_topic(topic)
        attempt = attempt_service.create_question_attempt(
            self.db,
            self.student_id,
            QuestionAttemptCreate(
                session_id=session_id,
                generated_question_id=generated_question_id,
                topic=topic,
                subtopic=subtopic,
                category=category,
                difficulty=difficulty,
                question_text=question_text,
                student_answer=student_answer,
                is_correct=is_correct,
                score=score,
                response_time_seconds=response_time_seconds,
                hints_used=hints_used,
                evaluation_feedback=evaluation_feedback,
            ),
        )

        if generated_question_id is not None:
            gq = (
                self.db.query(GeneratedQuestion)
                .filter(
                    GeneratedQuestion.id == generated_question_id,
                    GeneratedQuestion.student_id == self.student_id,
                )
                .first()
            )
            if gq is not None:
                gq.answered = True
                if not derived_subject:
                    derived_subject = gq.subject_area
                self.db.commit()

        # Update or create TopicMastery in MySQL isolated strictly per topic (SQL never alters aptitude)
        existing_masteries = mastery_service.list_topic_masteries(self.db, self.student_id)
        existing = next(
            (m for m in existing_masteries if m.topic.strip().lower() == topic.strip().lower()),
            None,
        )
        if existing is None:
            classification: Literal["weak", "developing", "strong"] = (
                "strong" if score >= 80 else "developing" if score >= 55 else "weak"
            )
            mastery = mastery_service.create_topic_mastery(
                self.db,
                self.student_id,
                TopicMasteryCreate(
                    topic=topic,
                    category=category,
                    subject_area=derived_subject,
                    attempts_count=1,
                    correct_count=1 if is_correct else 0,
                    mastery_score=round(score, 1),
                    classification=classification,
                ),
            )
        else:
            new_attempts = existing.attempts_count + 1
            new_correct = existing.correct_count + (1 if is_correct else 0)
            new_score = round((existing.mastery_score * existing.attempts_count + score) / new_attempts, 1)
            new_class: Literal["weak", "developing", "strong"] = (
                "strong" if new_score >= 80 else "developing" if new_score >= 55 else "weak"
            )
            mastery = mastery_service.update_topic_mastery(
                self.db,
                self.student_id,
                existing.id,
                TopicMasteryUpdate(
                    subject_area=derived_subject or existing.subject_area,
                    attempts_count=new_attempts,
                    correct_count=new_correct,
                    mastery_score=new_score,
                    classification=new_class,
                ),
            )

        self._record(
            "record_question_attempts",
            f"Saved attempt #{attempt.id} & updated '{mastery.topic}' mastery ({mastery.mastery_score}%, {mastery.classification})",
        )
        return attempt, mastery

    def get_learning_history(self) -> dict[str, object]:
        sessions = session_service.list_learning_sessions(self.db, self.student_id)
        attempts = attempt_service.list_question_attempts(self.db, self.student_id)
        self._record(
            "retrieve_learning_history",
            f"Loaded {len(sessions)} sessions and {len(attempts)} question attempts",
        )
        return {"sessions": sessions, "attempts": attempts}

    def retrieve_memories(
        self, *, query_text: str | None = None, topic: str | None = None, limit: int = 12
    ) -> list[AgentMemory]:
        memories = retrieve_relevant_memories(
            self.db, self.student_id, query_text=query_text, topic=topic, limit=limit
        )
        self._record("retrieve_memories", f"Retrieved {len(memories)} relevant memories")
        return memories

    def save_memory(
        self,
        *,
        memory_type: MemoryType,
        content: str,
        topic: str | None = None,
        session_id: int | None = None,
        confidence: float = 0.85,
    ) -> AgentMemory:
        memory = store_concise_memory(
            self.db,
            self.student_id,
            memory_type=memory_type,
            content=content,
            topic=topic,
            session_id=session_id,
            confidence=confidence,
        )
        self._record(
            "save_memories",
            f"Persisted {memory.memory_type} memory #{memory.id} (topic={memory.topic or 'general'})",
        )
        return memory

    def retrieve_feedback(self) -> list[UserFeedback]:
        items = feedback_service.list_feedback(self.db, self.student_id)
        self._record("retrieve_feedback", f"Loaded {len(items)} feedback entries")
        return items

    def save_recommendation(
        self,
        *,
        recommendation_text: str,
        topic: str | None = None,
        session_id: int | None = None,
        preferred_style: TeachingStyle | None = None,
        difficulty_level: Literal["easy", "medium", "hard"] | None = None,
    ) -> AgentMemory:
        memory = self.save_memory(
            memory_type="adaptation_rule",
            content=recommendation_text,
            topic=topic,
            session_id=session_id,
            confidence=0.9,
        )
        if preferred_style is not None:
            student_service.update_student(
                self.db,
                self.student_id,
                StudentUpdate(preferred_style=preferred_style),
            )
        self._record(
            "save_recommendations",
            f"Saved adaptation recommendation for future sessions (style={preferred_style or 'unchanged'}, difficulty={difficulty_level or 'unchanged'})",
        )
        return memory

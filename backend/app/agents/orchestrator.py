import re
import time
from typing import Literal

from sqlalchemy.orm import Session

from app.agents.adaptation_agent import AdaptationAgent
from app.agents.assessment_agent import AssessmentAgent
from app.agents.conversation_agent import ConversationAgent, normalize_natural_text
from app.agents.learning_agent import LearningAgent
from app.agents.planning_agent import PlanningAgent
from app.agents.tools import AgentToolbox
from app.evaluation.questions import SubjectArea, infer_subject_area_for_topic
from app.memory.manager import StudentContext, build_student_context
from app.models.agent import AgentExecutionLog, GeneratedQuestion
from app.schemas.agent import (
    AgentActivityTrace,
    AgentAdaptRequest,
    AgentAssessRequest,
    AgentChatRequest,
    AgentExecutionLogRead,
    AgentHistoryResponse,
    AgentLearnRequest,
    AgentOrchestrationResponse,
    AgentPlanRequest,
    ComparisonChanges,
    GeneratedQuestionPublic,
    RequestType,
    SessionComparisonResponse,
    SessionSnapshot,
    ToolExecutionSummary,
)
from app.schemas.attempt import QuestionAttemptRead
from app.schemas.feedback import UserFeedbackRead
from app.schemas.mastery import TopicMasteryRead
from app.schemas.memory import AgentMemoryRead
from app.schemas.session import LearningSessionRead, LearningSessionUpdate
from app.services import (
    attempt_service,
    feedback_service,
    mastery_service,
    memory_service,
    session_service,
    student_service,
)
from app.services.common import ensure_student_exists
from app.services.llm_provider import LLMProvider

IntentKind = Literal[
    "chat",
    "plan",
    "learn",
    "assess",
    "adapt",
    "progress",
    "explain_mistake",
    "clarify",
]

_NEXT_QUESTION_EXACT = re.compile(
    r"^(next|next question|another|another question|one more|one more question|"
    r"more questions|give me another|give me another one|continue|"
    r"ask me the next question|skip)[\s.!?]*$",
    re.IGNORECASE,
)


def _infer_subject_from_text(message: str) -> SubjectArea | None:
    lowered = message.lower()
    if any(
        k in lowered
        for k in (
            "logical",
            "reasoning",
            "number series",
            "syllogism",
            "coding-decoding",
            "coding decoding",
        )
    ):
        return "logical_reasoning"
    if any(
        k in lowered
        for k in (
            "time and work",
            "time & work",
            "percent",
            "quantitative",
        )
    ):
        return "quantitative_aptitude"
    if any(k in lowered for k in ("verbal", "grammar", "reading", "english")):
        return "verbal_ability"
    if any(
        k in lowered
        for k in ("program", "coding", "python", "loop", "array", "recursion", "hash", "dsa")
    ):
        return "programming_fundamentals"
    if any(k in lowered for k in ("quant", "aptitude")):
        return "quantitative_aptitude"
    return None


def _infer_topic_from_text(message: str) -> str | None:
    lowered = message.lower()
    known_topics = [
        ("time and work", "Time and Work"),
        ("time & work", "Time and Work"),
        ("percentage", "Percentages"),
        ("number series", "Number Series"),
        ("syllogism", "Syllogisms & Deduction"),
        ("coding-decoding", "Coding-Decoding"),
        ("coding decoding", "Coding-Decoding"),
        ("grammar", "Grammar & Error Spotting"),
        ("reading", "Reading Comprehension & Inference"),
        ("python loop", "Python Loops & Control Flow"),
        ("for loop", "Python Loops & Control Flow"),
        ("while loop", "Python Loops & Control Flow"),
        ("loop", "Python Loops & Control Flow"),
        ("array", "Arrays & Complexity"),
        ("hash", "Hash Maps & Lookup"),
        ("recursion", "Recursion & Dynamic Programming"),
        ("dynamic programming", "Recursion & Dynamic Programming"),
    ]
    for needle, canonical in known_topics:
        if needle in lowered:
            return canonical
    non_loop_cs_markers = (
        "sql",
        "join",
        "database",
        "dbms",
        "java",
        "c++",
        "pointer",
        "oop",
        "polymorphism",
        "inheritance",
        "dictionary",
        "tuple",
        "decorator",
        "exception",
        "interview",
    )
    if "python" in lowered and not any(m in lowered for m in non_loop_cs_markers):
        return "Python Loops & Control Flow"
    return None


def _infer_difficulty_from_text(message: str) -> Literal["easy", "medium", "hard"] | None:
    lowered = message.lower()
    if any(k in lowered for k in ("easier", "easy", "beginner", "simpler", "basic")):
        return "easy"
    if any(k in lowered for k in ("harder", "hard", "advanced", "challenging", "tough")):
        return "hard"
    if any(k in lowered for k in ("medium", "intermediate")):
        return "medium"
    return None


def _wants_mcq(message: str) -> bool:
    lowered = message.lower()
    return any(k in lowered for k in ("multiple-choice", "multiple choice", "mcq", "options"))


def _infer_question_count(message: str) -> int:
    """Parse requested question count (1-5) from natural language chat input."""
    lowered = message.lower()
    word_map = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
    }
    digit_match = re.search(
        r"\b([1-9]\d*)\s+(?:more\s+)?(?:[a-z&\s]{0,30}\s+)?questions?\b", lowered
    )
    if digit_match:
        return max(1, min(int(digit_match.group(1)), 5))
    for word, val in word_map.items():
        if re.search(rf"\b{word}\b", lowered) and "question" in lowered:
            return val
    return 1


def classify_chat_intent(message: str, has_question_id: bool = False) -> IntentKind:
    """Classify a natural-language student request into conversational or specialized agent intent."""
    stripped = message.strip()
    lowered = normalize_natural_text(stripped)

    if _NEXT_QUESTION_EXACT.fullmatch(stripped) or any(
        phrase in lowered
        for phrase in (
            "next question",
            "another question",
            "one more question",
            "give me another one",
            "ask me the next question",
        )
    ):
        # "make the next question harder/easier" should adapt difficulty AND fetch next question
        if any(w in lowered for w in ("harder", "easier", "make the next")):
            return "adapt"
        return "learn"

    if any(
        phrase in lowered
        for phrase in (
            "why my answer is incorrect",
            "why was my answer",
            "why is my answer",
            "explain my mistake",
            "explain my answer",
            "explain that answer",
            "review my answer",
            "why was it wrong",
            "why is it incorrect",
            "explain the answer",
            "explain solution",
            "show the solution",
            "show answer",
        )
    ):
        return "explain_mistake"

    if has_question_id:
        return "assess"

    if any(
        kw in lowered
        for kw in (
            "learning progress",
            "my progress",
            "show progress",
            "progress report",
            "how am i doing",
            "weak area",
            "weak topic",
            "my weak",
            "strong topic",
            "performance summary",
        )
    ):
        return "progress"

    if any(
        kw in lowered
        for kw in ("my answer", "answer is", "submit answer", "evaluate", "check my answer", "grade")
    ):
        return "assess"

    if any(
        kw in lowered
        for kw in (
            "adapt",
            "adjust",
            "feedback",
            "too fast",
            "too slow",
            "step-by-step",
            "recommend next",
            "what should i do next",
            "what should i study next",
            "what should i learn next",
            "what should i practice next",
            "make the questions easier",
            "make it easier",
            "make the questions harder",
            "make it harder",
            "make the next question",
            "questions are too",
        )
    ):
        return "adapt"

    if any(
        kw in lowered
        for kw in (
            "plan",
            "roadmap",
            "schedule",
            "30 days",
            "30-day",
            "study plan",
            "placement plan",
        )
    ) or ("prepare" in lowered and any(w in lowered for w in ("days", "week", "schedule", "roadmap", "plan"))):
        return "plan"

    # Greetings, small talk, coaching statements, placement tips, and broad area follow-ups
    if (
        re.fullmatch(
            r"(hi+|hello+|hey+|hlo+|good\s+(morning|afternoon|evening)|namaste|yo|hola|thanks|thank you|thx|ty|ok|okay|cool|great|awesome)[!.,?\s]*",
            lowered,
        )
        or any(
            kw in lowered
            for kw in (
                "how are you",
                "how r u",
                "how's it going",
                "what can you do",
                "who are you",
                "how do you work",
                "your capabilities",
                "weak in",
                "bad at",
                "struggle with",
                "struggling with",
                "not good at",
                "placement tip",
                "preparation tip",
                "study tip",
                "tips for placement",
                "interview tip",
                "how should i prepare",
                "preparing for",
                "campus placement",
            )
        )
        or lowered.strip(" .!?")
        in {
            "aptitude",
            "quantitative",
            "quantitative aptitude",
            "quant",
            "math",
            "logical",
            "reasoning",
            "logical reasoning",
            "verbal",
            "verbal ability",
            "english",
            "programming",
            "coding",
            "dsa",
            "programming fundamentals",
        }
        or "technical interview" in lowered
        or any(
            k in f" {lowered} "
            for k in (" sql ", " join ", " joins ", " java ", " c++ ", " oop ", " polymorphism ", " dbms ")
        )
    ):
        return "chat"

    # Explicit open-ended CS/Python concept explanation (not asking for quiz questions or weather-like general clarify queries)
    if (
        any(w in lowered for w in ("explain", "what is", "how does", "difference between"))
        and not any(w in lowered for w in ("question", "quiz", "mcq", "practice", "test me"))
        and any(
            cs in lowered
            for cs in (
                "python",
                "java",
                "c++",
                "c#",
                "sql",
                "oop",
                "dbms",
                "database",
                "pointer",
                "dictionary",
                "tuple",
                "decorator",
                "class",
                "object",
                "inheritance",
                "algorithm",
                "complexity",
                "operating system",
                "network",
                "api",
                "interview",
            )
        )
        and _infer_topic_from_text(lowered) is None
        and _infer_subject_from_text(lowered) in (None, "programming_fundamentals")
    ):
        return "chat"

    if (
        _infer_subject_from_text(lowered) is not None
        or _infer_topic_from_text(lowered) is not None
        or any(
            kw in lowered
            for kw in (
                "question",
                "practice",
                "explain",
                "teach",
                "learn",
                "quiz",
                "test me",
                "hint",
                "harder",
                "easier",
                "medium",
                "example",
            )
        )
    ):
        return "learn"

    return "clarify"


class MainOrchestrator:
    """Central multi-agent coordinator routing requests, managing tools, and logging decisions."""

    def __init__(self, llm_provider: LLMProvider | None = None) -> None:
        self.llm_provider = llm_provider or LLMProvider()
        self.planning_agent = PlanningAgent(llm_provider=self.llm_provider)
        self.learning_agent = LearningAgent(llm_provider=self.llm_provider)
        self.assessment_agent = AssessmentAgent(llm_provider=self.llm_provider)
        self.adaptation_agent = AdaptationAgent(llm_provider=self.llm_provider)
        self.conversation_agent = ConversationAgent(llm_provider=self.llm_provider)

    @staticmethod
    def _persist_execution_log(
        db: Session,
        *,
        student_id: int,
        session_id: int | None,
        request_type: RequestType,
        selected_agent: str,
        request_summary: str,
        context_summary: str,
        toolbox: AgentToolbox,
        decision: str,
        rationale: str,
        response_summary: str,
        provider_used: str,
        used_fallback: bool,
        elapsed_ms: int,
    ) -> None:
        log = AgentExecutionLog(
            student_id=student_id,
            session_id=session_id,
            request_type=request_type,
            selected_agent=selected_agent,
            request_summary=request_summary[:500],
            retrieved_context_summary=context_summary,
            tools_executed=[trace.to_dict() for trace in toolbox.traces],
            decision=decision,
            rationale=rationale,
            response_summary=response_summary[:500],
            provider_used=provider_used,
            used_fallback=used_fallback,
            status="completed",
            execution_time_ms=elapsed_ms,
        )
        db.add(log)
        db.commit()

    def _build_activity_trace(
        self,
        *,
        selected_agent: str,
        request_type: RequestType,
        context: StudentContext,
        toolbox: AgentToolbox,
        decision: str,
        rationale: str,
        provider_used: str,
        used_fallback: bool,
        fallback_reason: str | None,
        elapsed_ms: int,
    ) -> AgentActivityTrace:
        return AgentActivityTrace(
            selected_agent=selected_agent,
            request_type=request_type,
            retrieved_context_summary=context.summary_text(),
            tools_executed=[
                ToolExecutionSummary(**trace.to_dict()) for trace in toolbox.traces
            ],
            decision=decision,
            rationale=rationale,
            provider_used=provider_used,
            used_fallback=used_fallback,
            fallback_reason=fallback_reason,
            execution_time_ms=elapsed_ms,
        )

    def run_plan(self, db: Session, request: AgentPlanRequest) -> AgentOrchestrationResponse:
        started = time.perf_counter()
        context = build_student_context(db, request.student_id, query_text=request.goal)
        toolbox = AgentToolbox(db=db, student_id=request.student_id)
        toolbox.get_student_profile()
        toolbox.get_learning_goals()
        toolbox.get_topic_mastery()
        toolbox.retrieve_memories(query_text=request.goal)

        outcome = self.planning_agent.execute(
            toolbox=toolbox,
            context=context,
            goal=request.goal,
            study_hours_per_day=request.study_hours_per_day,
            timeline_days=request.timeline_days,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        session_id = context.active_session.id if context.active_session else None

        self._persist_execution_log(
            db,
            student_id=request.student_id,
            session_id=session_id,
            request_type="plan",
            selected_agent=self.planning_agent.name,
            request_summary=request.goal or "Generate personalized placement roadmap",
            context_summary=context.summary_text(),
            toolbox=toolbox,
            decision=outcome.decision,
            rationale=outcome.rationale,
            response_summary=outcome.message,
            provider_used=outcome.provider_used,
            used_fallback=outcome.used_fallback,
            elapsed_ms=elapsed_ms,
        )

        return AgentOrchestrationResponse(
            student_id=request.student_id,
            session_id=session_id,
            request_type="plan",
            selected_agent=self.planning_agent.name,
            response_message=outcome.message,
            recommended_next_actions=[
                f"Start practicing priority topic: {outcome.payload.daily_tasks[0].topic}",
                "Request aptitude or programming practice questions in Learn mode",
            ],
            plan=outcome.payload,
            agent_activity=self._build_activity_trace(
                selected_agent=self.planning_agent.name,
                request_type="plan",
                context=context,
                toolbox=toolbox,
                decision=outcome.decision,
                rationale=outcome.rationale,
                provider_used=outcome.provider_used,
                used_fallback=outcome.used_fallback,
                fallback_reason=outcome.fallback_reason,
                elapsed_ms=elapsed_ms,
            ),
        )

    def run_learn(self, db: Session, request: AgentLearnRequest) -> AgentOrchestrationResponse:
        started = time.perf_counter()
        context = build_student_context(
            db,
            request.student_id,
            query_text=request.topic,
            focus_topic=request.topic,
        )
        toolbox = AgentToolbox(db=db, student_id=request.student_id)
        toolbox.get_student_profile()
        toolbox.get_topic_mastery()
        toolbox.retrieve_memories(topic=request.topic)

        outcome = self.learning_agent.execute(
            toolbox=toolbox,
            context=context,
            topic=request.topic,
            subject_area=request.subject_area,
            difficulty=request.difficulty,
            question_count=request.question_count,
            session_id=request.session_id,
            include_explanation=request.include_explanation,
            prefer_mcq=request.prefer_mcq,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        self._persist_execution_log(
            db,
            student_id=request.student_id,
            session_id=outcome.session_id,
            request_type="learn",
            selected_agent=self.learning_agent.name,
            request_summary=f"Learn topic={request.topic or 'adaptive'} count={request.question_count}",
            context_summary=context.summary_text(),
            toolbox=toolbox,
            decision=outcome.decision,
            rationale=outcome.rationale,
            response_summary=outcome.message,
            provider_used=outcome.provider_used,
            used_fallback=outcome.used_fallback,
            elapsed_ms=elapsed_ms,
        )

        return AgentOrchestrationResponse(
            student_id=request.student_id,
            session_id=outcome.session_id,
            request_type="learn",
            selected_agent=self.learning_agent.name,
            response_message=outcome.message,
            recommended_next_actions=[
                "Submit your answer to evaluate understanding and update topic mastery",
                "Use hints if needed before submitting",
            ]
            if outcome.payload.questions
            else [
                "Choose another topic or difficulty level",
                "Click Start New Session or configure an external LLM provider for fresh generation",
            ],
            learn=outcome.payload,
            agent_activity=self._build_activity_trace(
                selected_agent=self.learning_agent.name,
                request_type="learn",
                context=context,
                toolbox=toolbox,
                decision=outcome.decision,
                rationale=outcome.rationale,
                provider_used=outcome.provider_used,
                used_fallback=outcome.used_fallback,
                fallback_reason=outcome.fallback_reason,
                elapsed_ms=elapsed_ms,
            ),
        )

    def run_assess(self, db: Session, request: AgentAssessRequest) -> AgentOrchestrationResponse:
        started = time.perf_counter()
        context = build_student_context(db, request.student_id, focus_topic=request.topic)
        toolbox = AgentToolbox(db=db, student_id=request.student_id)
        toolbox.get_student_profile()
        toolbox.get_learning_history()

        outcome = self.assessment_agent.execute(
            toolbox=toolbox,
            context=context,
            student_answer=request.student_answer,
            question_id=request.question_id,
            session_id=request.session_id,
            topic=request.topic,
            subtopic=request.subtopic,
            question_text=request.question_text,
            correct_answer=request.correct_answer,
            response_time_seconds=request.response_time_seconds,
            hints_used=request.hints_used,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        self._persist_execution_log(
            db,
            student_id=request.student_id,
            session_id=outcome.session_id,
            request_type="assess",
            selected_agent=self.assessment_agent.name,
            request_summary=f"Assess question_id={request.question_id or 'latest'}",
            context_summary=context.summary_text(),
            toolbox=toolbox,
            decision=outcome.decision,
            rationale=outcome.rationale,
            response_summary=outcome.message,
            provider_used=outcome.provider_used,
            used_fallback=outcome.used_fallback,
            elapsed_ms=elapsed_ms,
        )

        return AgentOrchestrationResponse(
            student_id=request.student_id,
            session_id=outcome.session_id,
            request_type="assess",
            selected_agent=self.assessment_agent.name,
            response_message=outcome.message,
            recommended_next_actions=[
                outcome.payload.next_recommendation,
                "Run Adaptation Agent to recalibrate difficulty and teaching style",
            ],
            assess=outcome.payload,
            agent_activity=self._build_activity_trace(
                selected_agent=self.assessment_agent.name,
                request_type="assess",
                context=context,
                toolbox=toolbox,
                decision=outcome.decision,
                rationale=outcome.rationale,
                provider_used=outcome.provider_used,
                used_fallback=outcome.used_fallback,
                fallback_reason=None,
                elapsed_ms=elapsed_ms,
            ),
        )

    def run_adapt(self, db: Session, request: AgentAdaptRequest) -> AgentOrchestrationResponse:
        started = time.perf_counter()
        context = build_student_context(db, request.student_id, focus_topic=request.focus_topic)
        toolbox = AgentToolbox(db=db, student_id=request.student_id)
        toolbox.get_student_profile()
        toolbox.get_topic_mastery()
        toolbox.retrieve_memories(topic=request.focus_topic)
        toolbox.retrieve_feedback()

        target_session_id = request.session_id or (
            context.active_session.id if context.active_session else None
        )
        outcome = self.adaptation_agent.execute(
            toolbox=toolbox,
            context=context,
            session_id=target_session_id,
            focus_topic=request.focus_topic,
            requested_difficulty=request.requested_difficulty,
            apply_changes=request.apply_changes,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        self._persist_execution_log(
            db,
            student_id=request.student_id,
            session_id=target_session_id,
            request_type="adapt",
            selected_agent=self.adaptation_agent.name,
            request_summary=f"Adapt strategy (apply={request.apply_changes})",
            context_summary=context.summary_text(),
            toolbox=toolbox,
            decision=outcome.decision,
            rationale=outcome.rationale,
            response_summary=outcome.message,
            provider_used=outcome.provider_used,
            used_fallback=outcome.used_fallback,
            elapsed_ms=elapsed_ms,
        )

        return AgentOrchestrationResponse(
            student_id=request.student_id,
            session_id=target_session_id,
            request_type="adapt",
            selected_agent=self.adaptation_agent.name,
            response_message=outcome.message,
            recommended_next_actions=outcome.payload.recommendations,
            adapt=outcome.payload,
            agent_activity=self._build_activity_trace(
                selected_agent=self.adaptation_agent.name,
                request_type="adapt",
                context=context,
                toolbox=toolbox,
                decision=outcome.decision,
                rationale=outcome.rationale,
                provider_used=outcome.provider_used,
                used_fallback=outcome.used_fallback,
                fallback_reason=outcome.fallback_reason,
                elapsed_ms=elapsed_ms,
            ),
        )

    def _run_progress_summary(
        self, db: Session, request: AgentChatRequest
    ) -> AgentOrchestrationResponse:
        started = time.perf_counter()
        context = build_student_context(db, request.student_id)
        toolbox = AgentToolbox(db=db, student_id=request.student_id)
        toolbox.get_student_profile()
        toolbox.get_topic_mastery()
        toolbox.get_learning_history()
        toolbox.get_roadmap()

        total_attempts = len(context.recent_attempts)
        correct_attempts = sum(1 for a in context.recent_attempts if a.is_correct)
        avg_score = (
            round(sum(a.score for a in context.recent_attempts) / total_attempts, 1)
            if total_attempts > 0
            else 0.0
        )
        completed_rm = sum(1 for r in context.roadmap_items if r.status == "completed")
        weak = [f"{m.topic} ({m.mastery_score:.0f}%)" for m in context.weak_topics]
        strong = [f"{m.topic} ({m.mastery_score:.0f}%)" for m in context.strong_topics]

        summary_lines = [
            f"Learning Progress for {context.student.name} (Level: {context.student.current_level}, Style: {context.student.preferred_style}):",
            f"- Learning Sessions: {len(context.sessions)}",
            f"- Roadmap Milestones: {completed_rm}/{len(context.roadmap_items)} completed",
            f"- Question Attempts: {correct_attempts}/{total_attempts} correct (Average Score: {avg_score:.1f}%)"
            if total_attempts > 0
            else "- Question Attempts: No attempts recorded yet",
            f"- Weak Topics: {', '.join(weak) if weak else 'None detected'}",
            f"- Strong Topics: {', '.join(strong) if strong else 'None yet'}",
        ]
        response_message = "\n".join(summary_lines)
        session_id = request.session_id or (
            context.active_session.id if context.active_session else None
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        decision = f"Compiled real MySQL progress summary across {len(context.sessions)} session(s) and {total_attempts} attempt(s)."
        rationale = "Student requested a learning progress overview; read directly from MySQL student, roadmap, mastery, and attempt tables."

        self._persist_execution_log(
            db,
            student_id=request.student_id,
            session_id=session_id,
            request_type="chat",
            selected_agent="OrchestratorAgent",
            request_summary=request.message,
            context_summary=context.summary_text(),
            toolbox=toolbox,
            decision=decision,
            rationale=rationale,
            response_summary=response_message,
            provider_used="fallback",
            used_fallback=True,
            elapsed_ms=elapsed_ms,
        )

        return AgentOrchestrationResponse(
            student_id=request.student_id,
            session_id=session_id,
            request_type="chat",
            selected_agent="OrchestratorAgent",
            response_message=response_message,
            recommended_next_actions=[
                f"Practice weak topic: {context.weak_topics[0].topic}"
                if context.weak_topics
                else "Ask for practice questions on Time and Work or Python Loops",
                "Open Topic Mastery or Session 1 vs 5 to inspect detailed charts",
            ],
            agent_activity=self._build_activity_trace(
                selected_agent="OrchestratorAgent",
                request_type="chat",
                context=context,
                toolbox=toolbox,
                decision=decision,
                rationale=rationale,
                provider_used="fallback",
                used_fallback=True,
                fallback_reason="Progress report synthesized directly from persisted MySQL records",
                elapsed_ms=elapsed_ms,
            ),
        )

    def _run_explain_mistake(
        self, db: Session, request: AgentChatRequest
    ) -> AgentOrchestrationResponse:
        started = time.perf_counter()
        context = build_student_context(db, request.student_id)
        toolbox = AgentToolbox(db=db, student_id=request.student_id)
        toolbox.get_student_profile()
        toolbox.get_learning_history()

        target_session_id = request.session_id or (
            context.active_session.id if context.active_session else None
        )
        lowered_req = request.message.lower()
        explicit_mistake_review = any(
            phrase in lowered_req for phrase in ("incorrect", "wrong", "mistake")
        )

        # Check for an open generated question in the session when the student asks "Explain the answer"
        pending_q_query = db.query(GeneratedQuestion).filter(
            GeneratedQuestion.student_id == request.student_id,
            GeneratedQuestion.answered.is_(False),
        )
        if target_session_id is not None:
            pending_q_query = pending_q_query.filter(
                GeneratedQuestion.session_id == target_session_id
            )
        pending_q = pending_q_query.order_by(GeneratedQuestion.id.desc()).first()

        latest_generated_q = None
        if target_session_id is not None:
            latest_generated_q = (
                db.query(GeneratedQuestion)
                .filter(
                    GeneratedQuestion.student_id == request.student_id,
                    GeneratedQuestion.session_id == target_session_id,
                )
                .order_by(GeneratedQuestion.id.desc())
                .first()
            )

        incorrect_attempt = next(
            (a for a in context.recent_attempts if not a.is_correct),
            context.recent_attempts[0] if context.recent_attempts else None,
        )
        session_id = target_session_id or (
            incorrect_attempt.session_id if incorrect_attempt else None
        )

        if not explicit_mistake_review and (pending_q is not None or (latest_generated_q is not None and incorrect_attempt is None)):
            explained_q = pending_q or latest_generated_q
            assert explained_q is not None
            explained_q.answered = True
            db.commit()
            response_message = (
                f"Solution Breakdown for {explained_q.topic} (Question #{explained_q.id}):\n"
                f"Question: {explained_q.question_text}\n"
                f"Correct Answer: {explained_q.correct_answer}\n\n"
                f"Step-by-Step Explanation:\n{explained_q.explanation}"
            )
            decision = f"Explained solution for Question #{explained_q.id} ({explained_q.topic})."
            rationale = "Retrieved the stored question solution from MySQL in response to the student's follow-up explanation request."
        elif incorrect_attempt is None:
            response_message = (
                "No recent question or submitted attempt was found to explain yet. "
                "Ask for a practice question on any topic (e.g., 'Give me a Time and Work MCQ'), and I will walk through its solution with you!"
            )
            decision = "No prior question or attempt found for answer explanation."
            rationale = "Checked student attempts and generated questions in MySQL."
        else:
            matched_q = None
            if incorrect_attempt.generated_question_id is not None:
                matched_q = (
                    db.query(GeneratedQuestion)
                    .filter(
                        GeneratedQuestion.id == incorrect_attempt.generated_question_id,
                        GeneratedQuestion.student_id == request.student_id,
                    )
                    .first()
                )
            if matched_q is None:
                matched_q = (
                    db.query(GeneratedQuestion)
                    .filter(
                        GeneratedQuestion.student_id == request.student_id,
                        GeneratedQuestion.question_text == incorrect_attempt.question_text,
                    )
                    .order_by(GeneratedQuestion.id.desc())
                    .first()
                )
            expected = matched_q.correct_answer if matched_q else "See evaluation feedback"
            explanation = (
                matched_q.explanation
                if matched_q
                else (incorrect_attempt.evaluation_feedback or "Review the topic fundamentals.")
            )
            response_message = (
                f"Review of your {incorrect_attempt.topic} attempt:\n"
                f"Question: {incorrect_attempt.question_text}\n"
                f"Your Answer: {incorrect_attempt.student_answer or '(empty)'}\n"
                f"Expected Answer: {expected}\n\n"
                f"Why it was marked {'correct' if incorrect_attempt.is_correct else 'incorrect'}:\n"
                f"{explanation}"
            )
            decision = f"Explained attempt #{incorrect_attempt.id} on '{incorrect_attempt.topic}'."
            rationale = "Retrieved the student's persisted QuestionAttempt and matching GeneratedQuestion from MySQL without creating a duplicate attempt."

        elapsed_ms = int((time.perf_counter() - started) * 1000)

        self._persist_execution_log(
            db,
            student_id=request.student_id,
            session_id=session_id,
            request_type="chat",
            selected_agent="AssessmentAgent",
            request_summary=request.message,
            context_summary=context.summary_text(),
            toolbox=toolbox,
            decision=decision,
            rationale=rationale,
            response_summary=response_message,
            provider_used="fallback",
            used_fallback=True,
            elapsed_ms=elapsed_ms,
        )

        return AgentOrchestrationResponse(
            student_id=request.student_id,
            session_id=session_id,
            request_type="chat",
            selected_agent="AssessmentAgent",
            response_message=response_message,
            recommended_next_actions=[
                "Click 'Next Question' or type 'next' to try a similar problem",
                "Say 'Make the next question harder' or 'Make it easier' to adjust difficulty",
            ],
            agent_activity=self._build_activity_trace(
                selected_agent="AssessmentAgent",
                request_type="chat",
                context=context,
                toolbox=toolbox,
                decision=decision,
                rationale=rationale,
                provider_used="fallback",
                used_fallback=True,
                fallback_reason="Explanation retrieved from persisted question solution",
                elapsed_ms=elapsed_ms,
            ),
        )

    def _build_merged_history(
        self, db: Session, request: AgentChatRequest
    ) -> list[dict[str, str]]:
        """Merge student-isolated persisted execution turns with client conversation_history."""
        recent_logs = (
            db.query(AgentExecutionLog)
            .filter(AgentExecutionLog.student_id == request.student_id)
            .order_by(AgentExecutionLog.id.desc())
            .limit(6)
            .all()
        )
        persisted_history: list[dict[str, str]] = []
        for row in reversed(recent_logs):
            if row.request_summary.strip():
                persisted_history.append({"role": "user", "content": row.request_summary})
            if row.response_summary.strip():
                persisted_history.append({"role": "assistant", "content": row.response_summary})

        client_history = [
            {"role": item.role, "content": item.content}
            for item in request.conversation_history[-10:]
            if item.content.strip()
        ]
        # Combine persisted turns + any client turns not already at tail
        merged = list(persisted_history)
        persisted_contents = {(m["role"], m["content"][:120]) for m in persisted_history}
        for item in client_history:
            if (item["role"], item["content"][:120]) not in persisted_contents:
                merged.append(item)
        return merged[-12:]

    def _run_conversation(
        self,
        db: Session,
        request: AgentChatRequest,
        merged_history: list[dict[str, str]],
        *,
        inferred_topic: str | None = None,
        is_general_fallback_query: bool = False,
        agent_label: str = "ConversationAgent",
    ) -> AgentOrchestrationResponse:
        started = time.perf_counter()
        context = build_student_context(
            db,
            request.student_id,
            query_text=request.message,
            focus_topic=inferred_topic,
        )
        toolbox = AgentToolbox(db=db, student_id=request.student_id)
        toolbox.get_student_profile()
        toolbox.get_topic_mastery()
        if inferred_topic or context.relevant_memories:
            toolbox.retrieve_memories(topic=inferred_topic)

        session_id = request.session_id or (
            context.active_session.id if context.active_session else None
        )

        outcome = self.conversation_agent.respond(
            context=context,
            user_message=request.message,
            conversation_history=merged_history,
            inferred_topic=inferred_topic,
            is_general_fallback_query=is_general_fallback_query,
        )

        # Track active conversational topic focus on open session cleanly without spamming memories
        if (
            outcome.resolved_topic_hint
            and session_id is not None
            and context.active_session is not None
        ):
            session_service.update_learning_session(
                db,
                request.student_id,
                session_id,
                LearningSessionUpdate(focus_topic=outcome.resolved_topic_hint),
            )

        elapsed_ms = int((time.perf_counter() - started) * 1000)

        self._persist_execution_log(
            db,
            student_id=request.student_id,
            session_id=session_id,
            request_type="chat",
            selected_agent=agent_label,
            request_summary=request.message,
            context_summary=context.summary_text(),
            toolbox=toolbox,
            decision=outcome.decision,
            rationale=outcome.rationale,
            response_summary=outcome.message,
            provider_used=outcome.provider_used,
            used_fallback=outcome.used_fallback,
            elapsed_ms=elapsed_ms,
        )

        return AgentOrchestrationResponse(
            student_id=request.student_id,
            session_id=session_id,
            request_type="chat",
            selected_agent=agent_label,
            response_message=outcome.message,
            recommended_next_actions=outcome.recommended_next_actions,
            agent_activity=self._build_activity_trace(
                selected_agent=agent_label,
                request_type="chat",
                context=context,
                toolbox=toolbox,
                decision=outcome.decision,
                rationale=outcome.rationale,
                provider_used=outcome.provider_used,
                used_fallback=outcome.used_fallback,
                fallback_reason=outcome.fallback_reason,
                elapsed_ms=elapsed_ms,
            ),
        )

    def _run_clarification(
        self,
        db: Session,
        request: AgentChatRequest,
        merged_history: list[dict[str, str]] | None = None,
    ) -> AgentOrchestrationResponse:
        history = merged_history if merged_history is not None else self._build_merged_history(db, request)
        return self._run_conversation(
            db,
            request,
            history,
            inferred_topic=None,
            is_general_fallback_query=True,
            agent_label="OrchestratorAgent",
        )

    def run_chat(self, db: Session, request: AgentChatRequest) -> AgentOrchestrationResponse:
        merged_history = self._build_merged_history(db, request)
        normalized = normalize_natural_text(request.message)
        lowered = normalized.lower()
        inferred_topic = _infer_topic_from_text(normalized)
        inferred_subject = _infer_subject_from_text(normalized)
        history_topic = ConversationAgent._recent_topic_from_history(merged_history)

        intent = classify_chat_intent(
            request.message, has_question_id=request.question_id is not None
        )

        # Bare topic follow-up or "Explain it/that with an example" without requesting practice questions
        wants_practice_question = any(
            w in lowered
            for w in ("question", "quiz", "mcq", "multiple-choice", "multiple choice", "test me", "teach", "practice")
        )
        cs_topic_in_msg = ConversationAgent.detect_general_cs_topic(lowered)
        if (
            intent == "learn"
            and not wants_practice_question
            and not _NEXT_QUESTION_EXACT.fullmatch(request.message.strip())
            and (
                # Bare topic follow-up like "Time and Work." (1-4 words, not "Explain percentages.")
                (
                    inferred_topic is not None
                    and len(lowered.strip(" .!?").split()) <= 4
                    and not lowered.startswith("explain ")
                )
                # Conversational follow-ups ("Explain it/that", "Show an example") referencing previous topic
                or any(p in lowered for p in ("explain it", "explain that", "explain more", "show an example"))
                or ("example" in lowered and inferred_topic is None and history_topic is not None)
            )
        ):
            return self._run_conversation(
                db,
                request,
                merged_history,
                inferred_topic=inferred_topic or cs_topic_in_msg or history_topic,
                agent_label="ConversationAgent",
            )

        if intent == "chat":
            return self._run_conversation(
                db,
                request,
                merged_history,
                inferred_topic=inferred_topic or cs_topic_in_msg,
                agent_label="ConversationAgent",
            )

        if intent == "progress":
            return self._run_progress_summary(db, request)

        if intent == "explain_mistake":
            return self._run_explain_mistake(db, request)

        if intent == "clarify":
            return self._run_clarification(db, request, merged_history)

        if intent == "plan":
            res = self.run_plan(
                db,
                AgentPlanRequest(
                    student_id=request.student_id,
                    goal=request.message,
                    study_hours_per_day=request.study_hours_per_day,
                    timeline_days=request.timeline_days,
                ),
            )
            res.request_type = "chat"
            res.agent_activity.request_type = "chat"
            return res

        if intent == "assess":
            res = self.run_assess(
                db,
                AgentAssessRequest(
                    student_id=request.student_id,
                    question_id=request.question_id,
                    session_id=request.session_id,
                    student_answer=request.message,
                    response_time_seconds=request.response_time_seconds,
                    hints_used=request.hints_used,
                ),
            )
            res.request_type = "chat"
            res.agent_activity.request_type = "chat"
            return res

        if intent == "adapt":
            context_snapshot = build_student_context(db, request.student_id)
            effective_topic = (
                inferred_topic
                or history_topic
                or (context_snapshot.active_session.focus_topic if context_snapshot.active_session else None)
                or (context_snapshot.recent_attempts[0].topic if context_snapshot.recent_attempts else None)
            )
            requested_diff = _infer_difficulty_from_text(normalized)
            res = self.run_adapt(
                db,
                AgentAdaptRequest(
                    student_id=request.student_id,
                    session_id=request.session_id,
                    focus_topic=effective_topic,
                    requested_difficulty=requested_diff,
                    apply_changes=True,
                ),
            )
            # If user asked for next/easier/harder question ("Make the next question harder." or "Make it easier." with active context)
            wants_adapted_question = (
                any(w in lowered for w in ("next question", "another", "question"))
                or (
                    effective_topic is not None
                    and any(w in lowered for w in ("make it easier", "make it harder"))
                )
            )
            if wants_adapted_question and requested_diff is not None:
                learn_res = self.run_learn(
                    db,
                    AgentLearnRequest(
                        student_id=request.student_id,
                        topic=effective_topic,
                        subject_area=infer_subject_area_for_topic(effective_topic),
                        difficulty=requested_diff,
                        session_id=request.session_id or res.session_id,
                        question_count=1,
                        prefer_mcq=_wants_mcq(normalized),
                    ),
                )
                res.session_id = learn_res.session_id
                res.learn = learn_res.learn
                if learn_res.learn and learn_res.learn.questions:
                    res.response_message = f"{res.response_message}\n\n{learn_res.response_message}"
                elif learn_res.learn and learn_res.learn.bank_limitation_note:
                    res.response_message = f"{res.response_message}\n\n{learn_res.learn.bank_limitation_note}"

            res.request_type = "chat"
            res.agent_activity.request_type = "chat"
            return res

        resolved_learn_topic = inferred_topic or (history_topic if inferred_subject is None else None)
        resolved_learn_subject = inferred_subject or (
            infer_subject_area_for_topic(resolved_learn_topic) if resolved_learn_topic else None
        )
        res = self.run_learn(
            db,
            AgentLearnRequest(
                student_id=request.student_id,
                topic=resolved_learn_topic,
                subject_area=resolved_learn_subject,
                difficulty=_infer_difficulty_from_text(normalized),
                session_id=request.session_id,
                question_count=_infer_question_count(normalized),
                prefer_mcq=_wants_mcq(normalized),
            ),
        )
        # Include the rich educational explanation directly in chat response_message for concept/explain queries
        if (
            res.learn is not None
            and any(w in lowered for w in ("explain", "teach", "example", "formula", "concept"))
            and res.learn.explanation
        ):
            res.response_message = f"{res.learn.explanation}\n\n{res.response_message}"
        res.request_type = "chat"
        res.agent_activity.request_type = "chat"
        return res


def list_execution_logs(
    db: Session, student_id: int, limit: int = 30
) -> list[AgentExecutionLogRead]:
    """Return persisted agent execution logs isolated to student_id."""
    ensure_student_exists(db, student_id)
    rows = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.student_id == student_id)
        .order_by(AgentExecutionLog.id.desc())
        .limit(limit)
        .all()
    )
    return [
        AgentExecutionLogRead(
            id=row.id,
            student_id=row.student_id,
            session_id=row.session_id,
            request_type=row.request_type,
            selected_agent=row.selected_agent,
            request_summary=row.request_summary,
            retrieved_context_summary=row.retrieved_context_summary,
            tools_executed=[
                ToolExecutionSummary(**item) for item in (row.tools_executed or [])
            ],
            decision=row.decision,
            rationale=row.rationale,
            response_summary=row.response_summary,
            provider_used=row.provider_used,
            used_fallback=row.used_fallback,
            status=row.status,
            execution_time_ms=row.execution_time_ms,
            created_at=row.created_at,
        )
        for row in rows
    ]


def get_agent_history(db: Session, student_id: int) -> AgentHistoryResponse:
    """Return aggregated learning history, memories, feedback, active session, and pending questions."""
    ensure_student_exists(db, student_id)
    sessions = session_service.list_learning_sessions(db, student_id)
    attempts = attempt_service.list_question_attempts(db, student_id)[:30]
    memories = memory_service.list_memories(db, student_id)[:30]
    feedback_entries = feedback_service.list_feedback(db, student_id)[:20]
    recent_executions = list_execution_logs(db, student_id, limit=25)

    open_sessions = [s for s in sessions if s.ended_at is None]
    active_sess = open_sessions[-1] if open_sessions else None

    pending_query = db.query(GeneratedQuestion).filter(
        GeneratedQuestion.student_id == student_id,
        GeneratedQuestion.answered.is_(False),
    )
    if active_sess is not None:
        session_pending = (
            pending_query.filter(GeneratedQuestion.session_id == active_sess.id)
            .order_by(GeneratedQuestion.id.asc())
            .all()
        )
    else:
        session_pending = []
    if not session_pending and active_sess is None:
        session_pending = pending_query.order_by(GeneratedQuestion.id.asc()).limit(10).all()

    pending_public = [
        GeneratedQuestionPublic(
            question_id=q.id,
            session_id=q.session_id,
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
        for q in session_pending
    ]

    return AgentHistoryResponse(
        student_id=student_id,
        active_session=LearningSessionRead.model_validate(active_sess) if active_sess else None,
        pending_questions=pending_public,
        sessions=[LearningSessionRead.model_validate(item) for item in sessions],
        recent_attempts=[QuestionAttemptRead.model_validate(item) for item in attempts],
        memories=[AgentMemoryRead.model_validate(item) for item in memories],
        feedback_entries=[UserFeedbackRead.model_validate(item) for item in feedback_entries],
        recent_executions=recent_executions,
    )


def get_session_comparison(db: Session, student_id: int) -> SessionComparisonResponse:
    """Compare initial session vs Session 5 (or latest session) from real MySQL records."""
    student = student_service.get_student(db, student_id)
    sessions = session_service.list_learning_sessions(db, student_id)
    masteries = mastery_service.list_topic_masteries(db, student_id)
    attempts = attempt_service.list_question_attempts(db, student_id)[:30]
    feedback_entries = feedback_service.list_feedback(db, student_id)[:20]
    memories = memory_service.list_memories(db, student_id)[:30]
    logs = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.student_id == student_id)
        .order_by(AgentExecutionLog.id.asc())
        .all()
    )

    def _recommendations_for_session(session_id: int, include_unlinked_first: bool = False) -> list[str]:
        recs: list[str] = []
        for log in logs:
            if log.session_id == session_id or (include_unlinked_first and log.session_id is None):
                if log.decision and log.decision not in recs:
                    recs.append(log.decision)
        return recs[:5]

    initial_session_row = sessions[0] if sessions else None
    session_5_row = next((s for s in sessions if s.session_number == 5), None)
    later_session_row = (
        session_5_row
        if session_5_row is not None
        else (sessions[-1] if len(sessions) >= 2 else None)
    )

    initial_snapshot = (
        SessionSnapshot(
            session_id=initial_session_row.id,
            session_number=initial_session_row.session_number,
            focus_topic=initial_session_row.focus_topic,
            difficulty_level=initial_session_row.difficulty_level,
            teaching_strategy=initial_session_row.teaching_strategy,
            summary=initial_session_row.summary,
            started_at=initial_session_row.started_at,
            ended_at=initial_session_row.ended_at,
            recommendations=_recommendations_for_session(
                initial_session_row.id, include_unlinked_first=True
            ),
        )
        if initial_session_row is not None
        else None
    )

    later_snapshot = (
        SessionSnapshot(
            session_id=later_session_row.id,
            session_number=later_session_row.session_number,
            focus_topic=later_session_row.focus_topic,
            difficulty_level=later_session_row.difficulty_level,
            teaching_strategy=later_session_row.teaching_strategy,
            summary=later_session_row.summary,
            started_at=later_session_row.started_at,
            ended_at=later_session_row.ended_at,
            recommendations=_recommendations_for_session(later_session_row.id),
        )
        if later_session_row is not None
        else None
    )

    prioritized_topics = [m.topic for m in masteries if m.classification == "weak"]
    if not prioritized_topics and later_snapshot and later_snapshot.focus_topic:
        prioritized_topics = [later_snapshot.focus_topic]

    if initial_snapshot and later_snapshot:
        diff_changed = initial_snapshot.difficulty_level != later_snapshot.difficulty_level
        style_changed = initial_snapshot.teaching_strategy != later_snapshot.teaching_strategy
        note = (
            f"Comparing persisted Session #{initial_snapshot.session_number} vs Session #{later_snapshot.session_number}."
            if session_5_row is not None
            else f"Comparing persisted Session #{initial_snapshot.session_number} vs latest Session #{later_snapshot.session_number} (complete up to Session 5 to compare Session 1 vs Session 5)."
        )
    elif initial_snapshot:
        diff_changed = False
        style_changed = False
        note = (
            f"Only Session #{initial_snapshot.session_number} exists in MySQL so far. "
            "Start additional sessions and submit feedback to observe cross-session adaptation."
        )
    else:
        diff_changed = False
        style_changed = False
        note = "No learning sessions recorded yet for this student."

    return SessionComparisonResponse(
        student_id=student.id,
        student_name=student.name,
        initial_goal=student.learning_goal,
        target_role=student.target_role,
        current_level=student.current_level,
        preferred_style=student.preferred_style,
        total_sessions=len(sessions),
        has_session_5=session_5_row is not None,
        initial_session=initial_snapshot,
        later_session=later_snapshot,
        topic_masteries=[TopicMasteryRead.model_validate(item) for item in masteries],
        assessment_attempts=[QuestionAttemptRead.model_validate(item) for item in attempts],
        feedback_entries=[UserFeedbackRead.model_validate(item) for item in feedback_entries],
        retrieved_memories=[AgentMemoryRead.model_validate(item) for item in memories],
        changes=ComparisonChanges(
            difficulty_changed=diff_changed,
            initial_difficulty=initial_snapshot.difficulty_level if initial_snapshot else None,
            later_difficulty=later_snapshot.difficulty_level if later_snapshot else None,
            teaching_style_changed=style_changed,
            initial_teaching_style=initial_snapshot.teaching_strategy if initial_snapshot else None,
            later_teaching_style=later_snapshot.teaching_strategy if later_snapshot else None,
            prioritized_topics=prioritized_topics,
            comparison_note=note,
        ),
    )

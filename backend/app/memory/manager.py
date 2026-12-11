from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.learning import AgentMemory, LearningSession, QuestionAttempt, UserFeedback
from app.models.student import RoadmapItem, Student, TopicMastery
from app.schemas.memory import AgentMemoryCreate, AgentMemoryUpdate, MemoryType
from app.services import (
    attempt_service,
    feedback_service,
    mastery_service,
    memory_service,
    roadmap_service,
    session_service,
    student_service,
)


@dataclass
class StudentContext:
    """Aggregated student profile, progress, memories, and feedback for agent decisions."""

    student: Student
    roadmap_items: list[RoadmapItem]
    topic_masteries: list[TopicMastery]
    sessions: list[LearningSession]
    recent_attempts: list[QuestionAttempt]
    relevant_memories: list[AgentMemory]
    recent_feedback: list[UserFeedback]

    @property
    def weak_topics(self) -> list[TopicMastery]:
        return [item for item in self.topic_masteries if item.classification == "weak"]

    @property
    def strong_topics(self) -> list[TopicMastery]:
        return [item for item in self.topic_masteries if item.classification == "strong"]

    @property
    def active_session(self) -> LearningSession | None:
        open_sessions = [item for item in self.sessions if item.ended_at is None]
        return open_sessions[-1] if open_sessions else None

    @property
    def latest_session(self) -> LearningSession | None:
        return self.sessions[-1] if self.sessions else None

    def summary_text(self) -> str:
        return (
            f"Student={self.student.name} (level={self.student.current_level}, "
            f"style={self.student.preferred_style}); "
            f"roadmap={len(self.roadmap_items)} items; "
            f"masteries={len(self.topic_masteries)} "
            f"(weak={len(self.weak_topics)}, strong={len(self.strong_topics)}); "
            f"sessions={len(self.sessions)}; attempts={len(self.recent_attempts)}; "
            f"memories={len(self.relevant_memories)}; feedback={len(self.recent_feedback)}"
        )


def _score_memory_relevance(
    memory: AgentMemory,
    topic: str | None,
    query_tokens: set[str],
) -> float:
    score = memory.confidence
    if topic and memory.topic:
        if memory.topic.strip().lower() == topic.strip().lower():
            score += 3.0
        elif topic.strip().lower() in memory.topic.strip().lower():
            score += 1.5

    if memory.memory_type in {"adaptation_rule", "weakness", "preference"}:
        score += 1.0

    if query_tokens:
        haystack = f"{memory.topic or ''} {memory.content}".lower()
        overlap = sum(1 for token in query_tokens if token in haystack)
        score += min(overlap * 0.5, 2.5)

    return score


def retrieve_relevant_memories(
    db: Session,
    student_id: int,
    *,
    query_text: str | None = None,
    topic: str | None = None,
    limit: int = 12,
) -> list[AgentMemory]:
    """Retrieve concise student-specific memories ranked by topic and query relevance."""
    all_memories = memory_service.list_memories(db, student_id)
    if not all_memories:
        return []

    tokens = {
        word.strip(".,?!:;()[]{}\"'").lower()
        for word in (query_text or "").split()
        if len(word.strip(".,?!:;()[]{}\"'")) >= 3
    }
    ranked = sorted(
        all_memories,
        key=lambda mem: (_score_memory_relevance(mem, topic, tokens), mem.id),
        reverse=True,
    )
    return ranked[:limit]


def store_concise_memory(
    db: Session,
    student_id: int,
    *,
    memory_type: MemoryType,
    content: str,
    topic: str | None = None,
    session_id: int | None = None,
    confidence: float = 0.85,
) -> AgentMemory:
    """Persist a concise student memory while deduplicating matching (type, topic) entries."""
    cleaned_content = " ".join(content.strip().split())
    if len(cleaned_content) > 400:
        cleaned_content = cleaned_content[:397] + "..."

    cleaned_topic = topic.strip() if topic and topic.strip() else None
    existing_memories = memory_service.list_memories(
        db,
        student_id,
        memory_type=memory_type,
        topic=cleaned_topic,
    )

    for existing in existing_memories:
        if existing.topic == cleaned_topic and (
            existing.content.lower() == cleaned_content.lower()
            or memory_type in {"weakness", "strength", "preference", "adaptation_rule"}
        ):
            return memory_service.update_memory(
                db,
                student_id,
                existing.id,
                AgentMemoryUpdate(
                    session_id=session_id if session_id is not None else existing.session_id,
                    content=cleaned_content,
                    confidence=max(existing.confidence, confidence),
                ),
            )

    return memory_service.create_memory(
        db,
        student_id,
        AgentMemoryCreate(
            session_id=session_id,
            memory_type=memory_type,
            topic=cleaned_topic,
            content=cleaned_content,
            confidence=confidence,
        ),
    )


def build_student_context(
    db: Session,
    student_id: int,
    *,
    query_text: str | None = None,
    focus_topic: str | None = None,
) -> StudentContext:
    """Assemble full student-isolated context from MySQL for multi-agent reasoning."""
    student = student_service.get_student(db, student_id)
    roadmap_items = roadmap_service.list_roadmap_items(db, student_id)
    topic_masteries = mastery_service.list_topic_masteries(db, student_id)
    sessions = session_service.list_learning_sessions(db, student_id)
    recent_attempts = attempt_service.list_question_attempts(db, student_id)[:20]
    relevant_memories = retrieve_relevant_memories(
        db, student_id, query_text=query_text, topic=focus_topic, limit=12
    )
    recent_feedback = feedback_service.list_feedback(db, student_id)[:10]

    return StudentContext(
        student=student,
        roadmap_items=roadmap_items,
        topic_masteries=topic_masteries,
        sessions=sessions,
        recent_attempts=recent_attempts,
        relevant_memories=relevant_memories,
        recent_feedback=recent_feedback,
    )

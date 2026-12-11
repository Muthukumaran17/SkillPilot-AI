from sqlalchemy.orm import Session

from app.models.learning import AgentMemory
from app.schemas.memory import AgentMemoryCreate, AgentMemoryUpdate
from app.services.common import (
    commit_and_refresh,
    ensure_student_exists,
    ensure_student_session,
    get_student_owned_record,
)


def create_memory(
    db: Session, student_id: int, payload: AgentMemoryCreate
) -> AgentMemory:
    """Create a persistent memory record isolated to student_id."""
    ensure_student_exists(db, student_id)
    ensure_student_session(db, student_id, payload.session_id)

    memory = AgentMemory(student_id=student_id, **payload.model_dump())
    db.add(memory)
    return commit_and_refresh(db, memory, "Agent memory conflict")


def list_memories(
    db: Session,
    student_id: int,
    memory_type: str | None = None,
    topic: str | None = None,
    session_id: int | None = None,
) -> list[AgentMemory]:
    """List agent memories owned by student_id with optional filters."""
    ensure_student_exists(db, student_id)
    query = db.query(AgentMemory).filter(AgentMemory.student_id == student_id)
    if memory_type is not None:
        query = query.filter(AgentMemory.memory_type == memory_type)
    if topic is not None:
        query = query.filter(AgentMemory.topic == topic)
    if session_id is not None:
        query = query.filter(AgentMemory.session_id == session_id)
    return query.order_by(AgentMemory.created_at.desc(), AgentMemory.id.desc()).all()


def get_memory(db: Session, student_id: int, memory_id: int) -> AgentMemory:
    """Retrieve a single agent memory record owned by student_id."""
    return get_student_owned_record(
        db, AgentMemory, memory_id, student_id, "Agent memory"
    )


def update_memory(
    db: Session, student_id: int, memory_id: int, payload: AgentMemoryUpdate
) -> AgentMemory:
    """Update an agent memory record owned by student_id."""
    memory = get_student_owned_record(
        db, AgentMemory, memory_id, student_id, "Agent memory"
    )
    updates = payload.model_dump(exclude_unset=True)
    if "session_id" in updates:
        ensure_student_session(db, student_id, updates["session_id"])

    for field, value in updates.items():
        setattr(memory, field, value)
    return commit_and_refresh(db, memory, "Agent memory conflict")


def delete_memory(db: Session, student_id: int, memory_id: int) -> None:
    """Delete an agent memory record owned by student_id."""
    memory = get_student_owned_record(
        db, AgentMemory, memory_id, student_id, "Agent memory"
    )
    db.delete(memory)
    db.commit()

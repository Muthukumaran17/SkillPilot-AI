from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.memory import (
    AgentMemoryCreate,
    AgentMemoryRead,
    AgentMemoryUpdate,
    MemoryType,
)
from app.services import memory_service

router = APIRouter(prefix="/students/{student_id}/memories", tags=["Agent Memories"])


@router.post("", response_model=AgentMemoryRead, status_code=status.HTTP_201_CREATED)
def create_memory(
    student_id: int,
    payload: AgentMemoryCreate,
    db: Session = Depends(get_db),
) -> AgentMemoryRead:
    """Store a persistent cross-session memory for a student."""
    return memory_service.create_memory(db, student_id, payload)


@router.get("", response_model=list[AgentMemoryRead])
def list_memories(
    student_id: int,
    memory_type: MemoryType | None = Query(default=None),
    topic: str | None = Query(default=None),
    session_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> list[AgentMemoryRead]:
    """List agent memories owned by a student."""
    return memory_service.list_memories(
        db, student_id, memory_type=memory_type, topic=topic, session_id=session_id
    )


@router.get("/{memory_id}", response_model=AgentMemoryRead)
def get_memory(
    student_id: int,
    memory_id: int,
    db: Session = Depends(get_db),
) -> AgentMemoryRead:
    """Fetch a single student-owned agent memory."""
    return memory_service.get_memory(db, student_id, memory_id)


@router.patch("/{memory_id}", response_model=AgentMemoryRead)
def update_memory(
    student_id: int,
    memory_id: int,
    payload: AgentMemoryUpdate,
    db: Session = Depends(get_db),
) -> AgentMemoryRead:
    """Update a student-owned agent memory."""
    return memory_service.update_memory(db, student_id, memory_id, payload)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_memory(
    student_id: int,
    memory_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Delete a student-owned agent memory."""
    memory_service.delete_memory(db, student_id, memory_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.session import (
    LearningSessionCreate,
    LearningSessionRead,
    LearningSessionUpdate,
)
from app.services import session_service

router = APIRouter(prefix="/students/{student_id}/sessions", tags=["Learning Sessions"])


@router.post("", response_model=LearningSessionRead, status_code=status.HTTP_201_CREATED)
def create_learning_session(
    student_id: int,
    payload: LearningSessionCreate,
    db: Session = Depends(get_db),
) -> LearningSessionRead:
    """Start or record a learning session for a student."""
    return session_service.create_learning_session(db, student_id, payload)


@router.get("", response_model=list[LearningSessionRead])
def list_learning_sessions(
    student_id: int,
    db: Session = Depends(get_db),
) -> list[LearningSessionRead]:
    """List learning sessions owned by a student."""
    return session_service.list_learning_sessions(db, student_id)


@router.get("/{session_id}", response_model=LearningSessionRead)
def get_learning_session(
    student_id: int,
    session_id: int,
    db: Session = Depends(get_db),
) -> LearningSessionRead:
    """Fetch a single student-owned learning session."""
    return session_service.get_learning_session(db, student_id, session_id)


@router.patch("/{session_id}", response_model=LearningSessionRead)
def update_learning_session(
    student_id: int,
    session_id: int,
    payload: LearningSessionUpdate,
    db: Session = Depends(get_db),
) -> LearningSessionRead:
    """Update a student-owned learning session."""
    return session_service.update_learning_session(db, student_id, session_id, payload)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_learning_session(
    student_id: int,
    session_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Delete a student-owned learning session."""
    session_service.delete_learning_session(db, student_id, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

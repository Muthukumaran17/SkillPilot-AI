from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.feedback import (
    UserFeedbackCreate,
    UserFeedbackRead,
    UserFeedbackUpdate,
)
from app.services import feedback_service

router = APIRouter(prefix="/students/{student_id}/feedback", tags=["User Feedback"])


@router.post("", response_model=UserFeedbackRead, status_code=status.HTTP_201_CREATED)
def create_feedback(
    student_id: int,
    payload: UserFeedbackCreate,
    db: Session = Depends(get_db),
) -> UserFeedbackRead:
    """Submit student feedback for a learning session or overall experience."""
    return feedback_service.create_feedback(db, student_id, payload)


@router.get("", response_model=list[UserFeedbackRead])
def list_feedback(
    student_id: int,
    session_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> list[UserFeedbackRead]:
    """List feedback entries owned by a student."""
    return feedback_service.list_feedback(db, student_id, session_id=session_id)


@router.get("/{feedback_id}", response_model=UserFeedbackRead)
def get_feedback(
    student_id: int,
    feedback_id: int,
    db: Session = Depends(get_db),
) -> UserFeedbackRead:
    """Fetch a single student-owned feedback entry."""
    return feedback_service.get_feedback(db, student_id, feedback_id)


@router.patch("/{feedback_id}", response_model=UserFeedbackRead)
def update_feedback(
    student_id: int,
    feedback_id: int,
    payload: UserFeedbackUpdate,
    db: Session = Depends(get_db),
) -> UserFeedbackRead:
    """Update a student-owned feedback entry."""
    return feedback_service.update_feedback(db, student_id, feedback_id, payload)


@router.delete("/{feedback_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_feedback(
    student_id: int,
    feedback_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Delete a student-owned feedback entry."""
    feedback_service.delete_feedback(db, student_id, feedback_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

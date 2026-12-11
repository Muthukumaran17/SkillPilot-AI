from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.attempt import (
    QuestionAttemptCreate,
    QuestionAttemptRead,
    QuestionAttemptUpdate,
    QuestionCategory,
)
from app.services import attempt_service

router = APIRouter(prefix="/students/{student_id}/attempts", tags=["Question Attempts"])


@router.post("", response_model=QuestionAttemptRead, status_code=status.HTTP_201_CREATED)
def create_question_attempt(
    student_id: int,
    payload: QuestionAttemptCreate,
    db: Session = Depends(get_db),
) -> QuestionAttemptRead:
    """Record a student question attempt."""
    return attempt_service.create_question_attempt(db, student_id, payload)


@router.get("", response_model=list[QuestionAttemptRead])
def list_question_attempts(
    student_id: int,
    session_id: int | None = Query(default=None, ge=1),
    topic: str | None = Query(default=None),
    category: QuestionCategory | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[QuestionAttemptRead]:
    """List question attempts owned by a student."""
    return attempt_service.list_question_attempts(
        db, student_id, session_id=session_id, topic=topic, category=category
    )


@router.get("/{attempt_id}", response_model=QuestionAttemptRead)
def get_question_attempt(
    student_id: int,
    attempt_id: int,
    db: Session = Depends(get_db),
) -> QuestionAttemptRead:
    """Fetch a single student-owned question attempt."""
    return attempt_service.get_question_attempt(db, student_id, attempt_id)


@router.patch("/{attempt_id}", response_model=QuestionAttemptRead)
def update_question_attempt(
    student_id: int,
    attempt_id: int,
    payload: QuestionAttemptUpdate,
    db: Session = Depends(get_db),
) -> QuestionAttemptRead:
    """Update a student-owned question attempt."""
    return attempt_service.update_question_attempt(db, student_id, attempt_id, payload)


@router.delete("/{attempt_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question_attempt(
    student_id: int,
    attempt_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Delete a student-owned question attempt."""
    attempt_service.delete_question_attempt(db, student_id, attempt_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

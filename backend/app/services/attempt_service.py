from sqlalchemy.orm import Session

from app.models.learning import QuestionAttempt
from app.schemas.attempt import QuestionAttemptCreate, QuestionAttemptUpdate
from app.services.common import (
    commit_and_refresh,
    ensure_student_exists,
    ensure_student_session,
    get_student_owned_record,
)


def create_question_attempt(
    db: Session, student_id: int, payload: QuestionAttemptCreate
) -> QuestionAttempt:
    """Record a question attempt for student_id, enforcing session ownership."""
    ensure_student_exists(db, student_id)
    ensure_student_session(db, student_id, payload.session_id)

    attempt = QuestionAttempt(student_id=student_id, **payload.model_dump())
    db.add(attempt)
    return commit_and_refresh(db, attempt, "Question attempt conflict")


def list_question_attempts(
    db: Session,
    student_id: int,
    session_id: int | None = None,
    topic: str | None = None,
    category: str | None = None,
) -> list[QuestionAttempt]:
    """List question attempts owned by student_id with optional filters."""
    ensure_student_exists(db, student_id)
    query = db.query(QuestionAttempt).filter(QuestionAttempt.student_id == student_id)
    if session_id is not None:
        query = query.filter(QuestionAttempt.session_id == session_id)
    if topic is not None:
        query = query.filter(QuestionAttempt.topic == topic)
    if category is not None:
        query = query.filter(QuestionAttempt.category == category)
    return query.order_by(QuestionAttempt.created_at.desc(), QuestionAttempt.id.desc()).all()


def get_question_attempt(
    db: Session, student_id: int, attempt_id: int
) -> QuestionAttempt:
    """Retrieve a single question attempt owned by student_id."""
    return get_student_owned_record(
        db, QuestionAttempt, attempt_id, student_id, "Question attempt"
    )


def update_question_attempt(
    db: Session, student_id: int, attempt_id: int, payload: QuestionAttemptUpdate
) -> QuestionAttempt:
    """Update a question attempt owned by student_id."""
    attempt = get_student_owned_record(
        db, QuestionAttempt, attempt_id, student_id, "Question attempt"
    )
    updates = payload.model_dump(exclude_unset=True)
    if "session_id" in updates:
        ensure_student_session(db, student_id, updates["session_id"])

    for field, value in updates.items():
        setattr(attempt, field, value)
    return commit_and_refresh(db, attempt, "Question attempt conflict")


def delete_question_attempt(db: Session, student_id: int, attempt_id: int) -> None:
    """Delete a question attempt owned by student_id."""
    attempt = get_student_owned_record(
        db, QuestionAttempt, attempt_id, student_id, "Question attempt"
    )
    db.delete(attempt)
    db.commit()

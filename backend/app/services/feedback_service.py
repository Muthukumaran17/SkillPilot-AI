from sqlalchemy.orm import Session

from app.models.learning import UserFeedback
from app.schemas.feedback import UserFeedbackCreate, UserFeedbackUpdate
from app.services.common import (
    commit_and_refresh,
    ensure_student_exists,
    ensure_student_session,
    get_student_owned_record,
)


def create_feedback(
    db: Session, student_id: int, payload: UserFeedbackCreate
) -> UserFeedback:
    """Create a feedback entry isolated to student_id."""
    ensure_student_exists(db, student_id)
    ensure_student_session(db, student_id, payload.session_id)

    feedback = UserFeedback(student_id=student_id, **payload.model_dump())
    db.add(feedback)
    return commit_and_refresh(db, feedback, "User feedback conflict")


def list_feedback(
    db: Session,
    student_id: int,
    session_id: int | None = None,
) -> list[UserFeedback]:
    """List feedback entries owned by student_id."""
    ensure_student_exists(db, student_id)
    query = db.query(UserFeedback).filter(UserFeedback.student_id == student_id)
    if session_id is not None:
        query = query.filter(UserFeedback.session_id == session_id)
    return query.order_by(UserFeedback.created_at.desc(), UserFeedback.id.desc()).all()


def get_feedback(db: Session, student_id: int, feedback_id: int) -> UserFeedback:
    """Retrieve a single feedback entry owned by student_id."""
    return get_student_owned_record(
        db, UserFeedback, feedback_id, student_id, "User feedback"
    )


def update_feedback(
    db: Session, student_id: int, feedback_id: int, payload: UserFeedbackUpdate
) -> UserFeedback:
    """Update a feedback entry owned by student_id."""
    feedback = get_student_owned_record(
        db, UserFeedback, feedback_id, student_id, "User feedback"
    )
    updates = payload.model_dump(exclude_unset=True)
    if "session_id" in updates:
        ensure_student_session(db, student_id, updates["session_id"])

    for field, value in updates.items():
        setattr(feedback, field, value)
    return commit_and_refresh(db, feedback, "User feedback conflict")


def delete_feedback(db: Session, student_id: int, feedback_id: int) -> None:
    """Delete a feedback entry owned by student_id."""
    feedback = get_student_owned_record(
        db, UserFeedback, feedback_id, student_id, "User feedback"
    )
    db.delete(feedback)
    db.commit()

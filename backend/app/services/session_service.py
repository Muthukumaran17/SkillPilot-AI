from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.learning import LearningSession
from app.schemas.session import LearningSessionCreate, LearningSessionUpdate
from app.services.common import (
    commit_and_refresh,
    ensure_student_exists,
    get_student_owned_record,
)


def create_learning_session(
    db: Session, student_id: int, payload: LearningSessionCreate
) -> LearningSession:
    """Create a learning session for student_id, auto-incrementing session_number if omitted."""
    ensure_student_exists(db, student_id)
    data = payload.model_dump()
    if data.get("session_number") is None:
        max_num = (
            db.query(func.max(LearningSession.session_number))
            .filter(LearningSession.student_id == student_id)
            .scalar()
        )
        data["session_number"] = (max_num or 0) + 1

    session = LearningSession(student_id=student_id, **data)
    db.add(session)
    return commit_and_refresh(db, session, "Learning session conflict")


def list_learning_sessions(db: Session, student_id: int) -> list[LearningSession]:
    """List learning sessions owned by student_id ordered by session_number."""
    ensure_student_exists(db, student_id)
    return (
        db.query(LearningSession)
        .filter(LearningSession.student_id == student_id)
        .order_by(LearningSession.session_number.asc(), LearningSession.id.asc())
        .all()
    )


def get_learning_session(
    db: Session, student_id: int, session_id: int
) -> LearningSession:
    """Retrieve a single learning session owned by student_id."""
    return get_student_owned_record(
        db, LearningSession, session_id, student_id, "Learning session"
    )


def update_learning_session(
    db: Session, student_id: int, session_id: int, payload: LearningSessionUpdate
) -> LearningSession:
    """Update a learning session owned by student_id."""
    session = get_student_owned_record(
        db, LearningSession, session_id, student_id, "Learning session"
    )
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(session, field, value)
    return commit_and_refresh(db, session, "Learning session conflict")


def delete_learning_session(db: Session, student_id: int, session_id: int) -> None:
    """Delete a learning session owned by student_id."""
    session = get_student_owned_record(
        db, LearningSession, session_id, student_id, "Learning session"
    )
    db.delete(session)
    db.commit()

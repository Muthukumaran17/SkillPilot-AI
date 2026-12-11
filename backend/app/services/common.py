from typing import TypeVar

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.session import Base
from app.models.learning import LearningSession
from app.models.student import Student

ModelT = TypeVar("ModelT", bound=Base)


class ResourceNotFoundError(Exception):
    """Raised when a requested entity does not exist or is outside the student's scope."""


class ResourceConflictError(Exception):
    """Raised when an operation violates a uniqueness or state constraint."""


class DomainValidationError(Exception):
    """Raised when cross-field or cross-entity business validation fails."""


def commit_and_refresh(db: Session, instance: ModelT, conflict_message: str) -> ModelT:
    """Commit the current transaction and refresh instance, translating IntegrityError."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ResourceConflictError(conflict_message) from exc
    db.refresh(instance)
    return instance


def ensure_student_exists(db: Session, student_id: int) -> Student:
    """Fetch a student by ID or raise ResourceNotFoundError."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if student is None:
        raise ResourceNotFoundError(f"Student {student_id} not found")
    return student


def ensure_student_session(
    db: Session, student_id: int, session_id: int | None
) -> LearningSession | None:
    """Verify an optional session_id exists and belongs to student_id."""
    if session_id is None:
        return None
    session = (
        db.query(LearningSession)
        .filter(LearningSession.id == session_id, LearningSession.student_id == student_id)
        .first()
    )
    if session is None:
        raise ResourceNotFoundError(
            f"Learning session {session_id} not found for student {student_id}"
        )
    return session


def get_student_owned_record(
    db: Session,
    model: type[ModelT],
    record_id: int,
    student_id: int,
    label: str,
) -> ModelT:
    """Fetch a student-scoped record, enforcing student data isolation."""
    ensure_student_exists(db, student_id)
    record = (
        db.query(model)
        .filter(model.id == record_id, model.student_id == student_id)
        .first()
    )
    if record is None:
        raise ResourceNotFoundError(f"{label} {record_id} not found for student {student_id}")
    return record

from sqlalchemy.orm import Session

from app.models.student import Student
from app.schemas.student import StudentCreate, StudentUpdate
from app.services.common import (
    ResourceConflictError,
    commit_and_refresh,
    ensure_student_exists,
)


def create_student(db: Session, payload: StudentCreate) -> Student:
    """Create a new student profile after enforcing unique email."""
    existing = db.query(Student).filter(Student.email == payload.email).first()
    if existing is not None:
        raise ResourceConflictError(f"Student with email '{payload.email}' already exists")

    student = Student(**payload.model_dump())
    db.add(student)
    return commit_and_refresh(db, student, f"Student with email '{payload.email}' already exists")


def list_students(db: Session, skip: int = 0, limit: int = 50) -> list[Student]:
    """List students ordered by creation order."""
    return db.query(Student).order_by(Student.id.asc()).offset(skip).limit(limit).all()


def get_student(db: Session, student_id: int) -> Student:
    """Retrieve a single student by ID."""
    return ensure_student_exists(db, student_id)


def update_student(db: Session, student_id: int, payload: StudentUpdate) -> Student:
    """Partially update a student profile."""
    student = ensure_student_exists(db, student_id)
    updates = payload.model_dump(exclude_unset=True)

    if "email" in updates and updates["email"] != student.email:
        duplicate = db.query(Student).filter(Student.email == updates["email"]).first()
        if duplicate is not None:
            raise ResourceConflictError(
                f"Student with email '{updates['email']}' already exists"
            )

    for field, value in updates.items():
        setattr(student, field, value)

    return commit_and_refresh(db, student, "Student update conflicts with existing email")


def delete_student(db: Session, student_id: int) -> None:
    """Delete a student profile and cascade its isolated records."""
    student = ensure_student_exists(db, student_id)
    db.delete(student)
    db.commit()

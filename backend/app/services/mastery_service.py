from sqlalchemy.orm import Session

from app.models.student import TopicMastery
from app.schemas.mastery import TopicMasteryCreate, TopicMasteryUpdate
from app.services.common import (
    DomainValidationError,
    ResourceConflictError,
    commit_and_refresh,
    ensure_student_exists,
    get_student_owned_record,
)


def create_topic_mastery(
    db: Session, student_id: int, payload: TopicMasteryCreate
) -> TopicMastery:
    """Create a topic mastery record for student_id, enforcing unique (student_id, topic)."""
    ensure_student_exists(db, student_id)
    existing = (
        db.query(TopicMastery)
        .filter(TopicMastery.student_id == student_id, TopicMastery.topic == payload.topic)
        .first()
    )
    if existing is not None:
        raise ResourceConflictError(
            f"Topic mastery for '{payload.topic}' already exists for student {student_id}"
        )

    mastery = TopicMastery(student_id=student_id, **payload.model_dump())
    db.add(mastery)
    return commit_and_refresh(
        db,
        mastery,
        f"Topic mastery for '{payload.topic}' already exists for student {student_id}",
    )


def list_topic_masteries(
    db: Session,
    student_id: int,
    classification: str | None = None,
    category: str | None = None,
) -> list[TopicMastery]:
    """List topic masteries owned by student_id with optional filters."""
    ensure_student_exists(db, student_id)
    query = db.query(TopicMastery).filter(TopicMastery.student_id == student_id)
    if classification is not None:
        query = query.filter(TopicMastery.classification == classification)
    if category is not None:
        query = query.filter(TopicMastery.category == category)
    return query.order_by(TopicMastery.mastery_score.asc(), TopicMastery.id.asc()).all()


def get_topic_mastery(db: Session, student_id: int, mastery_id: int) -> TopicMastery:
    """Retrieve a single topic mastery record owned by student_id."""
    return get_student_owned_record(db, TopicMastery, mastery_id, student_id, "Topic mastery")


def update_topic_mastery(
    db: Session, student_id: int, mastery_id: int, payload: TopicMasteryUpdate
) -> TopicMastery:
    """Update a topic mastery record owned by student_id."""
    mastery = get_student_owned_record(
        db, TopicMastery, mastery_id, student_id, "Topic mastery"
    )
    updates = payload.model_dump(exclude_unset=True)

    if "topic" in updates and updates["topic"] != mastery.topic:
        duplicate = (
            db.query(TopicMastery)
            .filter(
                TopicMastery.student_id == student_id,
                TopicMastery.topic == updates["topic"],
            )
            .first()
        )
        if duplicate is not None:
            raise ResourceConflictError(
                f"Topic mastery for '{updates['topic']}' already exists for student {student_id}"
            )

    new_attempts = updates.get("attempts_count", mastery.attempts_count)
    new_correct = updates.get("correct_count", mastery.correct_count)
    if new_correct > new_attempts:
        raise DomainValidationError("correct_count cannot exceed attempts_count")

    for field, value in updates.items():
        setattr(mastery, field, value)

    return commit_and_refresh(db, mastery, "Topic mastery conflicts with existing topic")


def delete_topic_mastery(db: Session, student_id: int, mastery_id: int) -> None:
    """Delete a topic mastery record owned by student_id."""
    mastery = get_student_owned_record(
        db, TopicMastery, mastery_id, student_id, "Topic mastery"
    )
    db.delete(mastery)
    db.commit()

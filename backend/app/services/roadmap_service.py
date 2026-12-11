from sqlalchemy.orm import Session

from app.models.student import RoadmapItem
from app.schemas.roadmap import RoadmapItemCreate, RoadmapItemUpdate
from app.services.common import (
    commit_and_refresh,
    ensure_student_exists,
    get_student_owned_record,
)


def create_roadmap_item(
    db: Session, student_id: int, payload: RoadmapItemCreate
) -> RoadmapItem:
    """Create a roadmap milestone isolated to student_id."""
    ensure_student_exists(db, student_id)
    item = RoadmapItem(student_id=student_id, **payload.model_dump())
    db.add(item)
    return commit_and_refresh(db, item, "Roadmap item conflict")


def list_roadmap_items(
    db: Session,
    student_id: int,
    status_filter: str | None = None,
    category: str | None = None,
) -> list[RoadmapItem]:
    """List roadmap items owned by student_id with optional filters."""
    ensure_student_exists(db, student_id)
    query = db.query(RoadmapItem).filter(RoadmapItem.student_id == student_id)
    if status_filter is not None:
        query = query.filter(RoadmapItem.status == status_filter)
    if category is not None:
        query = query.filter(RoadmapItem.category == category)
    return query.order_by(RoadmapItem.priority.asc(), RoadmapItem.id.asc()).all()


def get_roadmap_item(db: Session, student_id: int, item_id: int) -> RoadmapItem:
    """Retrieve a single roadmap item owned by student_id."""
    return get_student_owned_record(db, RoadmapItem, item_id, student_id, "Roadmap item")


def update_roadmap_item(
    db: Session, student_id: int, item_id: int, payload: RoadmapItemUpdate
) -> RoadmapItem:
    """Update a roadmap item owned by student_id."""
    item = get_student_owned_record(db, RoadmapItem, item_id, student_id, "Roadmap item")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    return commit_and_refresh(db, item, "Roadmap item conflict")


def delete_roadmap_item(db: Session, student_id: int, item_id: int) -> None:
    """Delete a roadmap item owned by student_id."""
    item = get_student_owned_record(db, RoadmapItem, item_id, student_id, "Roadmap item")
    db.delete(item)
    db.commit()

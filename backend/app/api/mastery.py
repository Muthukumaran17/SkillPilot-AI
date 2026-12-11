from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.mastery import (
    MasteryCategory,
    MasteryClassification,
    TopicMasteryCreate,
    TopicMasteryRead,
    TopicMasteryUpdate,
)
from app.services import mastery_service

router = APIRouter(prefix="/students/{student_id}/mastery", tags=["Topic Mastery"])


@router.post("", response_model=TopicMasteryRead, status_code=status.HTTP_201_CREATED)
def create_topic_mastery(
    student_id: int,
    payload: TopicMasteryCreate,
    db: Session = Depends(get_db),
) -> TopicMasteryRead:
    """Create a topic mastery entry for a student."""
    return mastery_service.create_topic_mastery(db, student_id, payload)


@router.get("", response_model=list[TopicMasteryRead])
def list_topic_masteries(
    student_id: int,
    classification: MasteryClassification | None = Query(default=None),
    category: MasteryCategory | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[TopicMasteryRead]:
    """List topic masteries owned by a student."""
    return mastery_service.list_topic_masteries(
        db, student_id, classification=classification, category=category
    )


@router.get("/{mastery_id}", response_model=TopicMasteryRead)
def get_topic_mastery(
    student_id: int,
    mastery_id: int,
    db: Session = Depends(get_db),
) -> TopicMasteryRead:
    """Fetch a single student-owned topic mastery record."""
    return mastery_service.get_topic_mastery(db, student_id, mastery_id)


@router.patch("/{mastery_id}", response_model=TopicMasteryRead)
def update_topic_mastery(
    student_id: int,
    mastery_id: int,
    payload: TopicMasteryUpdate,
    db: Session = Depends(get_db),
) -> TopicMasteryRead:
    """Update a student-owned topic mastery record."""
    return mastery_service.update_topic_mastery(db, student_id, mastery_id, payload)


@router.delete("/{mastery_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_topic_mastery(
    student_id: int,
    mastery_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Delete a student-owned topic mastery record."""
    mastery_service.delete_topic_mastery(db, student_id, mastery_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

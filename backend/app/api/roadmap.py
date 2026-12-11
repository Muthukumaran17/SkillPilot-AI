from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.roadmap import (
    RoadmapCategory,
    RoadmapItemCreate,
    RoadmapItemRead,
    RoadmapItemUpdate,
    RoadmapStatus,
)
from app.services import roadmap_service

router = APIRouter(prefix="/students/{student_id}/roadmap", tags=["Roadmap"])


@router.post("", response_model=RoadmapItemRead, status_code=status.HTTP_201_CREATED)
def create_roadmap_item(
    student_id: int,
    payload: RoadmapItemCreate,
    db: Session = Depends(get_db),
) -> RoadmapItemRead:
    """Create a roadmap item for a student."""
    return roadmap_service.create_roadmap_item(db, student_id, payload)


@router.get("", response_model=list[RoadmapItemRead])
def list_roadmap_items(
    student_id: int,
    status_filter: RoadmapStatus | None = Query(default=None, alias="status"),
    category: RoadmapCategory | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[RoadmapItemRead]:
    """List roadmap items owned by a student."""
    return roadmap_service.list_roadmap_items(
        db, student_id, status_filter=status_filter, category=category
    )


@router.get("/{item_id}", response_model=RoadmapItemRead)
def get_roadmap_item(
    student_id: int,
    item_id: int,
    db: Session = Depends(get_db),
) -> RoadmapItemRead:
    """Fetch a single student-owned roadmap item."""
    return roadmap_service.get_roadmap_item(db, student_id, item_id)


@router.patch("/{item_id}", response_model=RoadmapItemRead)
def update_roadmap_item(
    student_id: int,
    item_id: int,
    payload: RoadmapItemUpdate,
    db: Session = Depends(get_db),
) -> RoadmapItemRead:
    """Update a student-owned roadmap item."""
    return roadmap_service.update_roadmap_item(db, student_id, item_id, payload)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_roadmap_item(
    student_id: int,
    item_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Delete a student-owned roadmap item."""
    roadmap_service.delete_roadmap_item(db, student_id, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

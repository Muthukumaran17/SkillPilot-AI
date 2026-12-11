from datetime import datetime
from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Student(Base):
    """Student profile, placement goals, and adaptive learning preferences."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    target_role: Mapped[str | None] = mapped_column(String(120), nullable=True)
    target_companies: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    learning_goal: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_level: Mapped[str] = mapped_column(String(32), default="beginner", nullable=False)
    preferred_style: Mapped[str] = mapped_column(String(64), default="balanced", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    sessions = relationship(
        "LearningSession", back_populates="student", cascade="all, delete-orphan"
    )
    roadmap_items = relationship(
        "RoadmapItem", back_populates="student", cascade="all, delete-orphan"
    )
    topic_masteries = relationship(
        "TopicMastery", back_populates="student", cascade="all, delete-orphan"
    )
    memories = relationship(
        "AgentMemory", back_populates="student", cascade="all, delete-orphan"
    )
    feedback_entries = relationship(
        "UserFeedback", back_populates="student", cascade="all, delete-orphan"
    )


class RoadmapItem(Base):
    """Personalized placement preparation roadmap milestone per student."""

    __tablename__ = "roadmap_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    mastery_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    student = relationship("Student", back_populates="roadmap_items")


class TopicMastery(Base):
    """Aggregated topic performance classifying weak, developing, and strong areas."""

    __tablename__ = "topic_masteries"
    __table_args__ = (UniqueConstraint("student_id", "topic", name="uq_student_topic"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_area: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mastery_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    classification: Mapped[str] = mapped_column(String(32), default="developing", nullable=False)
    last_practiced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    student = relationship("Student", back_populates="topic_masteries")

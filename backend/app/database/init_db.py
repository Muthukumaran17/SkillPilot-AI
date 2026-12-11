import logging

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

import app.models  # noqa: F401  # Ensure all ORM models are registered on Base.metadata
from app.database.session import (
    Base,
    DatabaseConnectionError,
    check_database_health,
    engine,
    format_database_error,
    get_existing_tables,
)

logger = logging.getLogger(__name__)


def _ensure_additive_columns() -> None:
    """Safely apply non-destructive additive column migrations if upgrading an existing DB."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "question_attempts" in tables:
        columns = {col["name"] for col in inspector.get_columns("question_attempts")}
        if "generated_question_id" not in columns:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "ALTER TABLE question_attempts "
                        "ADD COLUMN generated_question_id INT NULL, "
                        "ADD INDEX ix_question_attempts_generated_question_id (generated_question_id), "
                        "ADD CONSTRAINT fk_question_attempts_generated_question "
                        "FOREIGN KEY (generated_question_id) "
                        "REFERENCES generated_questions(id) ON DELETE SET NULL"
                    )
                )
            logger.info("Applied additive migration: question_attempts.generated_question_id")
        additions = []
        if "subtopic" not in columns:
            additions.append("ADD COLUMN subtopic VARCHAR(120) NULL")
        if "response_time_seconds" not in columns:
            additions.append("ADD COLUMN response_time_seconds FLOAT NULL")
        if "hints_used" not in columns:
            additions.append("ADD COLUMN hints_used INT NOT NULL DEFAULT 0")
        if additions:
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE question_attempts {', '.join(additions)}"))
            logger.info("Applied additive question_attempts columns: %s", additions)

    if "topic_masteries" in tables:
        m_cols = {col["name"] for col in inspector.get_columns("topic_masteries")}
        if "subject_area" not in m_cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE topic_masteries ADD COLUMN subject_area VARCHAR(64) NULL"))
            logger.info("Applied additive migration: topic_masteries.subject_area")


def create_tables() -> list[str]:
    """Verify MySQL connectivity and create all registered ORM tables if missing."""
    db_ok, db_error = check_database_health()
    if not db_ok:
        raise DatabaseConnectionError(db_error or "Unable to connect to MySQL database.")

    try:
        Base.metadata.create_all(bind=engine)
        _ensure_additive_columns()
        tables = get_existing_tables()
        logger.info("Verified MySQL schema (%d tables): %s", len(tables), ", ".join(tables))
        return tables
    except SQLAlchemyError as exc:
        raise DatabaseConnectionError(format_database_error(exc)) from exc


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    created = create_tables()
    print("Tables in skillpilot_db:", created)

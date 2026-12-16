"""Database setup and Agent 06 employee task model."""


from datetime import datetime, timezone
from sqlalchemy import ForeignKey


from sqlalchemy import (
    create_engine,
    String,
    Text,
    DateTime,
    JSON,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    sessionmaker,
)

from app.config.settings import get_settings


from app.models.base import Base


class EmployeeTask(Base):
    __tablename__ = "employee_action_tasks"

    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    parent_task_id: Mapped[str] = mapped_column(String(64), nullable=False)
    meeting_action_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("meeting_action_items.id"),
        unique=True,
        nullable=True
    )
    agent_id: Mapped[str] = mapped_column(String(50), default="agent_06")
    task_type: Mapped[str] = mapped_column(
        String(50), default="employee_action_item"
    )

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    employee_name: Mapped[str | None] = mapped_column(String(255))
    employee_email: Mapped[str | None] = mapped_column(String(255))
    deadline: Mapped[str | None] = mapped_column(String(100))
    meeting_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    normalized_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    evidence: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[str | None] = mapped_column(String(20))

    employee_status: Mapped[str] = mapped_column(
        String(30), default="Unread"
    )
    employee_comment: Mapped[str | None] = mapped_column(Text)
    employee_history: Mapped[list] = mapped_column(JSON, default=list)

    task_url: Mapped[str | None] = mapped_column(String(1000))
    notification_status: Mapped[str] = mapped_column(
        String(40), default="not_sent"
    )
    notification_message: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


DATABASE_URL = get_settings().database.database_url

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def init_db() -> None:
    """Create database tables."""
    from app.models import meeting

    Base.metadata.create_all(bind=engine)


def get_db_session():
    """Create a database session."""
    return SessionLocal()

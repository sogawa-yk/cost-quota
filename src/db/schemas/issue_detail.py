"""SQLAlchemy model for cq_issue_details table."""

from __future__ import annotations

from sqlalchemy import Column, ForeignKey, VARCHAR
from sqlalchemy.types import JSON

from src.db.schemas.base import Base, TimestampMixin


class IssueDetailORM(TimestampMixin, Base):
    """ORM representation of an issue detail row (JSON payload)."""

    __tablename__ = "cq_issue_details"

    detail_id = Column(VARCHAR(64), primary_key=True)
    issue_id = Column(
        VARCHAR(64),
        ForeignKey("cq_issue_headers.issue_id"),
        unique=True,
        nullable=False,
    )
    detail_json = Column(JSON, nullable=False)

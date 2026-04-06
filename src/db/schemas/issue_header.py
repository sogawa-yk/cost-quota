"""SQLAlchemy model for cq_issue_headers table."""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    VARCHAR,
    Date,
)

from src.db.schemas.base import Base, TimestampMixin


class IssueHeaderORM(TimestampMixin, Base):
    """ORM representation of an issue header row."""

    __tablename__ = "cq_issue_headers"

    issue_id = Column(VARCHAR(64), primary_key=True)
    evaluation_run_id = Column(
        VARCHAR(64),
        ForeignKey("cq_evaluation_runs.evaluation_run_id"),
        nullable=False,
    )
    tenant_id = Column(VARCHAR(255), nullable=False)
    period_from = Column(Date, nullable=False)
    period_to = Column(Date, nullable=False)
    issue_type = Column(VARCHAR(30), nullable=False)
    priority = Column(VARCHAR(10), nullable=False)
    priority_score = Column(Integer, nullable=False)
    severity = Column(VARCHAR(10), nullable=False)
    status = Column(VARCHAR(20), nullable=False, server_default="open")
    requires_notification = Column(Boolean, nullable=False, server_default="0")

    __table_args__ = (
        Index("ix_issue_headers_tenant_period", "tenant_id", "period_from", "period_to"),
        Index("ix_issue_headers_priority_score", "priority_score"),
    )

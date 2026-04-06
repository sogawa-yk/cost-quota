"""SQLAlchemy model for cq_issue_resources table."""

from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Numeric, VARCHAR, func

from src.db.schemas.base import Base


class IssueResourceORM(Base):
    """ORM representation of an issue-to-resource link."""

    __tablename__ = "cq_issue_resources"

    issue_resource_id = Column(VARCHAR(64), primary_key=True)
    issue_id = Column(
        VARCHAR(64),
        ForeignKey("cq_issue_headers.issue_id"),
        nullable=False,
    )
    resource_id = Column(VARCHAR(255), nullable=False)
    resource_type = Column(VARCHAR(100), nullable=False)
    evidence_type = Column(VARCHAR(50), nullable=True)
    score_contribution = Column(Numeric(8, 2), nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

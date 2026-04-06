"""SQLAlchemy model for cq_issue_owners table."""

from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Numeric, VARCHAR, func

from src.db.schemas.base import Base


class IssueOwnerORM(Base):
    """ORM representation of an issue owner candidate."""

    __tablename__ = "cq_issue_owners"

    issue_owner_id = Column(VARCHAR(64), primary_key=True)
    issue_id = Column(
        VARCHAR(64),
        ForeignKey("cq_issue_headers.issue_id"),
        nullable=False,
    )
    owner_candidate = Column(VARCHAR(255), nullable=False)
    source_type = Column(VARCHAR(50), nullable=False)
    confidence_score = Column(Numeric(5, 2), nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

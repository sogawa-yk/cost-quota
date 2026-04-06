"""SQLAlchemy model for cq_evaluation_runs table."""

from __future__ import annotations

from sqlalchemy import Column, DateTime, VARCHAR
from sqlalchemy.types import JSON

from src.db.schemas.base import Base, TimestampMixin


class EvaluationRunORM(TimestampMixin, Base):
    """ORM representation of an evaluation run."""

    __tablename__ = "cq_evaluation_runs"

    evaluation_run_id = Column(VARCHAR(64), primary_key=True)
    tenant_id = Column(VARCHAR(255), nullable=False)
    inventory_snapshot_ref = Column(VARCHAR(255), nullable=True)
    focus_json = Column(JSON, nullable=True)
    status = Column(VARCHAR(20), nullable=False, server_default="submitted")
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    error_code = Column(VARCHAR(50), nullable=True)
    error_message = Column(VARCHAR(1000), nullable=True)
    completeness_json = Column(JSON, nullable=True)

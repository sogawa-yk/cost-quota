"""SQLAlchemy model for cq_cost_snapshots table."""

from __future__ import annotations

from sqlalchemy import Column, Date, String, VARCHAR

from src.db.schemas.base import Base, TimestampMixin


class CostSnapshotORM(TimestampMixin, Base):
    """ORM representation of a cost snapshot."""

    __tablename__ = "cq_cost_snapshots"

    cost_snapshot_id = Column(VARCHAR(64), primary_key=True)
    tenant_id = Column(VARCHAR(255), nullable=False)
    period_from = Column(Date, nullable=False)
    period_to = Column(Date, nullable=False)
    granularity = Column(VARCHAR(20), nullable=False)

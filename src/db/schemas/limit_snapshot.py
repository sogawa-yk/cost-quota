"""SQLAlchemy model for cq_limit_snapshots table."""

from __future__ import annotations

from sqlalchemy import Column, Date, VARCHAR

from src.db.schemas.base import Base, TimestampMixin


class LimitSnapshotORM(TimestampMixin, Base):
    """ORM representation of a limit snapshot."""

    __tablename__ = "cq_limit_snapshots"

    limit_snapshot_id = Column(VARCHAR(64), primary_key=True)
    tenant_id = Column(VARCHAR(255), nullable=False)
    period_from = Column(Date, nullable=False)
    period_to = Column(Date, nullable=False)

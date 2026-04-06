"""SQLAlchemy model for cq_cost_metrics table."""

from __future__ import annotations

from sqlalchemy import Column, ForeignKey, Index, Numeric, String, VARCHAR

from src.db.schemas.base import Base, TimestampMixin


class CostMetricORM(TimestampMixin, Base):
    """ORM representation of a cost metric row."""

    __tablename__ = "cq_cost_metrics"

    metric_id = Column(VARCHAR(64), primary_key=True)
    cost_snapshot_id = Column(
        VARCHAR(64),
        ForeignKey("cq_cost_snapshots.cost_snapshot_id"),
        nullable=False,
    )
    dimension_type = Column(VARCHAR(30), nullable=False)
    dimension_value = Column(VARCHAR(255), nullable=False)
    cost_amount = Column(Numeric(18, 4), nullable=False)
    currency_code = Column(VARCHAR(3), nullable=False, server_default="USD")
    previous_cost_amount = Column(Numeric(18, 4), nullable=True)
    delta_amount = Column(Numeric(18, 4), nullable=True)
    delta_ratio = Column(Numeric(8, 4), nullable=True)
    trend_direction = Column(VARCHAR(20), nullable=True)

    __table_args__ = (
        Index("ix_cost_metrics_snapshot_dim", "cost_snapshot_id", "dimension_type"),
    )

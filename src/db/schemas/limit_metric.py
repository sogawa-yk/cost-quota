"""SQLAlchemy model for cq_limit_metrics table."""

from __future__ import annotations

from sqlalchemy import Column, ForeignKey, Index, Numeric, VARCHAR

from src.db.schemas.base import Base, TimestampMixin


class LimitMetricORM(TimestampMixin, Base):
    """ORM representation of a limit metric row."""

    __tablename__ = "cq_limit_metrics"

    limit_metric_id = Column(VARCHAR(64), primary_key=True)
    limit_snapshot_id = Column(
        VARCHAR(64),
        ForeignKey("cq_limit_snapshots.limit_snapshot_id"),
        nullable=False,
    )
    service_name = Column(VARCHAR(100), nullable=False)
    limit_name = Column(VARCHAR(255), nullable=False)
    scope_type = Column(VARCHAR(20), nullable=False)
    scope_value = Column(VARCHAR(255), nullable=False)
    limit_value = Column(Numeric(18, 2), nullable=False)
    current_usage = Column(Numeric(18, 2), nullable=False)
    headroom = Column(Numeric(18, 2), nullable=True)
    usage_ratio = Column(Numeric(8, 4), nullable=False)
    risk_level = Column(VARCHAR(20), nullable=False)
    trend_direction = Column(VARCHAR(20), nullable=True)

    __table_args__ = (
        Index("ix_limit_metrics_snapshot_risk", "limit_snapshot_id", "risk_level"),
    )

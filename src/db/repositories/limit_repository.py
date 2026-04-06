"""Repository for limit snapshot and metric persistence."""

from __future__ import annotations

from typing import List

from sqlalchemy.orm import Session

from src.db.schemas.limit_metric import LimitMetricORM
from src.db.schemas.limit_snapshot import LimitSnapshotORM


def save_snapshot(db: Session, data: dict) -> LimitSnapshotORM:
    """Persist a limit snapshot record.

    Args:
        db: Active SQLAlchemy session.
        data: Dictionary with keys matching LimitSnapshotORM columns.

    Returns:
        The persisted LimitSnapshotORM instance.
    """
    snapshot = LimitSnapshotORM(**data)
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def save_metrics(db: Session, metrics: List[dict]) -> List[LimitMetricORM]:
    """Persist a batch of limit metric records.

    Args:
        db: Active SQLAlchemy session.
        metrics: List of dictionaries with keys matching LimitMetricORM columns.

    Returns:
        List of persisted LimitMetricORM instances.
    """
    orm_objects = [LimitMetricORM(**m) for m in metrics]
    db.add_all(orm_objects)
    db.commit()
    for obj in orm_objects:
        db.refresh(obj)
    return orm_objects


def get_by_risk_level(
    db: Session, snapshot_id: str, risk_level: str
) -> List[LimitMetricORM]:
    """Retrieve limit metrics filtered by snapshot and risk level.

    Args:
        db: Active SQLAlchemy session.
        snapshot_id: The limit_snapshot_id to filter on.
        risk_level: The risk level string to match.

    Returns:
        List of matching LimitMetricORM instances.
    """
    return (
        db.query(LimitMetricORM)
        .filter(
            LimitMetricORM.limit_snapshot_id == snapshot_id,
            LimitMetricORM.risk_level == risk_level,
        )
        .all()
    )


def get_top_by_usage_ratio(
    db: Session, snapshot_id: str, limit: int = 10
) -> List[LimitMetricORM]:
    """Retrieve the top limit metrics by usage ratio for a snapshot.

    Args:
        db: Active SQLAlchemy session.
        snapshot_id: The limit_snapshot_id to filter on.
        limit: Maximum number of results to return (default 10).

    Returns:
        List of LimitMetricORM instances ordered by usage_ratio descending.
    """
    return (
        db.query(LimitMetricORM)
        .filter(LimitMetricORM.limit_snapshot_id == snapshot_id)
        .order_by(LimitMetricORM.usage_ratio.desc())
        .limit(limit)
        .all()
    )

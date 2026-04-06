"""Repository layer for cost snapshot and metric persistence."""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from src.db.schemas.cost_metric import CostMetricORM
from src.db.schemas.cost_snapshot import CostSnapshotORM


def save_snapshot(db: Session, snapshot_data: dict) -> CostSnapshotORM:
    """Persist a cost snapshot row and return the ORM instance."""
    snapshot = CostSnapshotORM(**snapshot_data)
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def save_metrics(db: Session, metrics_list: List[dict]) -> List[CostMetricORM]:
    """Persist a batch of cost metric rows."""
    orm_objects = [CostMetricORM(**m) for m in metrics_list]
    db.add_all(orm_objects)
    db.commit()
    for obj in orm_objects:
        db.refresh(obj)
    return orm_objects


def get_snapshot_by_id(db: Session, snapshot_id: str) -> Optional[CostSnapshotORM]:
    """Look up a single cost snapshot by its primary key."""
    return (
        db.query(CostSnapshotORM)
        .filter(CostSnapshotORM.cost_snapshot_id == snapshot_id)
        .first()
    )


def get_metrics_by_snapshot(db: Session, snapshot_id: str) -> List[CostMetricORM]:
    """Return all metric rows belonging to a snapshot."""
    return (
        db.query(CostMetricORM)
        .filter(CostMetricORM.cost_snapshot_id == snapshot_id)
        .all()
    )


def get_top_drivers(
    db: Session, snapshot_id: str, limit: int = 5
) -> List[CostMetricORM]:
    """Return the top cost-change drivers ordered by delta_amount descending."""
    return (
        db.query(CostMetricORM)
        .filter(CostMetricORM.cost_snapshot_id == snapshot_id)
        .order_by(CostMetricORM.delta_amount.desc())
        .limit(limit)
        .all()
    )

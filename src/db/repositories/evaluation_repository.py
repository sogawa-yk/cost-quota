"""Repository layer for evaluation run persistence."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from src.db.schemas.evaluation_run import EvaluationRunORM


def create_run(db: Session, data: dict) -> str:
    """Create a new evaluation run and return its evaluation_run_id."""
    run = EvaluationRunORM(**data)
    db.add(run)
    db.commit()
    db.refresh(run)
    return run.evaluation_run_id


def update_status(
    db: Session,
    run_id: str,
    status: str,
    error_code: Optional[str] = None,
    error_message: Optional[str] = None,
) -> None:
    """Update the status (and optional error info) of an evaluation run."""
    run = (
        db.query(EvaluationRunORM)
        .filter(EvaluationRunORM.evaluation_run_id == run_id)
        .first()
    )
    if run is None:
        raise ValueError(f"Evaluation run {run_id} not found")
    run.status = status
    if error_code is not None:
        run.error_code = error_code
    if error_message is not None:
        run.error_message = error_message
    db.commit()


def get_run(db: Session, run_id: str) -> Optional[EvaluationRunORM]:
    """Look up a single evaluation run by its primary key."""
    return (
        db.query(EvaluationRunORM)
        .filter(EvaluationRunORM.evaluation_run_id == run_id)
        .first()
    )


def complete_run(
    db: Session,
    run_id: str,
    completeness_data: Optional[dict] = None,
) -> None:
    """Mark an evaluation run as completed."""
    run = (
        db.query(EvaluationRunORM)
        .filter(EvaluationRunORM.evaluation_run_id == run_id)
        .first()
    )
    if run is None:
        raise ValueError(f"Evaluation run {run_id} not found")
    run.status = "completed"
    run.ended_at = datetime.utcnow()
    if completeness_data is not None:
        run.completeness_json = completeness_data
    db.commit()

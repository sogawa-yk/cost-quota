"""Repository layer for issue persistence."""

from __future__ import annotations

from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from src.db.schemas.issue_detail import IssueDetailORM
from src.db.schemas.issue_header import IssueHeaderORM
from src.db.schemas.issue_owner import IssueOwnerORM
from src.db.schemas.issue_resource import IssueResourceORM


def save_issue(
    db: Session,
    header_data: dict,
    detail_data: dict,
    resources: List[dict],
    owners: List[dict],
) -> str:
    """Persist an issue with its detail, resources, and owners.

    Returns the issue_id of the saved issue.
    """
    header = IssueHeaderORM(**header_data)
    db.add(header)

    detail = IssueDetailORM(**detail_data)
    db.add(detail)

    if resources:
        db.add_all([IssueResourceORM(**r) for r in resources])

    if owners:
        db.add_all([IssueOwnerORM(**o) for o in owners])

    db.commit()
    db.refresh(header)
    return header.issue_id


def get_issues_by_evaluation(
    db: Session, evaluation_run_id: str
) -> List[IssueHeaderORM]:
    """Return all issue headers for a given evaluation run."""
    return (
        db.query(IssueHeaderORM)
        .filter(IssueHeaderORM.evaluation_run_id == evaluation_run_id)
        .all()
    )


def get_top_issues(
    db: Session, evaluation_run_id: str, limit: int = 5
) -> List[IssueHeaderORM]:
    """Return the top issues ordered by priority_score descending."""
    return (
        db.query(IssueHeaderORM)
        .filter(IssueHeaderORM.evaluation_run_id == evaluation_run_id)
        .order_by(IssueHeaderORM.priority_score.desc())
        .limit(limit)
        .all()
    )


def get_issue_detail(db: Session, issue_id: str) -> Optional[IssueDetailORM]:
    """Look up the detail JSON for a single issue."""
    return (
        db.query(IssueDetailORM)
        .filter(IssueDetailORM.issue_id == issue_id)
        .first()
    )

"""Pydantic models for A2A Task API."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, List, Optional

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    SUBMITTED = "submitted"
    WORKING = "working"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Period(BaseModel):
    from_date: date = Field(alias="from")
    to_date: date = Field(alias="to")
    model_config = {"populate_by_name": True}


class TaskInputs(BaseModel):
    tenant_id: str
    period: Period
    comparison_period: Optional[Period] = None
    inventory_snapshot_ref: Optional[str] = None
    focus: Optional[List[str]] = None  # ["cost", "limits", "cleanup"]
    scope: Optional[str] = None
    risk_threshold: Optional[float] = None
    data_months: Optional[int] = None


class TaskRequest(BaseModel):
    task_type: str
    inputs: TaskInputs


class TaskProgress(BaseModel):
    current_step: str
    steps_completed: int
    steps_total: int


class TaskError(BaseModel):
    code: str
    message: str


class EvaluationSummary(BaseModel):
    issue_count: int
    top_issue_count: int
    focus_evaluated: List[str]
    completeness: str  # "complete" / "partial"
    incomplete_reasons: Optional[List[str]] = None


class EvaluationMetadata(BaseModel):
    evaluation_run_id: str
    started_at: str
    ended_at: str
    inventory_snapshot_ref: Optional[str] = None


class TaskResult(BaseModel):
    issues: List[Any] = []
    summary: Optional[EvaluationSummary] = None
    evaluation_metadata: Optional[EvaluationMetadata] = None


class TaskResponse(BaseModel):
    task_id: str
    status: TaskStatus
    progress: Optional[TaskProgress] = None
    result: Optional[TaskResult] = None
    error: Optional[TaskError] = None

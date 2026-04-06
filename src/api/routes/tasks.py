"""T071-T072: A2A Task API endpoints — full implementation."""

from __future__ import annotations

import threading
import uuid
from typing import Dict, Any, Optional

from fastapi import APIRouter, HTTPException

from src.models.task import TaskRequest, TaskResponse, TaskStatus, TaskError
from src.services.data_query import DataQueryService
from src.services.evaluation_orchestrator import EvaluationOrchestrator
from src.observability import get_logger

logger = get_logger(__name__)

router = APIRouter()

# In-memory task store (PoC — production would use DB)
_tasks: Dict[str, Dict[str, Any]] = {}


@router.post("/tasks", status_code=202)
async def create_task(request: TaskRequest) -> dict:
    """Create a new evaluation task (T071)."""
    task_id = f"cq-task-{uuid.uuid4().hex[:8]}"

    _tasks[task_id] = {
        "task_id": task_id,
        "status": TaskStatus.SUBMITTED.value,
        "request": request,
        "result": None,
        "error": None,
    }

    # Run evaluation in a separate thread to avoid blocking the event loop
    # (RI A2A calls use synchronous httpx.Client)
    thread = threading.Thread(target=_execute_task, args=(task_id, request), daemon=True)
    thread.start()

    return {"task_id": task_id, "status": "submitted"}


@router.get("/tasks/{task_id}")
async def get_task(task_id: str) -> dict:
    """Get task status and result (T071)."""
    task = _tasks.get(task_id)
    if task is None:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "TASK_NOT_FOUND", "message": f"Task {task_id} not found"}},
        )

    response: Dict[str, Any] = {
        "task_id": task["task_id"],
        "status": task["status"],
    }

    if task["result"] is not None:
        response["result"] = task["result"]

    if task["error"] is not None:
        response["error"] = task["error"]

    return response


@router.post("/tasks/{task_id}/cancel")
async def cancel_task(task_id: str) -> dict:
    """Cancel a task (T071)."""
    task = _tasks.get(task_id)
    if task is None:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "TASK_NOT_FOUND", "message": f"Task {task_id} not found"}},
        )

    # Only cancel if not already completed/failed
    if task["status"] in (TaskStatus.SUBMITTED.value, TaskStatus.WORKING.value):
        task["status"] = TaskStatus.CANCELLED.value

    return {"task_id": task_id, "status": task["status"]}


def _execute_task(task_id: str, request: TaskRequest) -> None:
    """Execute task in background — supports both evaluation and data queries."""
    task = _tasks.get(task_id)
    if task is None:
        return

    task["status"] = TaskStatus.WORKING.value

    try:
        inputs = request.inputs
        task_type = request.task_type
        period_from = inputs.period.from_date.isoformat()
        period_to = inputs.period.to_date.isoformat()

        comparison_from = None
        comparison_to = None
        if inputs.comparison_period:
            comparison_from = inputs.comparison_period.from_date.isoformat()
            comparison_to = inputs.comparison_period.to_date.isoformat()

        # Data query task types — return raw data (CQ-F09)
        if task_type == "cost_analysis":
            dqs = DataQueryService()
            result = dqs.query_cost_summary(
                inputs.tenant_id, period_from, period_to,
                comparison_from, comparison_to,
            )
            task["result"] = result
            task["status"] = TaskStatus.COMPLETED.value
            logger.info(f"Task {task_id} (cost_analysis) completed")
            return

        if task_type == "limit_monitor":
            dqs = DataQueryService()
            result = dqs.query_limit_status(inputs.tenant_id)
            task["result"] = result
            task["status"] = TaskStatus.COMPLETED.value
            logger.info(f"Task {task_id} (limit_monitor) completed")
            return

        if task_type == "quota_query":
            dqs = DataQueryService()
            compartment_filter = inputs.scope  # reuse scope field for compartment filter
            logger.info(f"Task {task_id}: quota_query with filter={compartment_filter}")
            result = dqs.query_quota_status(inputs.tenant_id, compartment_filter)
            logger.info(f"Task {task_id}: quota result total={result.get('data', {}).get('total_quotas', '?')}, available={result.get('data_available')}")
            task["result"] = result
            task["status"] = TaskStatus.COMPLETED.value
            logger.info(f"Task {task_id} (quota_query) completed")
            return

        # Default: issue evaluation pipeline (tenant_issue_evaluation)
        orchestrator = EvaluationOrchestrator()
        result = orchestrator.evaluate(
            tenant_id=inputs.tenant_id,
            period_from=period_from,
            period_to=period_to,
            comparison_from=comparison_from,
            comparison_to=comparison_to,
            inventory_snapshot_ref=inputs.inventory_snapshot_ref,
            focus=inputs.focus,
        )

        task["result"] = result
        task["status"] = TaskStatus.COMPLETED.value
        logger.info(f"Task {task_id} completed with {result['summary']['issue_count']} issues")

    except Exception as e:
        logger.error(f"Task {task_id} failed: {e}")
        task["status"] = TaskStatus.FAILED.value
        task["error"] = {"code": "EVALUATION_FAILED", "message": str(e)}

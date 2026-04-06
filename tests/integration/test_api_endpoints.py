"""T056: Integration test for A2A Task API endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app)


class TestTaskAPIFlow:
    """Test POST /tasks → GET /tasks/{id} flow."""

    def test_create_task_returns_202(self):
        """POST /tasks should return 202 with task_id and status."""
        response = client.post("/tasks", json={
            "task_type": "tenant_issue_evaluation",
            "inputs": {
                "tenant_id": "ocid1.tenancy.oc1..example",
                "period": {"from": "2026-03-01", "to": "2026-03-31"},
                "focus": ["cost", "limits", "cleanup"],
            }
        })
        assert response.status_code == 202
        data = response.json()
        assert "task_id" in data
        assert data["status"] == "submitted"

    def test_get_task_returns_result(self):
        """GET /tasks/{id} should return task with result."""
        # First create a task
        create_resp = client.post("/tasks", json={
            "task_type": "tenant_issue_evaluation",
            "inputs": {
                "tenant_id": "ocid1.tenancy.oc1..example",
                "period": {"from": "2026-03-01", "to": "2026-03-31"},
            }
        })
        task_id = create_resp.json()["task_id"]

        # Then get the result
        response = client.get(f"/tasks/{task_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["task_id"] == task_id
        assert data["status"] in ["submitted", "working", "completed", "failed"]

    def test_get_nonexistent_task_returns_404(self):
        """GET /tasks/{id} for unknown task should return 404."""
        response = client.get("/tasks/nonexistent-task-id")
        assert response.status_code == 404

    def test_cancel_task(self):
        """POST /tasks/{id}/cancel should return task with cancelled or completed status."""
        # Create a task
        create_resp = client.post("/tasks", json={
            "task_type": "tenant_issue_evaluation",
            "inputs": {
                "tenant_id": "ocid1.tenancy.oc1..example",
                "period": {"from": "2026-03-01", "to": "2026-03-31"},
            }
        })
        task_id = create_resp.json()["task_id"]

        # Cancel it — in test mode background tasks run synchronously so
        # the task may already be completed/failed before cancel is called
        response = client.post(f"/tasks/{task_id}/cancel")
        assert response.status_code == 200
        assert response.json()["status"] in ("cancelled", "completed", "failed")

    def test_invalid_input_returns_400(self):
        """POST /tasks with missing required fields should return 422."""
        response = client.post("/tasks", json={
            "task_type": "tenant_issue_evaluation",
            "inputs": {}
        })
        assert response.status_code == 422

"""Mock ORCH agent that sends A2A requests to CQ Agent.

Provides endpoints for E2E testing of agent-to-agent communication.
"""

from __future__ import annotations

import os
import time

import httpx
from fastapi import FastAPI

app = FastAPI(title="Mock ORCH")

CQ_AGENT_URL = os.environ.get("CQ_AGENT_URL", "http://cq-agent")

# RI resources to send to CQ (simulates RI agent's inventory snapshot)
MOCK_RI_RESOURCES = [
    {
        "resource_id": "ocid1.instance.oc1.ap-tokyo-1.mock-old-server",
        "resource_type": "compute.instance",
        "signals": {
            "created_at_old": True,
            "no_recent_change": True,
            "stopped_or_idle": True,
            "few_dependencies": True,
            "low_usage_signal": True,
            "relatively_high_cost": True,
        },
    },
    {
        "resource_id": "ocid1.volume.oc1.ap-tokyo-1.mock-unused-vol",
        "resource_type": "blockstorage.volume",
        "signals": {
            "created_at_old": True,
            "no_recent_change": True,
            "stopped_or_idle": False,
            "few_dependencies": True,
            "low_usage_signal": None,
            "relatively_high_cost": True,
        },
    },
]


@app.get("/health")
async def health():
    return {"status": "healthy", "agent": "mock-orch"}


@app.get("/agent-card")
async def agent_card():
    return {
        "name": "Mock ORCH",
        "description": "Mock orchestrator for E2E testing",
        "version": "0.1.0",
    }


@app.post("/test/evaluate")
async def test_evaluate():
    """Trigger a full evaluation on CQ agent (simulates ORCH -> CQ A2A call)."""
    async with httpx.AsyncClient(base_url=CQ_AGENT_URL, timeout=30) as client:
        # Step 1: Get CQ agent card
        card_resp = await client.get("/agent-card")
        agent_card = card_resp.json()

        # Step 2: Create evaluation task with RI resources
        task_resp = await client.post("/tasks", json={
            "task_type": "tenant_issue_evaluation",
            "inputs": {
                "tenant_id": "ocid1.tenancy.oc1..mocktest",
                "period": {"from": "2026-03-01", "to": "2026-03-31"},
                "comparison_period": {"from": "2026-02-01", "to": "2026-02-28"},
                "inventory_snapshot_ref": "mock-ri-snapshot-001",
                "focus": ["cost", "limits", "cleanup"],
            }
        })
        task_data = task_resp.json()
        task_id = task_data["task_id"]

        # Step 3: Poll for result
        for _ in range(30):
            result_resp = await client.get(f"/tasks/{task_id}")
            result = result_resp.json()
            if result["status"] in ("completed", "failed"):
                return {
                    "agent_card": agent_card,
                    "task_id": task_id,
                    "status": result["status"],
                    "result": result.get("result"),
                    "error": result.get("error"),
                }
            time.sleep(1)

        return {"task_id": task_id, "status": "timeout"}

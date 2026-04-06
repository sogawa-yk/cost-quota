"""UI-facing query service that calls the CQ API server via async HTTP.

Supports both:
- Issue evaluation (tenant_issue_evaluation)
- Data queries (cost_analysis, limit_monitor, quota_query) — CQ-F09
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

import httpx

from src.config import get_settings
from src.observability import get_logger

logger = get_logger(__name__)


class QueryService:
    """Calls the CQ API server (async)."""

    def __init__(self) -> None:
        settings = get_settings()
        self.api_base = settings.cq_api_url

    async def _create_and_poll(self, payload: dict, timeout: int = 120) -> Dict[str, Any]:
        async with httpx.AsyncClient(base_url=self.api_base, timeout=timeout) as client:
            resp = await client.post("/tasks", json=payload)
            resp.raise_for_status()
            task_id = resp.json()["task_id"]

            for _ in range(timeout // 2):
                result = (await client.get(f"/tasks/{task_id}")).json()
                if result["status"] in ("completed", "failed"):
                    return result.get("result", {})
                await asyncio.sleep(2)

            return {"error": "timeout"}

    # --- Issue evaluation ---

    async def get_cost_issues(self, tenant_id: str, period_from: str, period_to: str) -> Dict[str, Any]:
        return await self._create_and_poll({
            "task_type": "tenant_issue_evaluation",
            "inputs": {"tenant_id": tenant_id, "period": {"from": period_from, "to": period_to}, "focus": ["cost"]},
        })

    async def get_limit_issues(self, tenant_id: str) -> Dict[str, Any]:
        return await self._create_and_poll({
            "task_type": "tenant_issue_evaluation",
            "inputs": {"tenant_id": tenant_id, "period": {"from": "2026-01-01", "to": "2026-12-31"}, "focus": ["limits"]},
        })

    async def get_cleanup_issues(self, tenant_id: str) -> Dict[str, Any]:
        return await self._create_and_poll({
            "task_type": "tenant_issue_evaluation",
            "inputs": {"tenant_id": tenant_id, "period": {"from": "2026-01-01", "to": "2026-12-31"}, "focus": ["cleanup"]},
        }, timeout=180)

    async def get_full_evaluation(self, tenant_id: str, period_from: str, period_to: str) -> Dict[str, Any]:
        return await self._create_and_poll({
            "task_type": "tenant_issue_evaluation",
            "inputs": {"tenant_id": tenant_id, "period": {"from": period_from, "to": period_to}},
        }, timeout=180)

    # --- Data queries (CQ-F09) ---

    async def query_cost_data(self, tenant_id: str, period_from: str, period_to: str) -> Dict[str, Any]:
        """Return raw cost data (totals, by-service breakdown)."""
        return await self._create_and_poll({
            "task_type": "cost_analysis",
            "inputs": {"tenant_id": tenant_id, "period": {"from": period_from, "to": period_to}},
        })

    async def query_limit_data(self, tenant_id: str) -> Dict[str, Any]:
        """Return all limit statuses (not just issues)."""
        return await self._create_and_poll({
            "task_type": "limit_monitor",
            "inputs": {"tenant_id": tenant_id, "period": {"from": "2026-01-01", "to": "2026-12-31"}},
        })

    async def query_quota_data(self, tenant_id: str, compartment_filter: Optional[str] = None) -> Dict[str, Any]:
        """Return quota policies and constraints."""
        return await self._create_and_poll({
            "task_type": "quota_query",
            "inputs": {"tenant_id": tenant_id, "period": {"from": "2026-01-01", "to": "2026-12-31"},
                        "scope": compartment_filter},
        }, timeout=180)

"""A2A client for RI (Resource Intelligence) Agent.

Fetches inventory snapshots from RI and converts resources
into cleanup evaluation signals for CQ.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from src.config import get_settings

logger = logging.getLogger(__name__)

# Age threshold for "old" resource (90 days)
OLD_RESOURCE_DAYS = 90

# Resource types that can be "stopped" or "idle"
STOPPABLE_TYPES = {"Instance", "AutonomousDatabase", "DbSystem", "AnalyticsInstance"}
STOPPED_STATES = {"STOPPED", "TERMINATED", "INACTIVE", "FAILED"}


class RIClient:
    """A2A client for the RI Agent."""

    def __init__(
        self,
        base_url: str = "http://ri-agent.ri.svc.cluster.local",
        bearer_token: str = "",
    ) -> None:
        self.base_url = base_url
        self.bearer_token = bearer_token

    def fetch_inventory_snapshot(self) -> List[Dict[str, Any]]:
        """Fetch inventory snapshot from RI and return raw resources."""
        headers = {"Content-Type": "application/json"}
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"

        try:
            with httpx.Client(base_url=self.base_url, timeout=180) as client:
                resp = client.post(
                    "/tasks",
                    json={"skill": "inventory-snapshot", "inputs": {}},
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()

                if data.get("status") != "completed":
                    logger.warning("RI task not completed: %s", data.get("status"))
                    return []

                artifacts = data.get("result", {}).get("artifacts", [])
                if not artifacts:
                    return []

                return artifacts[0].get("data", {}).get("resources", [])

        except Exception as e:
            logger.error("Failed to fetch RI inventory: %s", e)
            return []

    def convert_to_cleanup_signals(
        self, resources: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Convert RI resources into CQ cleanup evaluation input format.

        Generates InventorySignals from RI resource metadata:
        - created_at_old: time_created > 90 days ago
        - no_recent_change: no recent lifecycle change (approximated)
        - stopped_or_idle: lifecycle_state in STOPPED/TERMINATED/FAILED
        - few_dependencies: heuristic based on resource type
        - low_usage_signal: None (RI doesn't provide usage data)
        - relatively_high_cost: None (determined by CQ cost analysis)
        """
        now = datetime.now(timezone.utc)
        result = []

        for r in resources:
            resource_id = r.get("resource_id", "")
            resource_type = r.get("resource_type", "unknown")
            lifecycle_state = r.get("lifecycle_state", "UNKNOWN")
            time_created_str = r.get("time_created", "")

            # Calculate age
            created_at_old = False
            if time_created_str:
                try:
                    created = datetime.fromisoformat(
                        time_created_str.replace("Z", "+00:00")
                    )
                    age_days = (now - created).days
                    created_at_old = age_days >= OLD_RESOURCE_DAYS
                except (ValueError, TypeError):
                    pass

            # Stopped/idle
            stopped_or_idle = lifecycle_state.upper() in STOPPED_STATES

            # No recent change (approximated: if old and not in transitional state)
            transitional_states = {"CREATING", "UPDATING", "MOVING", "SCALING"}
            no_recent_change = (
                created_at_old
                and lifecycle_state.upper() not in transitional_states
            )

            # Few dependencies (heuristic: simple resource types)
            simple_types = {
                "Instance", "Volume", "BootVolume", "WaasCertificate",
                "OrmJob", "ContainerImage", "PublicIp",
            }
            few_dependencies = resource_type in simple_types

            signals = {
                "resource_id": resource_id,
                "resource_type": resource_type,
                "signals": {
                    "created_at_old": created_at_old,
                    "no_recent_change": no_recent_change,
                    "stopped_or_idle": stopped_or_idle,
                    "few_dependencies": few_dependencies,
                    "low_usage_signal": None,
                    "relatively_high_cost": False,
                },
            }
            result.append(signals)

        return result

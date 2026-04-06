"""OCI cost data collector using the Usage API."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional

import oci

from src.auth import get_oci_client

logger = logging.getLogger(__name__)


@dataclass
class CostCollectionResult:
    """Structured result returned by CostCollector."""

    metrics: List[dict] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    missing_periods: List[str] = field(default_factory=list)


class CostCollector:
    """Collect cost data from OCI Usage API.

    For the PoC the collector wraps OCI SDK calls with try/except so that
    partial results can be returned when some calls fail.
    """

    def collect_costs(
        self,
        tenant_id: str,
        period_from: date,
        period_to: date,
        comparison_from: Optional[date] = None,
        comparison_to: Optional[date] = None,
        granularity: str = "MONTHLY",
    ) -> CostCollectionResult:

        """Query OCI Usage API for cost data and return structured metrics.

        Parameters
        ----------
        tenant_id:
            The OCID of the tenancy to query.
        period_from / period_to:
            Current analysis period boundaries.
        comparison_from / comparison_to:
            Optional previous period for delta calculation.
        granularity:
            ``"MONTHLY"`` or ``"DAILY"``.
        """
        result = CostCollectionResult()

        # --- current period ------------------------------------------------
        current_items = self._fetch_usage(
            tenant_id, period_from, period_to, granularity, result
        )

        # Build a lookup: (dimension_type, dimension_value) -> cost_amount
        current_map: dict[tuple[str, str], float] = {}
        for item in current_items:
            key = ("SERVICE", item.get("service", "unknown"))
            current_map[key] = current_map.get(key, 0.0) + float(
                item.get("computed_amount", 0)
            )

        # --- comparison period (optional) ----------------------------------
        previous_map: dict[tuple[str, str], float] = {}
        if comparison_from and comparison_to:
            prev_items = self._fetch_usage(
                tenant_id, comparison_from, comparison_to, granularity, result
            )
            for item in prev_items:
                key = ("SERVICE", item.get("service", "unknown"))
                previous_map[key] = previous_map.get(key, 0.0) + float(
                    item.get("computed_amount", 0)
                )

        # --- merge into metrics list ---------------------------------------
        all_keys = set(current_map.keys()) | set(previous_map.keys())
        for dim_type, dim_value in all_keys:
            cost = current_map.get((dim_type, dim_value), 0.0)
            prev = previous_map.get((dim_type, dim_value))
            result.metrics.append(
                {
                    "dimension_type": dim_type,
                    "dimension_value": dim_value,
                    "cost_amount": cost,
                    "previous_cost_amount": prev,
                }
            )

        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _fetch_usage(
        tenant_id: str,
        period_from: date,
        period_to: date,
        granularity: str,
        result: CostCollectionResult,
    ) -> List[dict]:
        """Call OCI Usage API and return raw items, appending errors on failure."""
        try:
            client = get_oci_client(oci.usage_api.UsageapiClient)
            request_details = oci.usage_api.models.RequestSummarizedUsagesDetails(
                tenant_id=tenant_id,
                time_usage_started=period_from.isoformat(),
                time_usage_ended=period_to.isoformat(),
                granularity=granularity,
                group_by=["service"],
            )
            response = client.request_summarized_usages(request_details)
            items: List[dict] = []
            for item in response.data.items:
                items.append(
                    {
                        "service": getattr(item, "service", "unknown"),
                        "computed_amount": getattr(item, "computed_amount", 0),
                    }
                )
            return items
        except Exception as exc:
            period_label = f"{period_from.isoformat()} to {period_to.isoformat()}"
            logger.warning("OCI usage query failed for %s: %s", period_label, exc)
            result.errors.append(f"Failed to fetch usage for {period_label}: {exc}")
            result.missing_periods.append(period_label)
            return []

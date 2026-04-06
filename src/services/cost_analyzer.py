"""Core cost analysis service."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import List, Optional

from src.collectors.cost_collector import CostCollectionResult, CostCollector
from src.models.cost import CostDriver, CostSummary, Period

logger = logging.getLogger(__name__)

# Threshold for "stable" classification (absolute delta ratio <= 5 %).
_STABLE_THRESHOLD = Decimal("0.05")


class CostAnalyzer:
    """Analyze cost data and produce a :class:`CostSummary`."""

    def __init__(self, collector: Optional[CostCollector] = None) -> None:
        self._collector = collector or CostCollector()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def analyze(
        self,
        tenant_id: str,
        period: Period,
        comparison_period: Optional[Period] = None,
        scope: str = "tenancy",
    ) -> CostSummary:
        """Run a full cost analysis and return a summary.

        Steps
        -----
        1. Collect cost data via ``CostCollector``.
        2. Calculate deltas (current - previous) for each dimension.
        3. Calculate ``delta_ratio`` = delta / previous (handles zero).
        4. Determine ``trend_direction``.
        5. Extract top 5 drivers by ``|delta|`` descending.
        6. Handle missing data (``completeness="partial"``).
        7. Return :class:`CostSummary`.
        """
        comp_from = comparison_period.from_date if comparison_period else None
        comp_to = comparison_period.to_date if comparison_period else None

        collection: CostCollectionResult = self._collector.collect_costs(
            tenant_id=tenant_id,
            period_from=period.from_date,
            period_to=period.to_date,
            comparison_from=comp_from,
            comparison_to=comp_to,
        )

        enriched = self._enrich_metrics(collection.metrics)

        current_total = sum(m["cost_amount"] for m in enriched)
        previous_total: Optional[Decimal] = None
        delta: Optional[Decimal] = None

        if comparison_period:
            previous_total = sum(
                m["previous_cost_amount"]
                for m in enriched
                if m["previous_cost_amount"] is not None
            )
            delta = current_total - previous_total

        top_drivers = self._extract_top_drivers(enriched, limit=5)

        completeness = "partial" if collection.missing_periods else "complete"
        missing = collection.missing_periods if collection.missing_periods else None

        return CostSummary(
            current_total=current_total,
            previous_total=previous_total,
            delta=delta,
            period=period,
            comparison_period=comparison_period,
            top_drivers=top_drivers,
            completeness=completeness,
            missing_periods=missing,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _enrich_metrics(metrics: List[dict]) -> List[dict]:
        """Add delta, delta_ratio, and trend_direction to each metric dict."""
        enriched: List[dict] = []
        for m in metrics:
            cost = Decimal(str(m.get("cost_amount", 0)))
            prev_raw = m.get("previous_cost_amount")
            prev = Decimal(str(prev_raw)) if prev_raw is not None else None

            if prev is not None:
                delta = cost - prev
                if prev != Decimal("0"):
                    delta_ratio: Optional[Decimal] = delta / prev
                else:
                    delta_ratio = None  # graceful handling of zero previous
                trend = _classify_trend(delta_ratio)
            else:
                delta = None
                delta_ratio = None
                trend = None

            enriched.append(
                {
                    **m,
                    "cost_amount": cost,
                    "previous_cost_amount": prev,
                    "delta_amount": delta,
                    "delta_ratio": delta_ratio,
                    "trend_direction": trend,
                }
            )
        return enriched

    @staticmethod
    def _extract_top_drivers(
        enriched: List[dict], limit: int = 5
    ) -> List[CostDriver]:
        """Return top *limit* drivers sorted by absolute delta descending."""
        with_delta = [m for m in enriched if m.get("delta_amount") is not None]
        sorted_metrics = sorted(
            with_delta,
            key=lambda m: abs(m["delta_amount"]),
            reverse=True,
        )
        drivers: List[CostDriver] = []
        for m in sorted_metrics[:limit]:
            drivers.append(
                CostDriver(
                    service=m.get("dimension_value", "unknown"),
                    delta=m["delta_amount"],
                    current_amount=m["cost_amount"],
                    previous_amount=m.get("previous_cost_amount", Decimal("0")),
                )
            )
        return drivers


def _classify_trend(delta_ratio: Optional[Decimal]) -> str:
    """Map a delta ratio to a human-readable trend direction."""
    if delta_ratio is None:
        return "increasing"  # new spend with no prior baseline
    if abs(delta_ratio) <= _STABLE_THRESHOLD:
        return "stable"
    return "increasing" if delta_ratio > 0 else "decreasing"

"""Data query service — returns raw cost/limit/quota data regardless of issues.

Implements CQ-F09: issue の有無にかかわらずデータを返す。
Unlike the evaluation_orchestrator which only returns issues,
this service returns the underlying data directly.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Dict, List, Optional

from src.collectors.quota_collector import QuotaCollector
from src.config import get_settings
from src.services.cost_analyzer import CostAnalyzer
from src.services.cost_forecaster import CostForecaster
from src.services.limit_monitor import LimitMonitor
from src.models.cost import Period

logger = logging.getLogger(__name__)


class DataQueryService:
    """Returns raw data for cost, limit, and quota queries."""

    def __init__(self) -> None:
        self._cost_analyzer = CostAnalyzer()
        self._cost_forecaster = CostForecaster()
        self._limit_monitor = LimitMonitor()
        self._quota_collector = QuotaCollector()

    def query_cost_summary(
        self,
        tenant_id: str,
        period_from: str,
        period_to: str,
        comparison_from: Optional[str] = None,
        comparison_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Return cost summary data (totals, by-service breakdown, deltas).

        Always returns data even if no issues are detected.
        """
        try:
            period = Period(**{"from": period_from, "to": period_to})
            comp_period = None
            if comparison_from and comparison_to:
                comp_period = Period(**{"from": comparison_from, "to": comparison_to})

            summary = self._cost_analyzer.analyze(tenant_id, period, comp_period)

            # Build service breakdown
            cost_by_service = []
            for driver in summary.top_drivers:
                cost_by_service.append({
                    "service": driver.service,
                    "current": float(driver.current_amount),
                    "previous": float(driver.previous_amount) if driver.previous_amount else None,
                    "delta": float(driver.delta) if driver.delta else None,
                })

            return {
                "query_type": "cost_summary",
                "data": {
                    "total_cost": {
                        "current": float(summary.current_total),
                        "previous": float(summary.previous_total) if summary.previous_total else None,
                        "delta": float(summary.delta) if summary.delta else None,
                        "currency": summary.currency,
                    },
                    "cost_by_service": cost_by_service,
                    "period": {"from": period_from, "to": period_to},
                    "completeness": summary.completeness,
                    "missing_periods": summary.missing_periods,
                },
                "data_available": True,
            }
        except Exception as e:
            logger.error("Cost query failed: %s", e)
            return {
                "query_type": "cost_summary",
                "data": None,
                "data_available": False,
                "error": str(e),
            }

    def query_limit_status(
        self, tenant_id: str
    ) -> Dict[str, Any]:
        """Return all limit statuses (not just issues).

        Returns every limit checked with its usage_ratio and risk_level.
        """
        try:
            result = self._limit_monitor.monitor(tenant_id)

            limits_data = []
            for lim in result.limits:
                limits_data.append({
                    "service_name": lim.service_name,
                    "limit_name": lim.limit_name,
                    "scope_type": lim.scope_type,
                    "scope_value": lim.scope_value,
                    "current_usage": float(lim.current_usage),
                    "limit_value": float(lim.limit_value),
                    "usage_ratio": float(lim.usage_ratio),
                    "risk_level": lim.risk_level,
                })

            # Categorize
            exceeded = [l for l in limits_data if l["risk_level"] == "exceeded"]
            critical = [l for l in limits_data if l["risk_level"] == "critical"]
            approaching = [l for l in limits_data if l["risk_level"] == "approaching"]
            normal = [l for l in limits_data if l["risk_level"] == "normal"]

            return {
                "query_type": "limit_status",
                "data": {
                    "total_limits_checked": len(limits_data),
                    "exceeded_count": len(exceeded),
                    "critical_count": len(critical),
                    "approaching_count": len(approaching),
                    "normal_count": len(normal),
                    "exceeded": exceeded,
                    "critical": critical,
                    "approaching": approaching,
                    "completeness": result.completeness,
                },
                "data_available": True,
            }
        except Exception as e:
            logger.error("Limit query failed: %s", e)
            return {
                "query_type": "limit_status",
                "data": None,
                "data_available": False,
                "error": str(e),
            }

    def query_quota_status(
        self,
        tenant_id: str,
        compartment_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Return quota policies and constraints.

        If compartment_filter is provided, only show quotas for that compartment.
        """
        try:
            result = self._quota_collector.collect_quotas(tenant_id)

            quotas_data = []
            for q in result.quotas:
                # Apply compartment filter if specified
                if compartment_filter:
                    relevant_stmts = [
                        s for s in q.get("statements", [])
                        if compartment_filter.lower() in s.lower()
                    ]
                    if not relevant_stmts:
                        continue
                else:
                    relevant_stmts = q.get("statements", [])

                quotas_data.append({
                    "quota_name": q["name"],
                    "statements": relevant_stmts,
                    "parsed": q.get("parsed", []),
                })

            return {
                "query_type": "quota_status",
                "data": {
                    "total_quotas": len(quotas_data),
                    "filter": compartment_filter,
                    "quotas": quotas_data[:50],  # Limit output size
                },
                "data_available": True,
            }
        except Exception as e:
            logger.error("Quota query failed: %s", e)
            return {
                "query_type": "quota_status",
                "data": None,
                "data_available": False,
                "error": str(e),
            }

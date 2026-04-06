"""Limit and Quota monitoring service."""

from __future__ import annotations

import logging
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import List, Optional

from src.collectors.limit_collector import LimitCollectionResult, LimitCollector
from src.collectors.quota_collector import QuotaCollector, QuotaCollectionResult
from src.models.limit import LimitMonitorResult, LimitStatus

logger = logging.getLogger(__name__)


class LimitMonitor:
    """Analyses collected OCI service limits/quotas and classifies risk."""

    def __init__(
        self,
        collector: Optional[LimitCollector] = None,
        quota_collector: Optional[QuotaCollector] = None,
        skip_quota: bool = False,
    ) -> None:
        self._collector = collector or LimitCollector()
        self._quota_collector = quota_collector
        self._skip_quota = skip_quota

    def monitor(self, tenant_id: str) -> LimitMonitorResult:
        """Run a full limit-monitoring cycle.

        1. Collect limit data via LimitCollector.
        2. Calculate usage_ratio, headroom, and risk_level per limit.
        3. Handle partial failures by marking completeness as 'partial'.

        Args:
            tenant_id: OCI tenancy OCID.

        Returns:
            LimitMonitorResult containing classified limit statuses.
        """
        collection = self._collector.collect_limits(tenant_id)
        statuses = self._evaluate(collection)

        completeness = "complete"
        incomplete_reasons: Optional[List[str]] = None
        services_failed: Optional[List[str]] = None

        if collection.services_failed or collection.errors:
            completeness = "partial"
            if collection.errors:
                incomplete_reasons = list(collection.errors)
            if collection.services_failed:
                services_failed = list(collection.services_failed)

        # Quota collection (if quota_collector available and not skipped)
        if not self._skip_quota and self._quota_collector is None:
            try:
                self._quota_collector = QuotaCollector()
            except Exception:
                pass

        if not self._skip_quota and self._quota_collector is not None:
            try:
                quota_result = self._quota_collector.collect_quotas(tenant_id)
                if quota_result.quotas:
                    quota_statuses = self._evaluate_quotas(quota_result)
                    statuses.extend(quota_statuses)
                    logger.info(
                        "Quota evaluation added %d entries", len(quota_statuses)
                    )
                if quota_result.errors:
                    if incomplete_reasons is None:
                        incomplete_reasons = []
                    incomplete_reasons.extend(quota_result.errors)
                    completeness = "partial"
            except Exception as e:
                logger.warning("Quota collection failed: %s", e)
                if incomplete_reasons is None:
                    incomplete_reasons = []
                incomplete_reasons.append(f"Quota collection failed: {e}")
                completeness = "partial"

        return LimitMonitorResult(
            limits=statuses,
            completeness=completeness,
            incomplete_reasons=incomplete_reasons,
            services_failed=services_failed,
        )

    # ------------------------------------------------------------------
    # Evaluation helpers
    # ------------------------------------------------------------------

    def _evaluate(self, collection: LimitCollectionResult) -> List[LimitStatus]:
        """Evaluate each raw limit entry into a classified LimitStatus."""
        statuses: List[LimitStatus] = []
        for entry in collection.limits:
            try:
                limit_value = Decimal(str(entry["limit_value"]))
                current_usage = Decimal(str(entry["current_usage"]))

                if limit_value <= 0:
                    # Avoid division by zero; skip entries with zero limit
                    continue

                usage_ratio = (current_usage / limit_value).quantize(
                    Decimal("0.0001"), rounding=ROUND_HALF_UP
                )
                headroom = limit_value - current_usage
                risk_level = self.determine_risk_level(usage_ratio)

                statuses.append(
                    LimitStatus(
                        service_name=entry["service_name"],
                        limit_name=entry["limit_name"],
                        scope_type=entry["scope_type"],
                        scope_value=entry["scope_value"],
                        current_usage=current_usage,
                        limit_value=limit_value,
                        usage_ratio=usage_ratio,
                        risk_level=risk_level,
                    )
                )
            except (InvalidOperation, KeyError, TypeError) as exc:
                logger.warning("Skipping malformed limit entry %s: %s", entry, exc)
        return statuses

    def _evaluate_quotas(
        self, quota_result: QuotaCollectionResult
    ) -> List[LimitStatus]:
        """Convert quota policies into LimitStatus entries for risk evaluation."""
        statuses: List[LimitStatus] = []

        for quota in quota_result.quotas:
            quota_name = quota["name"]
            for parsed in quota.get("parsed", []):
                if parsed.get("is_zero"):
                    # Zero quotas = resource blocked, not a "risk" but an info
                    continue

                service = parsed.get("service", "unknown")
                limit_pattern = parsed.get("limit_pattern", "")
                value = parsed.get("value", 0)
                compartment_path = parsed.get("compartment_path", "")

                if value <= 0:
                    continue

                # Create a status entry showing the quota constraint
                # We don't have actual usage from quota statements alone,
                # so we mark these as "quota_constraint" entries
                statuses.append(
                    LimitStatus(
                        service_name=f"{service} (quota: {quota_name})",
                        limit_name=limit_pattern,
                        scope_type="COMPARTMENT",
                        scope_value=compartment_path,
                        current_usage=Decimal("0"),  # Unknown from quota alone
                        limit_value=Decimal(str(value)),
                        usage_ratio=Decimal("0"),
                        risk_level="normal",
                        trend_direction=None,
                    )
                )

        return statuses

    @staticmethod
    def determine_risk_level(usage_ratio: Decimal) -> str:
        """Classify a usage ratio into a risk level string.

        Args:
            usage_ratio: Decimal representing current_usage / limit_value.

        Returns:
            One of 'exceeded', 'critical', 'approaching', or 'normal'.
        """
        if usage_ratio >= Decimal("1.0"):
            return "exceeded"
        if usage_ratio >= Decimal("0.9"):
            return "critical"
        if usage_ratio >= Decimal("0.8"):
            return "approaching"
        return "normal"

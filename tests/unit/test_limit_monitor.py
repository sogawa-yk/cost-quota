"""Unit tests for the LimitMonitor service."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from src.collectors.limit_collector import LimitCollectionResult
from src.services.limit_monitor import LimitMonitor


class TestDetermineRiskLevel:
    """Tests for LimitMonitor.determine_risk_level static method."""

    def test_risk_level_normal(self) -> None:
        assert LimitMonitor.determine_risk_level(Decimal("0.5")) == "normal"

    @pytest.mark.parametrize("ratio", [Decimal("0.8"), Decimal("0.85"), Decimal("0.89")])
    def test_risk_level_approaching(self, ratio: Decimal) -> None:
        assert LimitMonitor.determine_risk_level(ratio) == "approaching"

    @pytest.mark.parametrize("ratio", [Decimal("0.9"), Decimal("0.95"), Decimal("0.99")])
    def test_risk_level_critical(self, ratio: Decimal) -> None:
        assert LimitMonitor.determine_risk_level(ratio) == "critical"

    @pytest.mark.parametrize("ratio", [Decimal("1.0"), Decimal("1.5")])
    def test_risk_level_exceeded(self, ratio: Decimal) -> None:
        assert LimitMonitor.determine_risk_level(ratio) == "exceeded"


class TestLimitMonitorEvaluation:
    """Tests for monitor evaluation logic."""

    @staticmethod
    def _make_collector(limits, errors=None, services_failed=None):
        """Build a mock collector returning the given data."""
        collector = MagicMock()
        collector.collect_limits.return_value = LimitCollectionResult(
            limits=limits,
            errors=errors or [],
            services_failed=services_failed or [],
        )
        return collector

    def test_usage_ratio_calculation(self) -> None:
        collector = self._make_collector(
            limits=[
                {
                    "service_name": "compute",
                    "limit_name": "vm-standard-count",
                    "scope_type": "REGION",
                    "scope_value": "us-phoenix-1",
                    "limit_value": 100,
                    "current_usage": 80,
                },
            ]
        )
        monitor = LimitMonitor(collector=collector, skip_quota=True)
        result = monitor.monitor("tenant-1")

        assert len(result.limits) == 1
        status = result.limits[0]
        assert status.usage_ratio == Decimal("0.8000")
        assert status.risk_level == "approaching"

    def test_headroom_calculation(self) -> None:
        collector = self._make_collector(
            limits=[
                {
                    "service_name": "compute",
                    "limit_name": "vm-standard-count",
                    "scope_type": "REGION",
                    "scope_value": "us-phoenix-1",
                    "limit_value": 100,
                    "current_usage": 80,
                },
            ]
        )
        monitor = LimitMonitor(collector=collector, skip_quota=True)
        result = monitor.monitor("tenant-1")

        # Headroom is computed internally; verify via the status values
        status = result.limits[0]
        headroom = status.limit_value - status.current_usage
        assert headroom == Decimal("20")

    def test_partial_failure_handling(self) -> None:
        collector = self._make_collector(
            limits=[
                {
                    "service_name": "compute",
                    "limit_name": "vm-standard-count",
                    "scope_type": "REGION",
                    "scope_value": "us-phoenix-1",
                    "limit_value": 100,
                    "current_usage": 50,
                },
            ],
            errors=["Failed to collect limits for service network: timeout"],
            services_failed=["network"],
        )
        monitor = LimitMonitor(collector=collector, skip_quota=True)
        result = monitor.monitor("tenant-1")

        assert result.completeness == "partial"
        assert result.services_failed == ["network"]
        assert result.incomplete_reasons is not None
        assert len(result.incomplete_reasons) == 1
        # Successful limits are still present
        assert len(result.limits) == 1

    def test_complete_when_no_failures(self) -> None:
        collector = self._make_collector(
            limits=[
                {
                    "service_name": "compute",
                    "limit_name": "vm-standard-count",
                    "scope_type": "REGION",
                    "scope_value": "us-phoenix-1",
                    "limit_value": 100,
                    "current_usage": 50,
                },
            ]
        )
        monitor = LimitMonitor(collector=collector, skip_quota=True)
        result = monitor.monitor("tenant-1")

        assert result.completeness == "complete"
        assert result.services_failed is None
        assert result.incomplete_reasons is None

"""Unit tests for CostCollector (T022)."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.collectors.cost_collector import CostCollectionResult, CostCollector


def _usage_item(service: str, amount: float):
    """Create a mock OCI usage item."""
    return SimpleNamespace(service=service, computed_amount=amount)


def _mock_response(items):
    """Create a mock OCI response with a data.items list."""
    data = SimpleNamespace(items=items)
    return SimpleNamespace(data=data)


class TestSuccessfulCollection:
    """Mock OCI API, verify metrics returned."""

    @patch("src.collectors.cost_collector.get_oci_client")
    def test_successful_collection(self, mock_get_client):
        client = MagicMock()
        client.request_summarized_usages.return_value = _mock_response(
            [
                _usage_item("Compute", 5000.0),
                _usage_item("Storage", 3000.0),
            ]
        )
        mock_get_client.return_value = client

        collector = CostCollector()
        result = collector.collect_costs(
            tenant_id="ocid1.tenancy.oc1..test",
            period_from=date(2026, 3, 1),
            period_to=date(2026, 3, 31),
        )

        assert isinstance(result, CostCollectionResult)
        assert len(result.metrics) == 2
        assert result.errors == []
        assert result.missing_periods == []

        services = {m["dimension_value"] for m in result.metrics}
        assert "Compute" in services
        assert "Storage" in services


class TestPartialFailure:
    """Mock OCI to raise on one call (comparison), verify partial results."""

    @patch("src.collectors.cost_collector.get_oci_client")
    def test_partial_failure(self, mock_get_client):
        client = MagicMock()

        # First call succeeds, second call fails
        client.request_summarized_usages.side_effect = [
            _mock_response([_usage_item("Compute", 5000.0)]),
            Exception("OCI API timeout"),
        ]
        mock_get_client.return_value = client

        collector = CostCollector()
        result = collector.collect_costs(
            tenant_id="ocid1.tenancy.oc1..test",
            period_from=date(2026, 3, 1),
            period_to=date(2026, 3, 31),
            comparison_from=date(2026, 2, 1),
            comparison_to=date(2026, 2, 28),
        )

        # Should still have current-period metrics
        assert len(result.metrics) >= 1
        # Should report the failure
        assert len(result.errors) == 1
        assert len(result.missing_periods) == 1
        assert "2026-02-01" in result.missing_periods[0]


class TestTotalFailure:
    """Mock OCI to raise on all calls, verify empty result with errors."""

    @patch("src.collectors.cost_collector.get_oci_client")
    def test_total_failure(self, mock_get_client):
        client = MagicMock()
        client.request_summarized_usages.side_effect = Exception("Service unavailable")
        mock_get_client.return_value = client

        collector = CostCollector()
        result = collector.collect_costs(
            tenant_id="ocid1.tenancy.oc1..test",
            period_from=date(2026, 3, 1),
            period_to=date(2026, 3, 31),
            comparison_from=date(2026, 2, 1),
            comparison_to=date(2026, 2, 28),
        )

        assert result.metrics == []
        assert len(result.errors) == 2
        assert len(result.missing_periods) == 2

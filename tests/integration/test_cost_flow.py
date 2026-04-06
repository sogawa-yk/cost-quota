"""Integration test for the cost analysis flow (T023)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

from src.collectors.cost_collector import CostCollectionResult
from src.models.cost import CostSummary, Period
from src.services.cost_analyzer import CostAnalyzer


class TestCostAnalysisEndToEnd:
    """Create CostAnalyzer with mocked collector, run analyze(), verify full CostSummary."""

    def test_cost_analysis_end_to_end(self):
        # -- Arrange: build a realistic CostCollectionResult --
        metrics = [
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Compute",
                "cost_amount": 8000,
                "previous_cost_amount": 6000,
            },
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Storage",
                "cost_amount": 4000,
                "previous_cost_amount": 3500,
            },
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Network",
                "cost_amount": 2000,
                "previous_cost_amount": 2500,
            },
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Database",
                "cost_amount": 1000,
                "previous_cost_amount": 800,
            },
        ]

        mock_collector = MagicMock()
        mock_collector.collect_costs.return_value = CostCollectionResult(
            metrics=metrics,
            errors=[],
            missing_periods=[],
        )

        analyzer = CostAnalyzer(collector=mock_collector)

        period = Period.model_validate({"from": "2026-03-01", "to": "2026-03-31"})
        comparison = Period.model_validate({"from": "2026-02-01", "to": "2026-02-28"})

        # -- Act --
        summary = analyzer.analyze(
            tenant_id="ocid1.tenancy.oc1..integration-test",
            period=period,
            comparison_period=comparison,
        )

        # -- Assert: full CostSummary structure --
        assert isinstance(summary, CostSummary)

        # Totals
        assert summary.current_total == Decimal("15000")
        assert summary.previous_total == Decimal("12800")
        assert summary.delta == Decimal("2200")
        assert summary.currency == "USD"

        # Period
        assert summary.period.from_date == date(2026, 3, 1)
        assert summary.period.to_date == date(2026, 3, 31)
        assert summary.comparison_period is not None
        assert summary.comparison_period.from_date == date(2026, 2, 1)

        # Completeness
        assert summary.completeness == "complete"
        assert summary.missing_periods is None

        # Top drivers
        assert len(summary.top_drivers) == 4  # only 4 services provided
        # First driver should be Compute (delta=2000)
        assert summary.top_drivers[0].service == "Compute"
        assert summary.top_drivers[0].delta == Decimal("2000")

        # Verify all drivers have expected fields
        for driver in summary.top_drivers:
            assert driver.service is not None
            assert driver.delta is not None
            assert driver.current_amount is not None
            assert driver.previous_amount is not None

        # Verify collector was called with correct arguments
        mock_collector.collect_costs.assert_called_once_with(
            tenant_id="ocid1.tenancy.oc1..integration-test",
            period_from=date(2026, 3, 1),
            period_to=date(2026, 3, 31),
            comparison_from=date(2026, 2, 1),
            comparison_to=date(2026, 2, 28),
        )

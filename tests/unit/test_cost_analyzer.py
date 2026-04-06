"""Unit tests for CostAnalyzer (T021)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from src.collectors.cost_collector import CostCollectionResult
from src.models.cost import Period
from src.services.cost_analyzer import CostAnalyzer


def _make_period(from_: str, to_: str) -> Period:
    return Period.model_validate({"from": from_, "to": to_})


def _mock_collector(metrics, errors=None, missing_periods=None):
    """Return a CostCollector mock whose collect_costs returns the given data."""
    collector = MagicMock()
    collector.collect_costs.return_value = CostCollectionResult(
        metrics=metrics,
        errors=errors or [],
        missing_periods=missing_periods or [],
    )
    return collector


# -----------------------------------------------------------------------
# Tests
# -----------------------------------------------------------------------


class TestBasicCostDiffCalculation:
    """Given current=15000, previous=11000, verify delta=4000."""

    def test_basic_cost_diff(self):
        metrics = [
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Compute",
                "cost_amount": 15000,
                "previous_cost_amount": 11000,
            }
        ]
        collector = _mock_collector(metrics)
        analyzer = CostAnalyzer(collector=collector)

        period = _make_period("2026-03-01", "2026-03-31")
        comp = _make_period("2026-02-01", "2026-02-28")

        summary = analyzer.analyze("tenant-1", period, comparison_period=comp)

        assert summary.current_total == Decimal("15000")
        assert summary.previous_total == Decimal("11000")
        assert summary.delta == Decimal("4000")


class TestTopDriversExtraction:
    """Given metrics for 5 services, verify top 3 returned sorted by delta."""

    def test_top_drivers_sorted(self):
        services = [
            ("Compute", 5000, 3000),
            ("Storage", 4000, 3800),
            ("Network", 3000, 1000),
            ("Database", 2000, 1900),
            ("Analytics", 1000, 100),
        ]
        metrics = [
            {
                "dimension_type": "SERVICE",
                "dimension_value": svc,
                "cost_amount": cur,
                "previous_cost_amount": prev,
            }
            for svc, cur, prev in services
        ]
        collector = _mock_collector(metrics)
        analyzer = CostAnalyzer(collector=collector)

        period = _make_period("2026-03-01", "2026-03-31")
        comp = _make_period("2026-02-01", "2026-02-28")

        summary = analyzer.analyze("tenant-1", period, comparison_period=comp)

        # Top 3 by absolute delta: Compute(2000), Network(2000), Analytics(900)
        top3 = summary.top_drivers[:3]
        assert len(top3) == 3
        deltas = [d.delta for d in top3]
        # Verify sorted descending by absolute value
        assert all(abs(deltas[i]) >= abs(deltas[i + 1]) for i in range(len(deltas) - 1))


class TestDeltaRatioCalculation:
    """Given various current/previous amounts, verify ratios."""

    def test_ratio_positive(self):
        metrics = [
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Compute",
                "cost_amount": 200,
                "previous_cost_amount": 100,
            }
        ]
        collector = _mock_collector(metrics)
        analyzer = CostAnalyzer(collector=collector)

        enriched = analyzer._enrich_metrics(metrics)
        assert enriched[0]["delta_ratio"] == Decimal("1")  # (200-100)/100

    def test_ratio_negative(self):
        metrics = [
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Compute",
                "cost_amount": 50,
                "previous_cost_amount": 100,
            }
        ]
        collector = _mock_collector(metrics)
        analyzer = CostAnalyzer(collector=collector)

        enriched = analyzer._enrich_metrics(metrics)
        assert enriched[0]["delta_ratio"] == Decimal("-0.5")


class TestZeroPreviousCost:
    """When previous=0, delta_ratio should handle gracefully (None)."""

    def test_zero_previous(self):
        metrics = [
            {
                "dimension_type": "SERVICE",
                "dimension_value": "NewService",
                "cost_amount": 500,
                "previous_cost_amount": 0,
            }
        ]
        enriched = CostAnalyzer._enrich_metrics(metrics)

        assert enriched[0]["delta_amount"] == Decimal("500")
        assert enriched[0]["delta_ratio"] is None


class TestMissingPeriodHandling:
    """When collector returns missing_periods, verify completeness='partial'."""

    def test_partial_completeness(self):
        metrics = [
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Compute",
                "cost_amount": 100,
                "previous_cost_amount": None,
            }
        ]
        collector = _mock_collector(
            metrics,
            errors=["Failed to fetch usage for 2026-02-01 to 2026-02-28: timeout"],
            missing_periods=["2026-02-01 to 2026-02-28"],
        )
        analyzer = CostAnalyzer(collector=collector)

        period = _make_period("2026-03-01", "2026-03-31")
        summary = analyzer.analyze("tenant-1", period)

        assert summary.completeness == "partial"
        assert summary.missing_periods is not None
        assert len(summary.missing_periods) == 1


class TestEmptyMetrics:
    """When no metrics returned, verify empty summary."""

    def test_empty(self):
        collector = _mock_collector(metrics=[])
        analyzer = CostAnalyzer(collector=collector)

        period = _make_period("2026-03-01", "2026-03-31")
        summary = analyzer.analyze("tenant-1", period)

        assert summary.current_total == Decimal("0")
        assert summary.top_drivers == []
        assert summary.completeness == "complete"

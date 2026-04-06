"""T048: Unit tests for cost forecaster."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.services.cost_forecaster import CostForecaster


class TestCostForecaster:
    """Test the cost forecasting service."""

    def setup_method(self):
        self.forecaster = CostForecaster()

    def test_insufficient_data_returns_prediction_not_possible(self):
        """Fewer than 3 months -> prediction not possible."""
        result = self.forecaster.forecast([Decimal("1000"), Decimal("1100")])
        assert result["next_month_estimate"] is None
        assert result["confidence"] == "low"
        assert "予測不可" in result["note"]
        assert result["data_months_used"] == 2

    def test_empty_data_returns_prediction_not_possible(self):
        result = self.forecaster.forecast([])
        assert result["next_month_estimate"] is None
        assert result["data_months_used"] == 0

    def test_linear_increasing_trend(self):
        """Linearly increasing data should predict higher next month."""
        costs = [Decimal("1000"), Decimal("2000"), Decimal("3000"), Decimal("4000")]
        result = self.forecaster.forecast(costs)
        assert result["next_month_estimate"] is not None
        assert result["next_month_estimate"] > Decimal("4000")
        assert result["trend_direction"] == "increasing"
        assert result["confidence"] == "high"
        assert result["data_months_used"] == 4

    def test_stable_trend(self):
        """Stable data should predict similar value."""
        costs = [Decimal("1000"), Decimal("1000"), Decimal("1000"), Decimal("1000")]
        result = self.forecaster.forecast(costs)
        assert result["next_month_estimate"] is not None
        assert abs(result["next_month_estimate"] - Decimal("1000")) < Decimal("100")
        assert result["trend_direction"] == "stable"

    def test_decreasing_trend(self):
        """Decreasing data should predict lower next month."""
        costs = [Decimal("4000"), Decimal("3000"), Decimal("2000"), Decimal("1000")]
        result = self.forecaster.forecast(costs)
        assert result["next_month_estimate"] is not None
        assert result["next_month_estimate"] < Decimal("1000")
        assert result["trend_direction"] == "decreasing"

    def test_outlier_removal(self):
        """Outliers should be handled without distorting prediction."""
        # Mostly stable around 1000, one spike to 10000
        costs = [Decimal("1000"), Decimal("1050"), Decimal("10000"), Decimal("1000"), Decimal("1050")]
        result = self.forecaster.forecast(costs)
        assert result["next_month_estimate"] is not None
        # Should be close to 1000, not pulled toward 10000
        assert result["next_month_estimate"] < Decimal("3000")

    def test_note_indicates_reference_value(self):
        """Note must indicate this is a reference value."""
        costs = [Decimal("1000"), Decimal("2000"), Decimal("3000")]
        result = self.forecaster.forecast(costs)
        assert "参考値" in result["note"]

    def test_non_negative_prediction(self):
        """Prediction should never be negative."""
        costs = [Decimal("100"), Decimal("50"), Decimal("10")]
        result = self.forecaster.forecast(costs)
        assert result["next_month_estimate"] is not None
        assert result["next_month_estimate"] >= Decimal("0")

    def test_confidence_levels(self):
        """Verify R² maps to correct confidence levels."""
        assert CostForecaster._r_squared_to_confidence(0.8) == "high"
        assert CostForecaster._r_squared_to_confidence(0.7) == "high"
        assert CostForecaster._r_squared_to_confidence(0.5) == "medium"
        assert CostForecaster._r_squared_to_confidence(0.4) == "medium"
        assert CostForecaster._r_squared_to_confidence(0.3) == "low"
        assert CostForecaster._r_squared_to_confidence(0.0) == "low"

    def test_three_months_minimum(self):
        """Exactly 3 months should work."""
        costs = [Decimal("1000"), Decimal("1500"), Decimal("2000")]
        result = self.forecaster.forecast(costs)
        assert result["next_month_estimate"] is not None
        assert result["data_months_used"] == 3

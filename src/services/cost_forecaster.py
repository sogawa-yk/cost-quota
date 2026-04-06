"""T050-T052: Cost forecasting service using linear regression."""

from __future__ import annotations

from decimal import Decimal
from typing import List, Optional, Tuple

import numpy as np

from src.observability import get_logger

logger = get_logger(__name__)

# Minimum months required for prediction
MIN_DATA_MONTHS = 3


class CostForecaster:
    """Forecasts next month's cost using linear regression on historical data."""

    def forecast(self, monthly_costs: List[Decimal]) -> dict:
        """Generate a cost forecast from historical monthly costs.

        Args:
            monthly_costs: List of monthly cost totals, oldest first.

        Returns:
            Dict with next_month_estimate, confidence, note, trend_direction, data_months_used.
            Returns a "prediction not possible" result if fewer than MIN_DATA_MONTHS.
        """
        data_months = len(monthly_costs)

        if data_months < MIN_DATA_MONTHS:
            return {
                "next_month_estimate": None,
                "confidence": "low",
                "note": f"予測不可: データが{data_months}ヶ月分しかありません（最低{MIN_DATA_MONTHS}ヶ月必要）",
                "trend_direction": "unknown",
                "data_months_used": data_months,
            }

        # Convert to float for numpy
        values = [float(c) for c in monthly_costs]

        # Remove outliers using IQR method
        cleaned = self._remove_outliers_iqr(values)

        if len(cleaned) < MIN_DATA_MONTHS:
            # If too many outliers removed, fall back to original data
            cleaned = values

        # Linear regression
        estimate, r_squared = self._linear_regression_predict(cleaned)

        # Ensure non-negative
        estimate = max(0.0, estimate)

        # Determine confidence from R²
        confidence = self._r_squared_to_confidence(r_squared)

        # Determine trend direction
        trend = self._determine_trend(cleaned)

        return {
            "next_month_estimate": Decimal(str(round(estimate, 2))),
            "confidence": confidence,
            "note": "参考値です。急なイベントや一時的な変動は反映しきれない可能性があります",
            "trend_direction": trend,
            "data_months_used": data_months,
        }

    @staticmethod
    def _remove_outliers_iqr(values: List[float]) -> List[float]:
        """Remove outliers using the IQR (Interquartile Range) method."""
        if len(values) < 4:
            return values

        arr = np.array(values)
        q1 = np.percentile(arr, 25)
        q3 = np.percentile(arr, 75)
        iqr = q3 - q1

        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr

        return [v for v in values if lower_bound <= v <= upper_bound]

    @staticmethod
    def _linear_regression_predict(values: List[float]) -> Tuple[float, float]:
        """Perform linear regression and predict next value.

        Returns:
            Tuple of (predicted_next_value, r_squared).
        """
        n = len(values)
        x = np.arange(n, dtype=float)
        y = np.array(values, dtype=float)

        # Least squares: y = mx + b
        x_mean = x.mean()
        y_mean = y.mean()

        ss_xy = np.sum((x - x_mean) * (y - y_mean))
        ss_xx = np.sum((x - x_mean) ** 2)

        if ss_xx == 0:
            return float(y_mean), 0.0

        m = ss_xy / ss_xx
        b = y_mean - m * x_mean

        # Predict next month (index = n)
        predicted = m * n + b

        # Calculate R²
        y_pred = m * x + b
        ss_res = np.sum((y - y_pred) ** 2)
        ss_tot = np.sum((y - y_mean) ** 2)

        r_squared = 1.0 - (ss_res / ss_tot) if ss_tot != 0 else 0.0
        r_squared = max(0.0, r_squared)  # Clamp to non-negative

        return float(predicted), float(r_squared)

    @staticmethod
    def _r_squared_to_confidence(r_squared: float) -> str:
        """Convert R² value to confidence level."""
        if r_squared >= 0.7:
            return "high"
        elif r_squared >= 0.4:
            return "medium"
        return "low"

    @staticmethod
    def _determine_trend(values: List[float]) -> str:
        """Determine trend direction from recent values."""
        if len(values) < 2:
            return "stable"

        # Compare last 3 values (or all if fewer)
        recent = values[-min(3, len(values)) :]
        if len(recent) < 2:
            return "stable"

        diffs = [recent[i + 1] - recent[i] for i in range(len(recent) - 1)]
        avg_diff = sum(diffs) / len(diffs)

        # Use a 5% threshold relative to the last value
        threshold = abs(recent[-1]) * 0.05 if recent[-1] != 0 else 1.0

        if avg_diff > threshold:
            return "increasing"
        elif avg_diff < -threshold:
            return "decreasing"
        return "stable"

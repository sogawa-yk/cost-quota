"""Pydantic models for cost analysis and forecast."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class Period(BaseModel):
    """Date range for cost analysis."""

    from_date: date = Field(alias="from")
    to_date: date = Field(alias="to")
    model_config = {"populate_by_name": True}


class CostDriver(BaseModel):
    """A service-level cost change driver."""

    service: str
    delta: Decimal
    current_amount: Decimal = Decimal("0")
    previous_amount: Decimal = Decimal("0")


class CostSummary(BaseModel):
    """Aggregated cost analysis result."""

    current_total: Decimal
    previous_total: Optional[Decimal] = None
    delta: Optional[Decimal] = None
    currency: str = "USD"
    top_drivers: List[CostDriver] = []
    period: Period
    comparison_period: Optional[Period] = None
    completeness: str = "complete"  # "complete" / "partial"
    missing_periods: Optional[List[str]] = None


class CostForecast(BaseModel):
    """Simple cost forecast based on historical trends."""

    next_month_estimate: Decimal
    confidence: str  # "high" / "medium" / "low"
    note: str  # Must state this is a reference value
    trend_direction: str  # "increasing" / "stable" / "decreasing"
    data_months_used: int

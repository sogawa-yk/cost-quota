"""Pydantic models for limit monitoring."""

from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel


class LimitRiskLevel(str, Enum):
    """Risk level classification for service limits."""

    NORMAL = "normal"
    APPROACHING = "approaching"  # >= 80%
    CRITICAL = "critical"        # >= 90%
    EXCEEDED = "exceeded"        # >= 100%


class LimitStatus(BaseModel):
    """Status of an individual service limit."""

    service_name: str
    limit_name: str
    scope_type: str  # "AD" / "REGION" / "GLOBAL"
    scope_value: str
    current_usage: Decimal
    limit_value: Decimal
    usage_ratio: Decimal
    risk_level: str  # from LimitRiskLevel
    trend_direction: Optional[str] = None  # "increasing" / "stable" / "decreasing"


class LimitMonitorResult(BaseModel):
    """Aggregated result of limit monitoring across services."""

    limits: List[LimitStatus] = []
    completeness: str = "complete"
    incomplete_reasons: Optional[List[str]] = None
    services_failed: Optional[List[str]] = None

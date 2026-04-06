from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class InventorySignals(BaseModel):
    created_at_old: bool = False  # Resource created > 90 days ago
    no_recent_change: bool = False
    stopped_or_idle: bool = False
    few_dependencies: bool = False
    low_usage_signal: Optional[bool] = None  # None if not provided
    relatively_high_cost: bool = False


class ScoringBreakdown(BaseModel):
    created_at_old_points: int = 0
    no_recent_change_points: int = 0
    stopped_or_idle_points: int = 0
    few_dependencies_points: int = 0
    low_usage_signal_points: int = 0
    relatively_high_cost_points: int = 0
    total: int = 0


class InventoryCandidate(BaseModel):
    resource_id: str
    resource_type: str
    cleanup_score: int = Field(ge=0, le=100)  # 0-100
    confidence: str  # "high" / "medium" / "low"
    signals: InventorySignals
    scoring_breakdown: ScoringBreakdown


class CleanupEvaluationResult(BaseModel):
    candidates: List[InventoryCandidate] = []
    total_evaluated: int = 0
    completeness: str = "complete"
    incomplete_reasons: Optional[List[str]] = None

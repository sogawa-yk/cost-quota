from __future__ import annotations

from typing import Tuple

from src.models.cleanup import InventorySignals, ScoringBreakdown

CLEANUP_WEIGHTS = {
    "created_at_old": 20,
    "no_recent_change": 20,
    "stopped_or_idle": 25,
    "few_dependencies": 10,
    "low_usage_signal": 15,
    "relatively_high_cost": 10,
}


class CleanupScorer:
    """Scoring engine for cleanup candidate evaluation.

    Uses fixed weights from research.md section 4 to produce a 0-100
    cleanup score based on inventory signals.
    """

    def calculate_cleanup_score(
        self, signals: InventorySignals
    ) -> Tuple[int, ScoringBreakdown]:
        """Calculate cleanup score from signals. Returns (score, breakdown)."""
        breakdown = ScoringBreakdown()
        total = 0

        if signals.created_at_old:
            breakdown.created_at_old_points = CLEANUP_WEIGHTS["created_at_old"]
            total += breakdown.created_at_old_points

        if signals.no_recent_change:
            breakdown.no_recent_change_points = CLEANUP_WEIGHTS["no_recent_change"]
            total += breakdown.no_recent_change_points

        if signals.stopped_or_idle:
            breakdown.stopped_or_idle_points = CLEANUP_WEIGHTS["stopped_or_idle"]
            total += breakdown.stopped_or_idle_points

        if signals.few_dependencies:
            breakdown.few_dependencies_points = CLEANUP_WEIGHTS["few_dependencies"]
            total += breakdown.few_dependencies_points

        if signals.low_usage_signal is True:  # Only add if explicitly True (not None)
            breakdown.low_usage_signal_points = CLEANUP_WEIGHTS["low_usage_signal"]
            total += breakdown.low_usage_signal_points

        if signals.relatively_high_cost:
            breakdown.relatively_high_cost_points = CLEANUP_WEIGHTS[
                "relatively_high_cost"
            ]
            total += breakdown.relatively_high_cost_points

        # Clip to 0-100
        score = max(0, min(100, total))
        breakdown.total = score
        return score, breakdown

    def calculate_confidence(self, signals: InventorySignals) -> str:
        """Calculate confidence based on number of provided signals.

        Signals that are always provided (bool with default) count as
        provided.  ``low_usage_signal`` only counts when it is not
        ``None``.
        """
        total_signals = 6
        provided = sum(
            [
                True,  # created_at_old always provided
                True,  # no_recent_change always provided
                True,  # stopped_or_idle always provided
                True,  # few_dependencies always provided
                signals.low_usage_signal is not None,
                True,  # relatively_high_cost always provided
            ]
        )
        ratio = provided / total_signals
        if ratio >= 0.8:
            return "high"
        elif ratio >= 0.5:
            return "medium"
        return "low"


class PriorityScorer:
    """Calculate priority scores for issues based on type-specific rules."""

    def score_cost_spike(
        self,
        delta_ratio: float,
        delta_amount: float,
        is_trending_up: bool = False,
        is_critical_service: bool = False,
    ) -> int:
        score = 0
        if delta_ratio > 0.5:
            score += 40
        elif delta_ratio > 0.3:
            score += 25
        if delta_amount > 1000:
            score += 30
        elif delta_amount > 500:
            score += 15
        if is_trending_up:
            score += 15
        if is_critical_service:
            score += 15
        return min(100, max(0, score))

    def score_limit_exhaustion(
        self,
        usage_ratio: float,
        is_trending_up: bool = False,
        is_critical_service: bool = False,
    ) -> int:
        score = 0
        if usage_ratio >= 1.0:
            score += 50
        elif usage_ratio >= 0.9:
            score += 40
        elif usage_ratio >= 0.8:
            score += 25
        if is_trending_up:
            score += 20
        if is_critical_service:
            score += 15
        return min(100, max(0, score))

    def score_cleanup_candidate(self, cleanup_score: int) -> int:
        """Cleanup candidates use their cleanup score directly."""
        return min(100, max(0, cleanup_score))

    @staticmethod
    def score_to_priority(score: int) -> str:
        if score >= 70:
            return "high"
        elif score >= 40:
            return "medium"
        return "low"

    @staticmethod
    def score_to_severity(score: int) -> str:
        if score >= 70:
            return "high"
        elif score >= 40:
            return "medium"
        return "low"

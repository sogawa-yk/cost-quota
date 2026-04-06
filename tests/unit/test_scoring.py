from __future__ import annotations

import pytest

from src.models.cleanup import InventorySignals, ScoringBreakdown
from src.services.scoring import CLEANUP_WEIGHTS, CleanupScorer


@pytest.fixture
def scorer() -> CleanupScorer:
    return CleanupScorer()


class TestCleanupScorer:
    def test_each_signal_weight(self, scorer: CleanupScorer) -> None:
        """Test each signal gives correct points individually."""
        signal_field_to_breakdown = {
            "created_at_old": "created_at_old_points",
            "no_recent_change": "no_recent_change_points",
            "stopped_or_idle": "stopped_or_idle_points",
            "few_dependencies": "few_dependencies_points",
            "relatively_high_cost": "relatively_high_cost_points",
        }
        for signal_name, breakdown_field in signal_field_to_breakdown.items():
            signals = InventorySignals(**{signal_name: True})
            score, breakdown = scorer.calculate_cleanup_score(signals)
            assert score == CLEANUP_WEIGHTS[signal_name], (
                f"{signal_name} should give {CLEANUP_WEIGHTS[signal_name]} points"
            )
            assert getattr(breakdown, breakdown_field) == CLEANUP_WEIGHTS[signal_name]
            assert breakdown.total == score

    def test_low_usage_signal_none_excluded(self, scorer: CleanupScorer) -> None:
        """low_usage_signal=None gives 0 points."""
        signals = InventorySignals(low_usage_signal=None)
        score, breakdown = scorer.calculate_cleanup_score(signals)
        assert breakdown.low_usage_signal_points == 0
        assert score == 0

    def test_low_usage_signal_false_excluded(self, scorer: CleanupScorer) -> None:
        """low_usage_signal=False gives 0 points."""
        signals = InventorySignals(low_usage_signal=False)
        score, breakdown = scorer.calculate_cleanup_score(signals)
        assert breakdown.low_usage_signal_points == 0
        assert score == 0

    def test_low_usage_signal_true_included(self, scorer: CleanupScorer) -> None:
        """low_usage_signal=True gives 15 points."""
        signals = InventorySignals(low_usage_signal=True)
        score, breakdown = scorer.calculate_cleanup_score(signals)
        assert breakdown.low_usage_signal_points == 15
        assert score == 15

    def test_score_clipping_max(self, scorer: CleanupScorer) -> None:
        """Even if somehow > 100, clipped to 100."""
        # All signals true gives exactly 100, so score should be 100
        signals = InventorySignals(
            created_at_old=True,
            no_recent_change=True,
            stopped_or_idle=True,
            few_dependencies=True,
            low_usage_signal=True,
            relatively_high_cost=True,
        )
        score, breakdown = scorer.calculate_cleanup_score(signals)
        assert score == 100
        assert score <= 100

    def test_score_clipping_min(self, scorer: CleanupScorer) -> None:
        """Never below 0."""
        signals = InventorySignals()
        score, breakdown = scorer.calculate_cleanup_score(signals)
        assert score == 0
        assert score >= 0

    def test_full_breakdown_returned(self, scorer: CleanupScorer) -> None:
        """Verify ScoringBreakdown fields match expected values."""
        signals = InventorySignals(
            created_at_old=True,
            no_recent_change=True,
            stopped_or_idle=True,
            few_dependencies=True,
            low_usage_signal=True,
            relatively_high_cost=True,
        )
        score, breakdown = scorer.calculate_cleanup_score(signals)
        assert isinstance(breakdown, ScoringBreakdown)
        assert breakdown.created_at_old_points == 20
        assert breakdown.no_recent_change_points == 20
        assert breakdown.stopped_or_idle_points == 25
        assert breakdown.few_dependencies_points == 10
        assert breakdown.low_usage_signal_points == 15
        assert breakdown.relatively_high_cost_points == 10
        assert breakdown.total == 100


class TestConfidence:
    def test_confidence_high_all_provided(self, scorer: CleanupScorer) -> None:
        """6/6 signals -> 'high'."""
        signals = InventorySignals(low_usage_signal=True)
        assert scorer.calculate_confidence(signals) == "high"

    def test_confidence_high_5_of_6(self, scorer: CleanupScorer) -> None:
        """5/6 signals (low_usage_signal=None) -> 0.83 >= 0.8 -> 'high'."""
        signals = InventorySignals(low_usage_signal=None)
        assert scorer.calculate_confidence(signals) == "high"

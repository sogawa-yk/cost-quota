"""T054: Unit tests for priority scoring."""

from __future__ import annotations

import pytest

from src.services.scoring import PriorityScorer


class TestPriorityScorer:
    """Test priority scoring rules per research.md §5."""

    def setup_method(self):
        self.scorer = PriorityScorer()

    # cost_spike scoring
    def test_cost_spike_high_delta_ratio(self):
        score = self.scorer.score_cost_spike(delta_ratio=0.6, delta_amount=200)
        assert score >= 40  # delta_ratio > 50% = +40

    def test_cost_spike_medium_delta_ratio(self):
        score = self.scorer.score_cost_spike(delta_ratio=0.35, delta_amount=200)
        assert score >= 25  # delta_ratio > 30% = +25

    def test_cost_spike_high_amount(self):
        score = self.scorer.score_cost_spike(delta_ratio=0.1, delta_amount=1500)
        assert score >= 30  # delta_amount > 1000 = +30

    def test_cost_spike_medium_amount(self):
        score = self.scorer.score_cost_spike(delta_ratio=0.1, delta_amount=700)
        assert score >= 15  # delta_amount > 500 = +15

    def test_cost_spike_with_trend(self):
        base = self.scorer.score_cost_spike(delta_ratio=0.6, delta_amount=1500)
        with_trend = self.scorer.score_cost_spike(delta_ratio=0.6, delta_amount=1500, is_trending_up=True)
        assert with_trend >= base  # Trend adds points

    def test_cost_spike_max_100(self):
        score = self.scorer.score_cost_spike(
            delta_ratio=0.6, delta_amount=1500, is_trending_up=True, is_critical_service=True
        )
        assert score <= 100

    # limit_near_exhaustion scoring
    def test_limit_exceeded(self):
        score = self.scorer.score_limit_exhaustion(usage_ratio=1.0)
        assert score >= 50

    def test_limit_critical(self):
        score = self.scorer.score_limit_exhaustion(usage_ratio=0.95)
        assert score >= 40

    def test_limit_approaching(self):
        score = self.scorer.score_limit_exhaustion(usage_ratio=0.85)
        assert score >= 25

    def test_limit_below_threshold(self):
        score = self.scorer.score_limit_exhaustion(usage_ratio=0.5)
        assert score == 0

    # cleanup_candidate scoring
    def test_cleanup_score_passthrough(self):
        assert self.scorer.score_cleanup_candidate(75) == 75
        assert self.scorer.score_cleanup_candidate(0) == 0
        assert self.scorer.score_cleanup_candidate(100) == 100

    # Priority/severity mapping
    def test_score_to_priority_high(self):
        assert PriorityScorer.score_to_priority(70) == "high"
        assert PriorityScorer.score_to_priority(100) == "high"

    def test_score_to_priority_medium(self):
        assert PriorityScorer.score_to_priority(40) == "medium"
        assert PriorityScorer.score_to_priority(69) == "medium"

    def test_score_to_priority_low(self):
        assert PriorityScorer.score_to_priority(0) == "low"
        assert PriorityScorer.score_to_priority(39) == "low"

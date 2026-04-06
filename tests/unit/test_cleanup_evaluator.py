from __future__ import annotations

import pytest

from src.services.cleanup_evaluator import CleanupEvaluator


@pytest.fixture
def evaluator() -> CleanupEvaluator:
    return CleanupEvaluator()


class TestCleanupEvaluator:
    def test_all_signals_true(self, evaluator: CleanupEvaluator) -> None:
        """All signals true -> score = 100 (20+20+25+10+15+10)."""
        resources = [
            {
                "resource_id": "ocid1.instance.oc1..aaa",
                "resource_type": "compute",
                "signals": {
                    "created_at_old": True,
                    "no_recent_change": True,
                    "stopped_or_idle": True,
                    "few_dependencies": True,
                    "low_usage_signal": True,
                    "relatively_high_cost": True,
                },
            }
        ]
        result = evaluator.evaluate(resources)
        assert len(result.candidates) == 1
        assert result.candidates[0].cleanup_score == 100
        assert result.total_evaluated == 1
        assert result.completeness == "complete"

    def test_no_signals(self, evaluator: CleanupEvaluator) -> None:
        """All false -> score = 0."""
        resources = [
            {
                "resource_id": "ocid1.instance.oc1..bbb",
                "resource_type": "compute",
                "signals": {
                    "created_at_old": False,
                    "no_recent_change": False,
                    "stopped_or_idle": False,
                    "few_dependencies": False,
                    "low_usage_signal": False,
                    "relatively_high_cost": False,
                },
            }
        ]
        result = evaluator.evaluate(resources)
        assert len(result.candidates) == 1
        assert result.candidates[0].cleanup_score == 0

    def test_partial_signals(self, evaluator: CleanupEvaluator) -> None:
        """created_at_old + stopped_or_idle -> score = 45."""
        resources = [
            {
                "resource_id": "ocid1.instance.oc1..ccc",
                "resource_type": "compute",
                "signals": {
                    "created_at_old": True,
                    "stopped_or_idle": True,
                },
            }
        ]
        result = evaluator.evaluate(resources)
        assert result.candidates[0].cleanup_score == 45

    def test_confidence_high(self, evaluator: CleanupEvaluator) -> None:
        """All signals provided (low_usage_signal not None) -> 'high'."""
        resources = [
            {
                "resource_id": "ocid1.instance.oc1..ddd",
                "resource_type": "compute",
                "signals": {
                    "created_at_old": True,
                    "no_recent_change": True,
                    "stopped_or_idle": True,
                    "few_dependencies": True,
                    "low_usage_signal": True,
                    "relatively_high_cost": True,
                },
            }
        ]
        result = evaluator.evaluate(resources)
        assert result.candidates[0].confidence == "high"

    def test_confidence_when_low_usage_signal_missing(
        self, evaluator: CleanupEvaluator
    ) -> None:
        """low_usage_signal=None -> 5/6 = 0.83 which is >= 0.8 so 'high'."""
        resources = [
            {
                "resource_id": "ocid1.instance.oc1..eee",
                "resource_type": "compute",
                "signals": {
                    "created_at_old": True,
                    "no_recent_change": True,
                    "stopped_or_idle": True,
                    "few_dependencies": True,
                    "low_usage_signal": None,
                    "relatively_high_cost": True,
                },
            }
        ]
        result = evaluator.evaluate(resources)
        assert result.candidates[0].confidence == "high"

    def test_multiple_resources_sorted_by_score(
        self, evaluator: CleanupEvaluator
    ) -> None:
        """Multiple resources sorted descending by score."""
        resources = [
            {
                "resource_id": "low-score",
                "resource_type": "compute",
                "signals": {"created_at_old": True},  # score = 20
            },
            {
                "resource_id": "high-score",
                "resource_type": "compute",
                "signals": {
                    "created_at_old": True,
                    "stopped_or_idle": True,
                    "no_recent_change": True,
                },  # score = 65
            },
            {
                "resource_id": "mid-score",
                "resource_type": "compute",
                "signals": {
                    "created_at_old": True,
                    "stopped_or_idle": True,
                },  # score = 45
            },
        ]
        result = evaluator.evaluate(resources)
        assert len(result.candidates) == 3
        assert result.candidates[0].resource_id == "high-score"
        assert result.candidates[0].cleanup_score == 65
        assert result.candidates[1].resource_id == "mid-score"
        assert result.candidates[1].cleanup_score == 45
        assert result.candidates[2].resource_id == "low-score"
        assert result.candidates[2].cleanup_score == 20

    def test_ri_data_insufficient(self, evaluator: CleanupEvaluator) -> None:
        """Empty input -> 0 candidates, completeness='complete'."""
        result = evaluator.evaluate([])
        assert len(result.candidates) == 0
        assert result.total_evaluated == 0
        assert result.completeness == "complete"
        assert result.incomplete_reasons is None

    def test_invalid_resource_data(self, evaluator: CleanupEvaluator) -> None:
        """Bad data -> partial completeness with error."""
        resources = [
            {
                # Missing resource_id and resource_type
                "signals": {"created_at_old": True},
            }
        ]
        result = evaluator.evaluate(resources)
        assert result.completeness == "partial"
        assert result.incomplete_reasons is not None
        assert len(result.incomplete_reasons) == 1
        assert result.total_evaluated == 0

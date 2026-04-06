from __future__ import annotations

from src.services.cleanup_evaluator import CleanupEvaluator


class TestCleanupEvaluationEndToEnd:
    def test_cleanup_evaluation_end_to_end(self) -> None:
        """Create evaluator, pass sample resource list, verify sorted
        candidates with scores and breakdowns."""
        evaluator = CleanupEvaluator()

        resources = [
            {
                "resource_id": "ocid1.instance.oc1..idle-old",
                "resource_type": "compute",
                "signals": {
                    "created_at_old": True,
                    "no_recent_change": True,
                    "stopped_or_idle": True,
                    "few_dependencies": True,
                    "low_usage_signal": True,
                    "relatively_high_cost": True,
                },
            },
            {
                "resource_id": "ocid1.instance.oc1..active-new",
                "resource_type": "compute",
                "signals": {
                    "created_at_old": False,
                    "no_recent_change": False,
                    "stopped_or_idle": False,
                    "few_dependencies": False,
                    "low_usage_signal": False,
                    "relatively_high_cost": False,
                },
            },
            {
                "resource_id": "ocid1.database.oc1..stale-db",
                "resource_type": "database",
                "signals": {
                    "created_at_old": True,
                    "no_recent_change": True,
                    "stopped_or_idle": False,
                    "few_dependencies": False,
                    "low_usage_signal": None,
                    "relatively_high_cost": True,
                },
            },
        ]

        result = evaluator.evaluate(resources)

        # All resources evaluated successfully
        assert result.total_evaluated == 3
        assert result.completeness == "complete"
        assert result.incomplete_reasons is None

        # Candidates sorted by score descending
        assert len(result.candidates) == 3
        scores = [c.cleanup_score for c in result.candidates]
        assert scores == sorted(scores, reverse=True)

        # Highest: all signals true -> 100
        top = result.candidates[0]
        assert top.resource_id == "ocid1.instance.oc1..idle-old"
        assert top.cleanup_score == 100
        assert top.confidence == "high"
        assert top.scoring_breakdown.total == 100
        assert top.scoring_breakdown.created_at_old_points == 20
        assert top.scoring_breakdown.no_recent_change_points == 20
        assert top.scoring_breakdown.stopped_or_idle_points == 25
        assert top.scoring_breakdown.few_dependencies_points == 10
        assert top.scoring_breakdown.low_usage_signal_points == 15
        assert top.scoring_breakdown.relatively_high_cost_points == 10

        # Middle: stale DB with partial signals -> 50 (20+20+10)
        mid = result.candidates[1]
        assert mid.resource_id == "ocid1.database.oc1..stale-db"
        assert mid.cleanup_score == 50
        assert mid.confidence == "high"  # 5/6 = 0.83 >= 0.8

        # Lowest: no signals -> 0
        bottom = result.candidates[2]
        assert bottom.resource_id == "ocid1.instance.oc1..active-new"
        assert bottom.cleanup_score == 0
        assert bottom.confidence == "high"  # all signals provided (6/6)

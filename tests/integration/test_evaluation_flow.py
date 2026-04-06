"""T055: Integration test for full evaluation flow."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from src.models.cost import CostSummary, CostDriver, Period
from src.models.limit import LimitStatus, LimitMonitorResult
from src.models.cleanup import InventoryCandidate, InventorySignals, ScoringBreakdown, CleanupEvaluationResult
from src.services.evaluation_orchestrator import EvaluationOrchestrator


class TestEvaluationFlow:
    """Test the full evaluation orchestration flow."""

    def test_full_evaluation_all_focus(self):
        """Test cost → limit → cleanup → issue generation → ranking."""
        # Mock cost analyzer
        mock_cost = MagicMock()
        mock_cost.analyze.return_value = CostSummary(
            current_total=Decimal("15000"),
            previous_total=Decimal("11000"),
            delta=Decimal("4000"),
            period=Period(**{"from": "2026-03-01", "to": "2026-03-31"}),
            top_drivers=[
                CostDriver(service="Compute", delta=Decimal("2500"),
                           current_amount=Decimal("8000"), previous_amount=Decimal("5500")),
            ],
        )

        # Mock limit monitor
        mock_limit = MagicMock()
        mock_limit.monitor.return_value = LimitMonitorResult(
            limits=[
                LimitStatus(
                    service_name="Compute",
                    limit_name="VM.Standard.E4.Flex",
                    scope_type="REGION",
                    scope_value="ap-tokyo-1",
                    current_usage=Decimal("92"),
                    limit_value=Decimal("100"),
                    usage_ratio=Decimal("0.92"),
                    risk_level="critical",
                )
            ]
        )

        # Mock cleanup evaluator
        mock_cleanup = MagicMock()
        mock_cleanup.evaluate.return_value = CleanupEvaluationResult(
            candidates=[
                InventoryCandidate(
                    resource_id="ocid1.instance.oc1..old",
                    resource_type="compute.instance",
                    cleanup_score=65,
                    confidence="high",
                    signals=InventorySignals(created_at_old=True, no_recent_change=True, stopped_or_idle=True),
                    scoring_breakdown=ScoringBreakdown(total=65),
                )
            ],
            total_evaluated=1,
        )

        orchestrator = EvaluationOrchestrator(
            cost_analyzer=mock_cost,
            limit_monitor=mock_limit,
            cleanup_evaluator=mock_cleanup,
        )

        result = orchestrator.evaluate(
            tenant_id="ocid1.tenancy.oc1..example",
            period_from="2026-03-01",
            period_to="2026-03-31",
            ri_resources=[{"resource_id": "x", "resource_type": "y", "signals": {}}],
        )

        assert "issues" in result
        assert "summary" in result
        assert result["summary"]["completeness"] == "complete"
        assert result["summary"]["issue_count"] >= 2  # At least cost + limit
        assert "cost" in result["summary"]["focus_evaluated"]
        assert "limits" in result["summary"]["focus_evaluated"]
        assert "cleanup" in result["summary"]["focus_evaluated"]

        # Issues should be sorted by priority_score descending
        scores = [i["priority_score"] for i in result["issues"]]
        assert scores == sorted(scores, reverse=True)

    def test_partial_failure_cost(self):
        """When cost analysis fails, limit and cleanup should still work."""
        mock_cost = MagicMock()
        mock_cost.analyze.side_effect = Exception("OCI API error")

        mock_limit = MagicMock()
        mock_limit.monitor.return_value = LimitMonitorResult(limits=[])

        mock_cleanup = MagicMock()
        mock_cleanup.evaluate.return_value = CleanupEvaluationResult(candidates=[], total_evaluated=0)

        orchestrator = EvaluationOrchestrator(
            cost_analyzer=mock_cost,
            limit_monitor=mock_limit,
            cleanup_evaluator=mock_cleanup,
        )

        result = orchestrator.evaluate(
            tenant_id="ocid1.tenancy.oc1..example",
            period_from="2026-03-01",
            period_to="2026-03-31",
        )

        assert result["summary"]["completeness"] == "partial"
        assert "cost" not in result["summary"]["focus_evaluated"]
        assert "limits" in result["summary"]["focus_evaluated"]
        assert result["summary"]["incomplete_reasons"] is not None

    def test_selective_focus(self):
        """Only evaluate specified focus areas."""
        mock_cost = MagicMock()
        mock_cost.analyze.return_value = CostSummary(
            current_total=Decimal("1000"),
            previous_total=Decimal("1000"),
            delta=Decimal("0"),
            period=Period(**{"from": "2026-03-01", "to": "2026-03-31"}),
            top_drivers=[],
        )

        orchestrator = EvaluationOrchestrator(cost_analyzer=mock_cost)

        result = orchestrator.evaluate(
            tenant_id="ocid1.tenancy.oc1..example",
            period_from="2026-03-01",
            period_to="2026-03-31",
            focus=["cost"],
        )

        assert "cost" in result["summary"]["focus_evaluated"]
        assert "limits" not in result["summary"]["focus_evaluated"]
        assert "cleanup" not in result["summary"]["focus_evaluated"]

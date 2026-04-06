"""T053: Unit tests for issue generator."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.models.cost import CostSummary, CostDriver, Period
from src.models.limit import LimitStatus
from src.models.cleanup import InventoryCandidate, InventorySignals, ScoringBreakdown
from src.services.issue_generator import IssueGenerator


class TestIssueGenerator:
    """Test issue generation from analysis results."""

    def setup_method(self):
        self.generator = IssueGenerator()

    def test_generate_cost_spike_issue(self):
        """Large delta ratio should generate cost_spike issue."""
        summary = CostSummary(
            current_total=Decimal("15000"),
            previous_total=Decimal("10000"),
            delta=Decimal("5000"),
            period=Period(**{"from": "2026-03-01", "to": "2026-03-31"}),
            top_drivers=[
                CostDriver(
                    service="Compute",
                    delta=Decimal("3000"),
                    current_amount=Decimal("8000"),
                    previous_amount=Decimal("5000"),
                )
            ],
        )
        issues = self.generator.generate_cost_issues(summary)
        assert len(issues) >= 1
        assert issues[0].issue_type == "cost_spike"
        assert issues[0].priority_score > 0
        assert len(issues[0].main_evidence) > 0
        assert issues[0].cost_impact is not None

    def test_generate_limit_issue(self):
        """High usage ratio should generate limit_near_exhaustion issue."""
        limits = [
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
        issues = self.generator.generate_limit_issues(limits)
        assert len(issues) == 1
        assert issues[0].issue_type == "limit_near_exhaustion"
        assert issues[0].limit_impact is not None
        assert issues[0].limit_impact.risk_level == "critical"

    def test_normal_limit_generates_no_issue(self):
        """Normal risk level should not generate an issue."""
        limits = [
            LimitStatus(
                service_name="Compute",
                limit_name="test",
                scope_type="REGION",
                scope_value="ap-tokyo-1",
                current_usage=Decimal("50"),
                limit_value=Decimal("100"),
                usage_ratio=Decimal("0.5"),
                risk_level="normal",
            )
        ]
        issues = self.generator.generate_limit_issues(limits)
        assert len(issues) == 0

    def test_generate_cleanup_issue(self):
        """High cleanup score should generate cleanup_candidate issue."""
        candidates = [
            InventoryCandidate(
                resource_id="ocid1.instance.oc1..example",
                resource_type="compute.instance",
                cleanup_score=75,
                confidence="high",
                signals=InventorySignals(
                    created_at_old=True,
                    no_recent_change=True,
                    stopped_or_idle=True,
                    few_dependencies=True,
                ),
                scoring_breakdown=ScoringBreakdown(total=75),
            )
        ]
        issues = self.generator.generate_cleanup_issues(candidates)
        assert len(issues) == 1
        assert issues[0].issue_type == "cleanup_candidate"
        assert issues[0].cleanup_score == 75

    def test_low_cleanup_score_filtered(self):
        """Score below 20 should not generate an issue."""
        candidates = [
            InventoryCandidate(
                resource_id="ocid1.instance.oc1..example",
                resource_type="compute.instance",
                cleanup_score=10,
                confidence="low",
                signals=InventorySignals(),
                scoring_breakdown=ScoringBreakdown(total=10),
            )
        ]
        issues = self.generator.generate_cleanup_issues(candidates)
        assert len(issues) == 0

    def test_same_resource_multiple_issues(self):
        """Same resource can have both cost and cleanup issues (FR-012)."""
        cost_summary = CostSummary(
            current_total=Decimal("15000"),
            previous_total=Decimal("10000"),
            delta=Decimal("5000"),
            period=Period(**{"from": "2026-03-01", "to": "2026-03-31"}),
            top_drivers=[
                CostDriver(service="Compute", delta=Decimal("3000"),
                           current_amount=Decimal("8000"), previous_amount=Decimal("5000"))
            ],
        )
        candidates = [
            InventoryCandidate(
                resource_id="ocid1.instance.oc1..example",
                resource_type="compute.instance",
                cleanup_score=60,
                confidence="high",
                signals=InventorySignals(created_at_old=True, no_recent_change=True, stopped_or_idle=True),
                scoring_breakdown=ScoringBreakdown(total=60),
            )
        ]
        cost_issues = self.generator.generate_cost_issues(cost_summary)
        cleanup_issues = self.generator.generate_cleanup_issues(candidates)
        all_issues = cost_issues + cleanup_issues
        assert len(all_issues) >= 2

    def test_zero_issues_when_no_problems(self):
        """When no analysis results have issues, return empty list."""
        summary = CostSummary(
            current_total=Decimal("1000"),
            previous_total=Decimal("1000"),
            delta=Decimal("0"),
            period=Period(**{"from": "2026-03-01", "to": "2026-03-31"}),
            top_drivers=[],
        )
        issues = self.generator.generate_cost_issues(summary)
        assert len(issues) == 0

    def test_recommended_action_is_specific(self):
        """Recommended action should be specific but not commanding (FR-015)."""
        summary = CostSummary(
            current_total=Decimal("15000"),
            previous_total=Decimal("10000"),
            delta=Decimal("5000"),
            period=Period(**{"from": "2026-03-01", "to": "2026-03-31"}),
            top_drivers=[
                CostDriver(service="Compute", delta=Decimal("3000"),
                           current_amount=Decimal("8000"), previous_amount=Decimal("5000"))
            ],
        )
        issues = self.generator.generate_cost_issues(summary)
        assert len(issues) > 0
        action = issues[0].recommended_action
        assert "検討" in action or "確認" in action or "推奨" in action

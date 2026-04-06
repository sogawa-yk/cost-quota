from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.models.cost import Period
from src.models.issue import Issue
from src.observability import get_logger
from src.services.cleanup_evaluator import CleanupEvaluator
from src.services.cost_analyzer import CostAnalyzer
from src.services.cost_forecaster import CostForecaster
from src.services.issue_generator import IssueGenerator
from src.services.limit_monitor import LimitMonitor

logger = get_logger(__name__)


class EvaluationOrchestrator:
    """Orchestrates the full evaluation pipeline: cost -> limit -> cleanup -> forecast -> issues."""

    def __init__(
        self,
        cost_analyzer: Optional[CostAnalyzer] = None,
        cost_forecaster: Optional[CostForecaster] = None,
        limit_monitor: Optional[LimitMonitor] = None,
        cleanup_evaluator: Optional[CleanupEvaluator] = None,
    ) -> None:
        self.cost_analyzer = cost_analyzer or CostAnalyzer()
        self.cost_forecaster = cost_forecaster or CostForecaster()
        self.limit_monitor = limit_monitor or LimitMonitor()
        self.cleanup_evaluator = cleanup_evaluator or CleanupEvaluator()
        self.issue_generator = IssueGenerator()

    def evaluate(
        self,
        tenant_id: str,
        period_from: str,
        period_to: str,
        comparison_from: Optional[str] = None,
        comparison_to: Optional[str] = None,
        inventory_snapshot_ref: Optional[str] = None,
        focus: Optional[List[str]] = None,
        ri_resources: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Run full evaluation and return task result structure."""
        run_id = f"eval-{uuid.uuid4().hex[:8]}"
        started_at = datetime.now(timezone.utc).isoformat()

        if focus is None:
            focus = ["cost", "limits", "cleanup"]

        all_issues: List[Issue] = []
        focus_evaluated: List[str] = []
        incomplete_reasons: List[str] = []

        # Cost analysis
        if "cost" in focus:
            try:
                period = Period(**{"from": period_from, "to": period_to})
                comp_period: Optional[Period] = None
                if comparison_from and comparison_to:
                    comp_period = Period(
                        **{"from": comparison_from, "to": comparison_to}
                    )

                cost_summary = self.cost_analyzer.analyze(
                    tenant_id, period, comp_period
                )
                cost_issues = self.issue_generator.generate_cost_issues(
                    cost_summary
                )
                all_issues.extend(cost_issues)
                focus_evaluated.append("cost")
                logger.info(
                    f"Cost analysis complete: {len(cost_issues)} issues"
                )
            except Exception as e:
                logger.error(f"Cost analysis failed: {e}")
                incomplete_reasons.append(
                    f"コストデータの取得に失敗しました: {str(e)}"
                )

        # Limit monitoring
        if "limits" in focus:
            try:
                limit_result = self.limit_monitor.monitor(tenant_id)
                limit_issues = self.issue_generator.generate_limit_issues(
                    limit_result.limits
                )
                all_issues.extend(limit_issues)
                focus_evaluated.append("limits")
                logger.info(
                    f"Limit monitoring complete: {len(limit_issues)} issues"
                )
            except Exception as e:
                logger.error(f"Limit monitoring failed: {e}")
                incomplete_reasons.append(
                    f"limit データの取得に失敗しました: {str(e)}"
                )

        # Cleanup evaluation
        if "cleanup" in focus:
            try:
                resources = ri_resources or []
                if not resources:
                    # Fetch from RI Agent via A2A
                    try:
                        from src.config import get_settings
                        from src.collectors.ri_client import RIClient
                        settings = get_settings()
                        ri_client = RIClient(
                            base_url=settings.ri_agent_url,
                            bearer_token=settings.ri_agent_token,
                        )
                        raw_resources = ri_client.fetch_inventory_snapshot()
                        if raw_resources:
                            resources = ri_client.convert_to_cleanup_signals(raw_resources)
                            logger.info(f"Fetched {len(resources)} resources from RI Agent")
                    except Exception as ri_err:
                        logger.warning(f"RI Agent fetch failed: {ri_err}")
                cleanup_result = self.cleanup_evaluator.evaluate(resources)
                cleanup_issues = self.issue_generator.generate_cleanup_issues(
                    cleanup_result.candidates
                )
                all_issues.extend(cleanup_issues)
                focus_evaluated.append("cleanup")
                logger.info(
                    f"Cleanup evaluation complete: {len(cleanup_issues)} issues"
                )
            except Exception as e:
                logger.error(f"Cleanup evaluation failed: {e}")
                incomplete_reasons.append(
                    f"棚卸し評価に失敗しました: {str(e)}"
                )

        # Sort all issues by priority_score descending
        all_issues.sort(key=lambda i: i.priority_score, reverse=True)

        ended_at = datetime.now(timezone.utc).isoformat()
        completeness = "complete" if not incomplete_reasons else "partial"
        top_count = min(5, len(all_issues))

        # Build result matching TaskResult/A2A contract
        result: Dict[str, Any] = {
            "issues": [issue.model_dump() for issue in all_issues],
            "summary": {
                "issue_count": len(all_issues),
                "top_issue_count": top_count,
                "focus_evaluated": focus_evaluated,
                "completeness": completeness,
                "incomplete_reasons": (
                    incomplete_reasons if incomplete_reasons else None
                ),
            },
            "evaluation_metadata": {
                "evaluation_run_id": run_id,
                "started_at": started_at,
                "ended_at": ended_at,
                "inventory_snapshot_ref": inventory_snapshot_ref,
            },
        }
        return result

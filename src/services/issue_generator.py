from __future__ import annotations

import uuid
from decimal import Decimal
from typing import List, Optional

from src.models.cleanup import InventoryCandidate
from src.models.cost import CostDriver, CostSummary
from src.models.issue import (
    AffectedResource,
    CostImpact,
    Issue,
    LimitImpact,
)
from src.models.limit import LimitStatus
from src.services.scoring import PriorityScorer


class IssueGenerator:
    def __init__(self) -> None:
        self.scorer = PriorityScorer()

    def generate_cost_issues(self, cost_summary: CostSummary) -> List[Issue]:
        """Generate cost_spike issues from cost analysis results."""
        issues: List[Issue] = []
        if not cost_summary.top_drivers:
            return issues

        for driver in cost_summary.top_drivers:
            delta_ratio = (
                float(driver.delta / driver.previous_amount)
                if driver.previous_amount and driver.previous_amount != 0
                else 0.0
            )
            delta_amount = float(driver.delta) if driver.delta else 0.0

            if abs(delta_amount) < 100:  # Skip tiny changes
                continue

            is_spike = delta_ratio > 0.3 or delta_amount > 500
            issue_type = "cost_spike" if is_spike else "cost_high_persistent"
            score = self.scorer.score_cost_spike(delta_ratio, delta_amount)

            evidence: List[str] = []
            if delta_ratio > 0:
                evidence.append(f"前月比 +{delta_ratio:.0%}")
            evidence.append(
                f"{driver.service} サービスの差分額: ${delta_amount:,.0f}"
            )

            # Recommended action (FR-015: "やや具体的")
            action = self._generate_cost_action(
                driver.service, delta_ratio, delta_amount
            )

            issue = Issue(
                issue_id=f"ISSUE-{uuid.uuid4().hex[:8].upper()}",
                issue_type=issue_type,
                severity=self.scorer.score_to_severity(score),
                priority_score=score,
                summary=(
                    f"{driver.service} のコストが前月比で"
                    f"{'大きく' if delta_ratio > 0.3 else ''}増加"
                ),
                affected_resources=[],  # Resource-level detail from RI
                main_evidence=evidence,
                recommended_action=action,
                requires_notification=score >= 70,
                cost_impact=CostImpact(
                    delta_amount=Decimal(str(delta_amount)),
                    delta_ratio=Decimal(str(round(delta_ratio, 4))),
                ),
            )
            issues.append(issue)
        return issues

    def generate_limit_issues(self, limits: List[LimitStatus]) -> List[Issue]:
        """Generate limit_near_exhaustion issues from limit monitoring results."""
        issues: List[Issue] = []
        for limit in limits:
            if limit.risk_level == "normal":
                continue

            usage_ratio = float(limit.usage_ratio)
            score = self.scorer.score_limit_exhaustion(usage_ratio)

            evidence = [
                f"使用率: {usage_ratio:.0%}",
                f"現在使用量: {limit.current_usage} / 上限: {limit.limit_value}",
            ]

            action = self._generate_limit_action(
                limit.service_name, limit.risk_level
            )

            issue = Issue(
                issue_id=f"ISSUE-{uuid.uuid4().hex[:8].upper()}",
                issue_type="limit_near_exhaustion",
                severity=self.scorer.score_to_severity(score),
                priority_score=score,
                summary=(
                    f"{limit.service_name} の {limit.limit_name} が"
                    f"{limit.risk_level}状態（使用率 {usage_ratio:.0%}）"
                ),
                main_evidence=evidence,
                recommended_action=action,
                requires_notification=score >= 70,
                limit_impact=LimitImpact(
                    usage_ratio=limit.usage_ratio,
                    headroom=limit.limit_value - limit.current_usage,
                    risk_level=limit.risk_level,
                ),
            )
            issues.append(issue)
        return issues

    def generate_cleanup_issues(
        self, candidates: List[InventoryCandidate]
    ) -> List[Issue]:
        """Generate cleanup_candidate issues from cleanup evaluation results."""
        issues: List[Issue] = []
        for candidate in candidates:
            score = self.scorer.score_cleanup_candidate(candidate.cleanup_score)
            if score < 20:  # Skip very low scores
                continue

            evidence = self._build_cleanup_evidence(candidate)
            action = "継続利用要否を確認し、不要であれば整理候補として扱ってください"

            issue = Issue(
                issue_id=f"ISSUE-{uuid.uuid4().hex[:8].upper()}",
                issue_type="cleanup_candidate",
                severity=self.scorer.score_to_severity(score),
                priority_score=score,
                summary=(
                    f"{candidate.resource_type} "
                    f"({candidate.resource_id[:20]}...) が棚卸し候補"
                    f"（スコア {score}）"
                ),
                affected_resources=[
                    AffectedResource(
                        resource_id=candidate.resource_id,
                        resource_type=candidate.resource_type,
                    )
                ],
                main_evidence=evidence,
                recommended_action=action,
                requires_notification=False,
                cleanup_score=candidate.cleanup_score,
            )
            issues.append(issue)
        return issues

    @staticmethod
    def _generate_cost_action(
        service: str, delta_ratio: float, delta_amount: float
    ) -> str:
        if delta_ratio > 0.5:
            return (
                f"{service} のコスト急増要因を調査し、"
                "不要なリソースがあれば停止または整理を検討してください"
            )
        elif delta_amount > 1000:
            return f"{service} の高コスト要因の構成見直しを検討してください"
        return (
            f"{service} のコスト増加が継続するか監視し、"
            "必要に応じて対策を検討してください"
        )

    @staticmethod
    def _generate_limit_action(service: str, risk_level: str) -> str:
        if risk_level == "exceeded":
            return (
                f"{service} の limit が超過しています。"
                "至急 limit 緩和申請を検討してください"
            )
        elif risk_level == "critical":
            return (
                f"{service} の limit が逼迫しています。"
                "limit 緩和申請の準備を推奨します"
            )
        return (
            f"{service} の limit 使用率が高くなっています。"
            "増加傾向を確認の上、必要なら limit 緩和申請を検討してください"
        )

    @staticmethod
    def _build_cleanup_evidence(candidate: InventoryCandidate) -> List[str]:
        evidence: List[str] = []
        s = candidate.signals
        if s.created_at_old:
            evidence.append("作成から90日以上経過")
        if s.no_recent_change:
            evidence.append("直近の変更なし")
        if s.stopped_or_idle:
            evidence.append("停止またはアイドル状態")
        if s.few_dependencies:
            evidence.append("依存先が限定的")
        if s.low_usage_signal is True:
            evidence.append("利用実態が低い")
        if s.relatively_high_cost:
            evidence.append("相対的にコストが高い")
        return evidence

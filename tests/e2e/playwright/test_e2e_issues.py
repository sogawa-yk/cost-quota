"""E2E tests verifying actual issue generation with mock data.

Tests run against the deployed CQ Agent with CQ_MOCK_DATA=true.
Validates that issues are correctly generated, prioritized, and contain
proper evidence and recommended actions.
"""

from __future__ import annotations

import json
import os
import time
from typing import Optional

import httpx
import pytest

BASE_URL = os.environ.get("CQ_E2E_BASE_URL", "http://cq-agent.sogawa-yk.com")
MOCK_ORCH_URL = os.environ.get("CQ_E2E_MOCK_ORCH_URL", "")

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)


def save_result(scenario_id: str, data: dict) -> None:
    filepath = os.path.join(RESULTS_DIR, f"{scenario_id}.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def _create_and_wait(client: httpx.Client, payload: dict, timeout: int = 30) -> dict:
    """Create a task and wait for completion."""
    resp = client.post("/tasks", json=payload)
    assert resp.status_code == 202
    task_id = resp.json()["task_id"]

    deadline = time.time() + timeout
    while time.time() < deadline:
        result = client.get(f"/tasks/{task_id}").json()
        if result["status"] in ("completed", "failed"):
            return result
        time.sleep(0.5)
    return result


class TestIssueGeneration:
    """Verify that issues are actually generated from mock data."""

    def test_full_evaluation_generates_issues(self):
        """Full evaluation should generate issues across all 3 focus areas."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["cost", "limits", "cleanup"],
                }
            })

            assert result["status"] == "completed"
            issues = result["result"]["issues"]
            summary = result["result"]["summary"]

            assert summary["issue_count"] > 0, "No issues generated"
            assert summary["completeness"] == "complete"
            assert set(summary["focus_evaluated"]) == {"cost", "limits", "cleanup"}

            # Should have issues from all three categories
            issue_types = {i["issue_type"] for i in issues}
            assert "cost_spike" in issue_types, "No cost_spike issues"
            assert "limit_near_exhaustion" in issue_types, "No limit issues"
            assert "cleanup_candidate" in issue_types, "No cleanup issues"

            save_result("E2E-ISSUE-001", {
                "status": "Pass",
                "issue_count": summary["issue_count"],
                "issue_types": list(issue_types),
                "response": result,
            })


class TestCostSpikeIssues:
    """Verify cost spike issue generation."""

    def test_cost_spike_detected(self):
        """Services with >30% cost increase should generate cost_spike issues."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["cost"],
                }
            })

            issues = result["result"]["issues"]
            cost_issues = [i for i in issues if i["issue_type"] == "cost_spike"]
            assert len(cost_issues) >= 2, f"Expected >=2 cost_spike issues, got {len(cost_issues)}"

            # Verify Compute cost spike (mock: +60%)
            compute_issue = next((i for i in cost_issues if "Compute" in i["summary"]), None)
            assert compute_issue is not None, "Compute cost spike not detected"
            assert compute_issue["priority_score"] > 0
            assert len(compute_issue["main_evidence"]) > 0
            assert compute_issue["cost_impact"] is not None
            assert float(compute_issue["cost_impact"]["delta_amount"]) > 0

            # Verify recommended action is specific
            assert any(w in compute_issue["recommended_action"]
                       for w in ["検討", "確認", "調査"]), \
                f"Action not specific: {compute_issue['recommended_action']}"

            save_result("E2E-ISSUE-002", {
                "status": "Pass",
                "cost_issues_count": len(cost_issues),
                "compute_issue": compute_issue,
            })

    def test_cost_issue_evidence_contains_percentages(self):
        """Cost issue evidence should include percentage changes."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["cost"],
                }
            })

            issues = result["result"]["issues"]
            cost_issues = [i for i in issues if i["issue_type"] == "cost_spike"]
            for issue in cost_issues:
                evidence_text = " ".join(issue["main_evidence"])
                assert "%" in evidence_text or "$" in evidence_text or "前月比" in evidence_text, \
                    f"Evidence lacks quantitative data: {issue['main_evidence']}"

            save_result("E2E-ISSUE-003", {"status": "Pass"})


class TestLimitExhaustionIssues:
    """Verify limit exhaustion issue generation."""

    def test_limit_issues_detected(self):
        """Services approaching/exceeding limits should generate issues."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["limits"],
                }
            })

            issues = result["result"]["issues"]
            limit_issues = [i for i in issues if i["issue_type"] == "limit_near_exhaustion"]
            assert len(limit_issues) >= 3, f"Expected >=3 limit issues, got {len(limit_issues)}"

            # Verify risk levels are present
            risk_levels = {i["limit_impact"]["risk_level"] for i in limit_issues if i.get("limit_impact")}
            assert "exceeded" in risk_levels, "No exceeded limit detected (LB at 100%)"
            assert "critical" in risk_levels, "No critical limit detected (Compute at 95%)"

            save_result("E2E-ISSUE-004", {
                "status": "Pass",
                "limit_issues_count": len(limit_issues),
                "risk_levels": list(risk_levels),
            })

    def test_exceeded_limit_has_highest_priority(self):
        """Exceeded limits should have higher priority than approaching ones."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["limits"],
                }
            })

            issues = result["result"]["issues"]
            limit_issues = [i for i in issues if i["issue_type"] == "limit_near_exhaustion"]

            exceeded = [i for i in limit_issues if i.get("limit_impact", {}).get("risk_level") == "exceeded"]
            approaching = [i for i in limit_issues if i.get("limit_impact", {}).get("risk_level") == "approaching"]

            if exceeded and approaching:
                assert exceeded[0]["priority_score"] > approaching[0]["priority_score"], \
                    "Exceeded limit should have higher priority than approaching"

            save_result("E2E-ISSUE-005", {"status": "Pass"})

    def test_limit_action_recommends_relief(self):
        """Limit issues should recommend limit increase request."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["limits"],
                }
            })

            issues = result["result"]["issues"]
            limit_issues = [i for i in issues if i["issue_type"] == "limit_near_exhaustion"]
            for issue in limit_issues:
                assert any(w in issue["recommended_action"] for w in ["緩和", "申請", "検討"]), \
                    f"Limit action should suggest relief: {issue['recommended_action']}"

            save_result("E2E-ISSUE-006", {"status": "Pass"})


class TestCleanupCandidateIssues:
    """Verify cleanup candidate issue generation."""

    def test_cleanup_candidates_detected(self):
        """Old/idle resources should generate cleanup_candidate issues."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["cleanup"],
                }
            })

            issues = result["result"]["issues"]
            cleanup_issues = [i for i in issues if i["issue_type"] == "cleanup_candidate"]
            assert len(cleanup_issues) >= 2, f"Expected >=2 cleanup issues, got {len(cleanup_issues)}"

            # Highest score should be the resource with all signals true
            top = cleanup_issues[0]
            assert top["cleanup_score"] >= 80, f"Top cleanup score should be >=80, got {top['cleanup_score']}"
            assert len(top["main_evidence"]) >= 3, "Top candidate should have multiple evidence items"
            assert len(top["affected_resources"]) > 0, "Cleanup issue should have affected_resources"

            save_result("E2E-ISSUE-007", {
                "status": "Pass",
                "cleanup_issues_count": len(cleanup_issues),
                "top_score": top["cleanup_score"],
            })

    def test_low_signal_resource_excluded(self):
        """Resource with no concerning signals should NOT generate an issue."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["cleanup"],
                }
            })

            issues = result["result"]["issues"]
            # The mock data includes a "recent" resource with all false signals
            # It should NOT appear as an issue (score=0, filtered at threshold 20)
            recent_issues = [i for i in issues if "ccc444recent" in str(i.get("affected_resources", []))]
            assert len(recent_issues) == 0, "Recent active resource should not be flagged"

            save_result("E2E-ISSUE-008", {"status": "Pass"})


class TestPriorityOrdering:
    """Verify cross-category priority ordering."""

    def test_issues_sorted_by_priority(self):
        """All issues should be sorted by priority_score descending."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                }
            })

            issues = result["result"]["issues"]
            scores = [i["priority_score"] for i in issues]
            assert scores == sorted(scores, reverse=True), \
                f"Issues not sorted: {scores}"

            save_result("E2E-ISSUE-009", {
                "status": "Pass",
                "scores": scores,
            })

    def test_top_issues_count(self):
        """Summary should include correct top_issue_count (max 5)."""
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..e2etest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                }
            })

            summary = result["result"]["summary"]
            assert summary["top_issue_count"] <= 5
            assert summary["top_issue_count"] <= summary["issue_count"]

            save_result("E2E-ISSUE-010", {"status": "Pass", "summary": summary})


class TestMockOrchA2A:
    """Verify A2A communication between Mock ORCH Pod and CQ Agent."""

    @pytest.fixture(autouse=True)
    def _setup_orch_url(self):
        """Set up Mock ORCH URL via port-forward."""
        self.orch_url = MOCK_ORCH_URL

    def test_mock_orch_health(self):
        """E2E-CQ-030: Mock ORCH Pod is healthy."""
        if not self.orch_url:
            pytest.skip("MOCK_ORCH_URL not set")
        with httpx.Client(base_url=self.orch_url, timeout=10) as client:
            resp = client.get("/health")
            assert resp.status_code == 200
            assert resp.json()["agent"] == "mock-orch"
            save_result("E2E-CQ-030", {"status": "Pass"})

    def test_mock_orch_evaluates_via_cq(self):
        """E2E-CQ-025: Mock ORCH → CQ A2A evaluation returns issues."""
        if not self.orch_url:
            pytest.skip("MOCK_ORCH_URL not set")
        with httpx.Client(base_url=self.orch_url, timeout=60) as client:
            resp = client.post("/test/evaluate")
            assert resp.status_code == 200
            data = resp.json()

            assert data["status"] == "completed"
            assert data["result"] is not None
            assert data["result"]["summary"]["issue_count"] > 0
            assert data["agent_card"]["name"] == "CQ"

            save_result("E2E-CQ-025-orch", {
                "status": "Pass",
                "issue_count": data["result"]["summary"]["issue_count"],
                "agent_card": data["agent_card"],
            })

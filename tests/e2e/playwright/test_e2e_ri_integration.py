"""E2E tests for CQ ↔ RI Agent real A2A integration.

Tests verify that CQ fetches real inventory data from RI Agent
and generates actual cleanup issues from live OCI resources.
"""

from __future__ import annotations

import json
import os
import time

import httpx
import pytest

BASE_URL = os.environ.get("CQ_E2E_BASE_URL", "http://cq-agent.sogawa-yk.com")
RI_BASE_URL = os.environ.get("RI_E2E_BASE_URL", "http://ri-agent.sogawa-yk.com")

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)


def save_result(scenario_id: str, data: dict) -> None:
    filepath = os.path.join(RESULTS_DIR, f"{scenario_id}.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def _create_and_wait(client: httpx.Client, payload: dict, timeout: int = 120) -> dict:
    """Create a task and wait for completion (longer timeout for RI fetch)."""
    resp = client.post("/tasks", json=payload)
    assert resp.status_code == 202
    task_id = resp.json()["task_id"]

    deadline = time.time() + timeout
    while time.time() < deadline:
        result = client.get(f"/tasks/{task_id}").json()
        if result["status"] in ("completed", "failed"):
            return result
        time.sleep(2)
    return result


class TestRIAgentConnectivity:
    """Verify CQ can reach RI Agent."""

    def test_ri_agent_card_accessible(self):
        """RI Agent の Agent Card が取得可能であることを確認する。"""
        with httpx.Client(base_url=RI_BASE_URL, timeout=10,
                          headers={"Authorization": "Bearer ri-agent-token-2026"}) as client:
            resp = client.get("/agent-card")
            assert resp.status_code == 200
            data = resp.json()
            assert data["name"] == "RI (Resource Intelligence Agent)"
            skill_ids = [s["id"] for s in data["skills"]]
            assert "inventory-snapshot" in skill_ids
            save_result("E2E-RI-001", {"status": "Pass", "agent": data["name"]})


class TestCQRIIntegration:
    """Verify CQ fetches RI data and generates issues."""

    def test_cleanup_evaluation_with_ri_data(self):
        """CQ が RI から実データを取得し、cleanup issue を生成することを確認する。"""
        with httpx.Client(base_url=BASE_URL, timeout=180) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..ritest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["cleanup"],
                }
            }, timeout=180)

            assert result["status"] == "completed"
            summary = result["result"]["summary"]
            issues = result["result"]["issues"]

            assert summary["completeness"] == "complete"
            assert "cleanup" in summary["focus_evaluated"]
            assert summary["issue_count"] > 0, "No cleanup issues from RI data"

            # Verify issues have real OCI resource IDs
            cleanup_issues = [i for i in issues if i["issue_type"] == "cleanup_candidate"]
            assert len(cleanup_issues) > 0
            for issue in cleanup_issues[:5]:
                assert issue["priority_score"] > 0
                assert len(issue["main_evidence"]) > 0
                assert len(issue["affected_resources"]) > 0
                # Real OCID format
                assert issue["affected_resources"][0]["resource_id"].startswith("ocid1.")

            save_result("E2E-RI-002", {
                "status": "Pass",
                "total_issues": summary["issue_count"],
                "sample_issues": [
                    {
                        "score": i["priority_score"],
                        "type": i["affected_resources"][0]["resource_type"],
                        "evidence": i["main_evidence"],
                    }
                    for i in cleanup_issues[:5]
                ],
            })

    def test_full_evaluation_with_ri_integration(self):
        """全フォーカス評価で RI データが cleanup に使われることを確認する。"""
        with httpx.Client(base_url=BASE_URL, timeout=120) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..ritest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["cost", "limits", "cleanup"],
                }
            }, timeout=120)

            assert result["status"] == "completed"
            summary = result["result"]["summary"]

            # cleanup should be evaluated (cost/limits may fail without OCI creds)
            assert "cleanup" in summary["focus_evaluated"]

            # Verify issue types include cleanup candidates from RI (if any)
            issue_types = {i["issue_type"] for i in result["result"]["issues"]}
            if summary["issue_count"] > 0:
                assert "cleanup_candidate" in issue_types

            save_result("E2E-RI-003", {
                "status": "Pass",
                "focus_evaluated": summary["focus_evaluated"],
                "total_issues": summary["issue_count"],
                "issue_types": list(issue_types),
                "completeness": summary["completeness"],
            })

    def test_issues_sorted_with_real_data(self):
        """RI 実データからの issue が priority_score 降順であることを確認する。"""
        with httpx.Client(base_url=BASE_URL, timeout=120) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..ritest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["cleanup"],
                }
            }, timeout=120)

            issues = result["result"]["issues"]
            scores = [i["priority_score"] for i in issues]
            assert scores == sorted(scores, reverse=True), "Issues not sorted by priority"

            save_result("E2E-RI-004", {"status": "Pass", "top_scores": scores[:10]})

    def test_cleanup_evidence_from_real_resources(self):
        """RI 実データの棚卸し issue に具体的な根拠が含まれることを確認する。"""
        with httpx.Client(base_url=BASE_URL, timeout=120) as client:
            result = _create_and_wait(client, {
                "task_type": "tenant_issue_evaluation",
                "inputs": {
                    "tenant_id": "ocid1.tenancy.oc1..ritest",
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                    "focus": ["cleanup"],
                }
            }, timeout=120)

            issues = result["result"]["issues"]
            top_issues = [i for i in issues if i["priority_score"] >= 50]

            for issue in top_issues[:5]:
                evidence = issue["main_evidence"]
                assert len(evidence) >= 2, f"Insufficient evidence: {evidence}"
                evidence_text = " ".join(evidence)
                # Should contain specific Japanese evidence statements
                assert any(
                    w in evidence_text
                    for w in ["90日", "変更なし", "停止", "アイドル", "依存", "利用"]
                ), f"Evidence lacks specificity: {evidence}"

            save_result("E2E-RI-005", {"status": "Pass"})

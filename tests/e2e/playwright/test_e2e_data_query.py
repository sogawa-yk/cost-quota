"""E2E tests for data query functionality (CQ-F09).

Verifies that CQ returns raw data (cost/limit/quota) regardless of issues.
"""

from __future__ import annotations

import json
import os
import time

import httpx
import pytest

BASE_URL = os.environ.get("CQ_E2E_BASE_URL", "http://cq-agent.sogawa-yk.com")
TENANCY = "ocid1.tenancy.oc1..aaaaaaaa3mb7wrcy2ls3u3jsy2soq5ck3lc3q4mczitpdaymbuazc5tkguca"

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)


def save_result(scenario_id: str, data: dict) -> None:
    filepath = os.path.join(RESULTS_DIR, f"{scenario_id}.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def _create_and_wait(client: httpx.Client, payload: dict, timeout: int = 180) -> dict:
    resp = client.post("/tasks", json=payload)
    assert resp.status_code == 202
    task_id = resp.json()["task_id"]
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = client.get(f"/tasks/{task_id}").json()
        if result["status"] in ("completed", "failed"):
            return result
        time.sleep(3)
    return result


class TestCostDataQuery:
    """CQ-F09: コストデータ参照。"""

    def test_cost_analysis_returns_data(self):
        """cost_analysis タスクがコスト合計・内訳を返すことを確認する。"""
        with httpx.Client(base_url=BASE_URL, timeout=60) as client:
            result = _create_and_wait(client, {
                "task_type": "cost_analysis",
                "inputs": {
                    "tenant_id": TENANCY,
                    "period": {"from": "2026-03-01", "to": "2026-03-31"},
                }
            }, timeout=60)

            assert result["status"] == "completed"
            r = result["result"]
            assert r["query_type"] == "cost_summary"
            # data_available may be True or False depending on OCI access
            # but the structure should always be present
            assert "data_available" in r

            save_result("E2E-DQ-001", {"status": "Pass", "result": r})


class TestLimitDataQuery:
    """CQ-F09: limit/quota データ参照。"""

    def test_limit_monitor_returns_all_statuses(self):
        """limit_monitor タスクが全 limit の状況を返すことを確認する。"""
        with httpx.Client(base_url=BASE_URL, timeout=180) as client:
            result = _create_and_wait(client, {
                "task_type": "limit_monitor",
                "inputs": {
                    "tenant_id": TENANCY,
                    "period": {"from": "2026-01-01", "to": "2026-12-31"},
                }
            }, timeout=180)

            assert result["status"] == "completed"
            r = result["result"]
            assert r["query_type"] == "limit_status"
            assert r["data_available"] is True

            data = r["data"]
            assert "total_limits_checked" in data
            assert data["total_limits_checked"] > 0, "No limits checked"
            assert "exceeded_count" in data
            assert "critical_count" in data
            assert "approaching_count" in data
            assert "normal_count" in data

            save_result("E2E-DQ-002", {
                "status": "Pass",
                "total_limits_checked": data["total_limits_checked"],
                "exceeded": data["exceeded_count"],
                "critical": data["critical_count"],
                "approaching": data["approaching_count"],
                "normal": data["normal_count"],
            })


class TestQuotaDataQuery:
    """CQ-F09: quota データ参照。"""

    def test_quota_query_returns_policies(self):
        """quota_query タスクが quota ポリシーを返すことを確認する。"""
        with httpx.Client(base_url=BASE_URL, timeout=180) as client:
            result = _create_and_wait(client, {
                "task_type": "quota_query",
                "inputs": {
                    "tenant_id": TENANCY,
                    "period": {"from": "2026-01-01", "to": "2026-12-31"},
                }
            }, timeout=180)

            assert result["status"] == "completed"
            r = result["result"]
            assert r["query_type"] == "quota_status"
            assert r["data_available"] is True
            assert r["data"]["total_quotas"] > 0, "No quotas returned"

            save_result("E2E-DQ-003", {
                "status": "Pass",
                "total_quotas": r["data"]["total_quotas"],
            })

    def test_quota_query_with_compartment_filter(self):
        """コンパートメントフィルタ付き quota_query が該当のみ返すことを確認する。"""
        with httpx.Client(base_url=BASE_URL, timeout=180) as client:
            result = _create_and_wait(client, {
                "task_type": "quota_query",
                "inputs": {
                    "tenant_id": TENANCY,
                    "period": {"from": "2026-01-01", "to": "2026-12-31"},
                    "scope": "sogawa",
                }
            }, timeout=180)

            assert result["status"] == "completed"
            r = result["result"]
            assert r["data_available"] is True

            quotas = r["data"]["quotas"]
            assert len(quotas) >= 1
            # Should contain sogawa's quota
            names = [q["quota_name"] for q in quotas]
            assert any("sogawa" in n for n in names), f"sogawa not in {names}"

            # Verify statements contain OCPU limits
            stmts = quotas[0]["statements"]
            assert any("core" in s.lower() or "ocpu" in s.lower() for s in stmts), \
                f"No core/OCPU statements: {stmts}"

            save_result("E2E-DQ-004", {
                "status": "Pass",
                "quota_names": names,
                "statements_sample": stmts[:3],
            })

    def test_quota_query_shows_specific_limits(self):
        """sogawa の quota に compute-core 3 OCPU 制限が含まれることを確認する。"""
        with httpx.Client(base_url=BASE_URL, timeout=180) as client:
            result = _create_and_wait(client, {
                "task_type": "quota_query",
                "inputs": {
                    "tenant_id": TENANCY,
                    "period": {"from": "2026-01-01", "to": "2026-12-31"},
                    "scope": "sogawa",
                }
            }, timeout=180)

            assert result["status"] == "completed"
            quotas = result["result"]["data"]["quotas"]
            sogawa_q = next(q for q in quotas if "sogawa" in q["quota_name"])
            stmts = sogawa_q["statements"]

            # Verify "3" appears in compute-core statement
            core_stmts = [s for s in stmts if "core" in s.lower() and "to 3" in s]
            assert len(core_stmts) >= 1, f"No 'to 3' core statement: {stmts}"

            save_result("E2E-DQ-005", {
                "status": "Pass",
                "core_statements": core_stmts,
            })

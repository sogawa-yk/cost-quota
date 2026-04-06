# A2A Task API コントラクト: CQ（Cost & Quota Agent）

**Branch**: `001-cq-cost-quota-agent` | **Date**: 2026-04-03

---

## 1. Agent Card

### `GET /agent-card`

**レスポンス** (200):
```json
{
  "name": "CQ",
  "description": "Cost & Quota Agent — コスト分析・予測、limit/quota 監視、棚卸し候補評価、issue 生成・優先順位付け・推奨アクション生成を行う Read Only エージェント",
  "version": "0.1.0",
  "skills": [
    {
      "name": "cost-analysis",
      "description": "指定期間のコスト差分分析と増加要因の特定"
    },
    {
      "name": "cost-forecast",
      "description": "過去データに基づくコスト傾向の参考予測"
    },
    {
      "name": "limit-monitor",
      "description": "service limit / quota の利用状況評価とリスク判定"
    },
    {
      "name": "cleanup-evaluation",
      "description": "棚卸し候補のスコアリングと優先順位付け"
    },
    {
      "name": "issue-ranking",
      "description": "コスト・limit・棚卸し観点の issue 生成・優先順位付け・推奨アクション"
    }
  ],
  "endpoints": {
    "tasks": "/tasks",
    "health": "/health"
  }
}
```

---

## 2. ヘルスチェック

### `GET /health`

**レスポンス** (200):
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "checks": {
    "database": "ok",
    "oci_api": "ok"
  }
}
```

---

## 3. タスク作成

### `POST /tasks`

ORCH からの評価依頼を受け付ける。

**リクエストボディ**:
```json
{
  "task_type": "tenant_issue_evaluation",
  "inputs": {
    "tenant_id": "ocid1.tenancy.oc1..example",
    "period": {
      "from": "2026-03-01",
      "to": "2026-03-31"
    },
    "comparison_period": {
      "from": "2026-02-01",
      "to": "2026-02-28"
    },
    "inventory_snapshot_ref": "ri-task-123",
    "focus": ["cost", "limits", "cleanup"]
  }
}
```

| フィールド | 型 | 必須 | 説明 |
|------------|-----|------|------|
| task_type | string | ✅ | `tenant_issue_evaluation` |
| inputs.tenant_id | string | ✅ | テナント OCID |
| inputs.period | object | ✅ | 評価対象期間（from, to） |
| inputs.comparison_period | object | | 比較期間（省略時は前月自動算出） |
| inputs.inventory_snapshot_ref | string | | RI スナップショット参照 ID |
| inputs.focus | string[] | | 評価フォーカス。`cost`, `limits`, `cleanup` の組み合わせ。省略時は全フォーカス |

**レスポンス** (202 Accepted):
```json
{
  "task_id": "cq-task-001",
  "status": "submitted"
}
```

**エラーレスポンス** (400):
```json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "tenant_id is required"
  }
}
```

---

## 4. タスク状態取得

### `GET /tasks/{task_id}`

**レスポンス** (200) — 処理中:
```json
{
  "task_id": "cq-task-001",
  "status": "working",
  "progress": {
    "current_step": "cost_analysis",
    "steps_completed": 1,
    "steps_total": 3
  }
}
```

**レスポンス** (200) — 完了:
```json
{
  "task_id": "cq-task-001",
  "status": "completed",
  "result": {
    "issues": [
      {
        "issue_id": "ISSUE-001",
        "issue_type": "cost_spike",
        "severity": "high",
        "priority_score": 87,
        "summary": "ap-tokyo-1 の Compute コストが前月比で大きく増加",
        "affected_resources": [
          {
            "resource_id": "ocid1.instance.oc1..example",
            "resource_type": "compute.instance"
          }
        ],
        "owner_candidates": [
          {
            "candidate": "user_a",
            "source": "defined_tag",
            "confidence_score": 0.85
          }
        ],
        "main_evidence": [
          "前月比 +45%",
          "Compute サービスが増分の主要因"
        ],
        "recommended_action": "継続利用要否を確認し、不要なリソースがあれば整理候補として扱ってください",
        "requires_notification": true,
        "cost_impact": {
          "delta_amount": 2500,
          "delta_ratio": 0.45,
          "currency": "USD"
        },
        "limit_impact": null,
        "cleanup_score": null
      }
    ],
    "summary": {
      "issue_count": 6,
      "top_issue_count": 3,
      "focus_evaluated": ["cost", "limits", "cleanup"],
      "completeness": "complete"
    },
    "evaluation_metadata": {
      "evaluation_run_id": "eval-run-001",
      "started_at": "2026-03-31T10:00:00Z",
      "ended_at": "2026-03-31T10:00:25Z",
      "inventory_snapshot_ref": "ri-task-123"
    }
  }
}
```

**レスポンス** (200) — 部分障害:
```json
{
  "task_id": "cq-task-001",
  "status": "completed",
  "result": {
    "issues": [],
    "summary": {
      "issue_count": 3,
      "top_issue_count": 2,
      "focus_evaluated": ["limits", "cleanup"],
      "completeness": "partial",
      "incomplete_reasons": [
        "コストデータの取得に失敗しました。limit / cleanup のみ評価しています"
      ]
    }
  }
}
```

**レスポンス** (200) — 失敗:
```json
{
  "task_id": "cq-task-001",
  "status": "failed",
  "error": {
    "code": "EVALUATION_FAILED",
    "message": "RI スナップショットの取得に失敗しました"
  }
}
```

**レスポンス** (404):
```json
{
  "error": {
    "code": "TASK_NOT_FOUND",
    "message": "Task cq-task-999 not found"
  }
}
```

---

## 5. タスクキャンセル

### `POST /tasks/{task_id}/cancel`

**レスポンス** (200):
```json
{
  "task_id": "cq-task-001",
  "status": "cancelled"
}
```

---

## 6. タスク状態遷移

```
submitted → working → completed
submitted → working → failed
submitted → cancelled
working → cancelled
```

---

## 7. スキル別リクエスト（task_type バリエーション）

### 7.1 コスト分析のみ

```json
{
  "task_type": "cost_analysis",
  "inputs": {
    "tenant_id": "ocid1.tenancy.oc1..example",
    "period": {"from": "2026-03-01", "to": "2026-03-31"},
    "comparison_period": {"from": "2026-02-01", "to": "2026-02-28"},
    "scope": "tenancy"
  }
}
```

### 7.2 コスト予測のみ

```json
{
  "task_type": "cost_forecast",
  "inputs": {
    "tenant_id": "ocid1.tenancy.oc1..example",
    "data_months": 6
  }
}
```

### 7.3 limit 監視のみ

```json
{
  "task_type": "limit_monitor",
  "inputs": {
    "tenant_id": "ocid1.tenancy.oc1..example",
    "risk_threshold": 0.8
  }
}
```

### 7.4 棚卸し候補評価のみ

```json
{
  "task_type": "cleanup_evaluation",
  "inputs": {
    "tenant_id": "ocid1.tenancy.oc1..example",
    "inventory_snapshot_ref": "ri-task-123"
  }
}
```

---

## 8. 共通ヘッダー

| ヘッダー | 必須 | 説明 |
|----------|------|------|
| Content-Type | ✅ | `application/json` |
| Authorization | ✅ | `Bearer <token>`（A2A 認証） |
| X-Request-ID | | リクエストトレース用 ID |

---

## 9. エラーコード一覧

| コード | HTTP Status | 説明 |
|--------|-------------|------|
| INVALID_INPUT | 400 | 入力パラメータ不正 |
| UNAUTHORIZED | 401 | 認証失敗 |
| TASK_NOT_FOUND | 404 | タスクが存在しない |
| EVALUATION_FAILED | 500 | 評価処理の失敗 |
| OCI_API_ERROR | 502 | OCI API 呼び出し失敗 |
| TIMEOUT | 504 | 処理タイムアウト |

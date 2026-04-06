# Data Model: CQ（Cost & Quota Agent）

**Branch**: `001-cq-cost-quota-agent` | **Date**: 2026-04-03

---

## 1. エンティティ概要

```
CostSnapshot 1──* CostMetric
LimitSnapshot 1──* LimitMetric
EvaluationRun 1──* IssueHeader 1──1 IssueDetail (JSON)
                   IssueHeader 1──* IssueResource
                   IssueHeader 1──* IssueOwner
ResponseCache（独立）
```

---

## 2. エンティティ定義

### 2.1 CostSnapshot（cq_cost_snapshots）

期間ごとのコストスナップショット。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| cost_snapshot_id | VARCHAR(64) | PK | スナップショット ID |
| tenant_id | VARCHAR(255) | NOT NULL, INDEX | テナント OCID |
| period_from | DATE | NOT NULL | 対象期間開始 |
| period_to | DATE | NOT NULL | 対象期間終了 |
| granularity | VARCHAR(20) | NOT NULL | DAILY / MONTHLY |
| created_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 作成日時 |

**バリデーション**:
- `period_from < period_to`
- `granularity` は `DAILY` または `MONTHLY` のいずれか

---

### 2.2 CostMetric（cq_cost_metrics）

コスト集計値。dimension（サービス/コンパートメント/リソースタイプ/リージョン）ごとの集計。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| metric_id | VARCHAR(64) | PK | メトリクス ID |
| cost_snapshot_id | VARCHAR(64) | FK → cq_cost_snapshots, NOT NULL | 所属スナップショット |
| dimension_type | VARCHAR(30) | NOT NULL | service / compartment / resource_type / region |
| dimension_value | VARCHAR(255) | NOT NULL | 次元値（サービス名等） |
| cost_amount | NUMBER(18,4) | NOT NULL | 当期コスト |
| currency_code | VARCHAR(3) | NOT NULL, DEFAULT 'USD' | 通貨コード |
| previous_cost_amount | NUMBER(18,4) | | 前期コスト |
| delta_amount | NUMBER(18,4) | | 差分額（当期 - 前期） |
| delta_ratio | NUMBER(8,4) | | 差分率 |
| trend_direction | VARCHAR(20) | | increasing / stable / decreasing |
| created_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 作成日時 |

**バリデーション**:
- `dimension_type` は `service`, `compartment`, `resource_type`, `region` のいずれか
- `cost_amount >= 0`
- `currency_code` は ISO 4217 準拠（PoC では `USD` 固定）

**インデックス**:
- `(cost_snapshot_id, dimension_type)` — 次元タイプ別検索用
- `(delta_ratio DESC)` — 増加率ランキング用

---

### 2.3 LimitSnapshot（cq_limit_snapshots）

limit / quota スナップショット。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| limit_snapshot_id | VARCHAR(64) | PK | スナップショット ID |
| tenant_id | VARCHAR(255) | NOT NULL, INDEX | テナント OCID |
| period_from | DATE | NOT NULL | 対象期間開始 |
| period_to | DATE | NOT NULL | 対象期間終了 |
| created_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 作成日時 |

**バリデーション**:
- `period_from < period_to`

---

### 2.4 LimitMetric（cq_limit_metrics）

service limit / quota 状態。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| limit_metric_id | VARCHAR(64) | PK | メトリクス ID |
| limit_snapshot_id | VARCHAR(64) | FK → cq_limit_snapshots, NOT NULL | 所属スナップショット |
| service_name | VARCHAR(100) | NOT NULL | サービス名 |
| limit_name | VARCHAR(255) | NOT NULL | limit 名 |
| scope_type | VARCHAR(20) | NOT NULL | AD / REGION / GLOBAL |
| scope_value | VARCHAR(255) | NOT NULL | スコープ値 |
| limit_value | NUMBER(18,2) | NOT NULL | 上限値 |
| current_usage | NUMBER(18,2) | NOT NULL | 現在使用量 |
| headroom | NUMBER(18,2) | | 残余（limit_value - current_usage） |
| usage_ratio | NUMBER(8,4) | NOT NULL | 使用率（current_usage / limit_value） |
| risk_level | VARCHAR(20) | NOT NULL | approaching / critical / exceeded / normal |
| trend_direction | VARCHAR(20) | | increasing / stable / decreasing |
| created_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 作成日時 |

**バリデーション**:
- `scope_type` は `AD`, `REGION`, `GLOBAL` のいずれか
- `limit_value > 0`
- `current_usage >= 0`
- `usage_ratio = current_usage / limit_value`
- `risk_level` の判定:
  - `usage_ratio >= 1.0` → `exceeded`
  - `usage_ratio >= 0.9` → `critical`
  - `usage_ratio >= 0.8` → `approaching`
  - それ以外 → `normal`

**インデックス**:
- `(limit_snapshot_id, risk_level)` — リスクレベル別検索用
- `(usage_ratio DESC)` — 使用率ランキング用

---

### 2.5 IssueHeader（cq_issue_headers）

issue ヘッダ。構造化された集計・フィルタ・ランキング用データ。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| issue_id | VARCHAR(64) | PK | issue ID |
| evaluation_run_id | VARCHAR(64) | FK → cq_evaluation_runs, NOT NULL | 評価実行 ID |
| tenant_id | VARCHAR(255) | NOT NULL, INDEX | テナント OCID |
| period_from | DATE | NOT NULL | 対象期間開始 |
| period_to | DATE | NOT NULL | 対象期間終了 |
| issue_type | VARCHAR(30) | NOT NULL | cost_spike / cost_high_persistent / limit_near_exhaustion / cleanup_candidate |
| priority | VARCHAR(10) | NOT NULL | high / medium / low |
| priority_score | INTEGER | NOT NULL | 0〜100（100 が最高優先） |
| severity | VARCHAR(10) | NOT NULL | high / medium / low |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'open' | open / acknowledged / resolved |
| requires_notification | BOOLEAN | NOT NULL, DEFAULT FALSE | 通知要否 |
| created_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 作成日時 |
| updated_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 更新日時 |

**バリデーション**:
- `issue_type` は `cost_spike`, `cost_high_persistent`, `limit_near_exhaustion`, `cleanup_candidate` のいずれか
- `priority` は `high`, `medium`, `low` のいずれか
- `priority_score` は 0〜100 の整数
- `severity` は `high`, `medium`, `low` のいずれか

**状態遷移**:
```
open → acknowledged → resolved
open → resolved（直接解決も可）
```

**インデックス**:
- `(tenant_id, period_from, period_to)` — 期間検索用
- `(issue_type, priority_score DESC)` — タイプ別ランキング用
- `(priority_score DESC)` — 全体ランキング用

---

### 2.6 IssueDetail（cq_issue_details）

issue 詳細。JSON で柔軟に保持。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| detail_id | VARCHAR(64) | PK | 詳細 ID |
| issue_id | VARCHAR(64) | FK → cq_issue_headers, UNIQUE, NOT NULL | issue ID |
| detail_json | JSON | NOT NULL | 詳細 JSON |
| created_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 作成日時 |
| updated_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 更新日時 |

**detail_json の構造**:
```json
{
  "summary": "特定の Compute リソース群の月額コストが前月比で大きく増加",
  "main_evidence": [
    "前月比 +45%",
    "Compute サービスが増分の主要因"
  ],
  "recommended_action": "継続利用要否を確認し、不要なリソースがあれば整理候補として扱ってください",
  "cost_impact": {
    "delta_amount": 2500,
    "delta_ratio": 0.45
  },
  "limit_impact": null,
  "cleanup_score": null,
  "scoring_breakdown": {
    "delta_ratio_points": 40,
    "delta_amount_points": 30,
    "trend_points": 15,
    "total": 85
  }
}
```

---

### 2.7 IssueResource（cq_issue_resources）

issue と affected resource の関連。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| issue_resource_id | VARCHAR(64) | PK | 関連 ID |
| issue_id | VARCHAR(64) | FK → cq_issue_headers, NOT NULL | issue ID |
| resource_id | VARCHAR(255) | NOT NULL | リソース OCID |
| resource_type | VARCHAR(100) | NOT NULL | リソースタイプ |
| evidence_type | VARCHAR(50) | | 根拠タイプ |
| score_contribution | NUMBER(8,2) | | スコア寄与度 |
| created_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 作成日時 |

**インデックス**:
- `(issue_id)` — issue からのリソース検索用
- `(resource_id)` — リソースからの issue 逆引き用

---

### 2.8 IssueOwner（cq_issue_owners）

issue と owner candidate の関連。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| issue_owner_id | VARCHAR(64) | PK | 関連 ID |
| issue_id | VARCHAR(64) | FK → cq_issue_headers, NOT NULL | issue ID |
| owner_candidate | VARCHAR(255) | NOT NULL | オーナー候補 |
| source_type | VARCHAR(50) | NOT NULL | defined_tag / created_by / audit_log |
| confidence_score | NUMBER(5,2) | | 信頼度スコア |
| created_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 作成日時 |

**インデックス**:
- `(issue_id)` — issue からのオーナー検索用

---

### 2.9 EvaluationRun（cq_evaluation_runs）

評価実行管理。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| evaluation_run_id | VARCHAR(64) | PK | 評価実行 ID |
| tenant_id | VARCHAR(255) | NOT NULL, INDEX | テナント OCID |
| inventory_snapshot_ref | VARCHAR(255) | | RI スナップショット参照 |
| focus_json | JSON | | 評価フォーカス（["cost","limits","cleanup"]） |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'submitted' | submitted / working / completed / failed |
| started_at | TIMESTAMP | | 開始日時 |
| ended_at | TIMESTAMP | | 終了日時 |
| error_code | VARCHAR(50) | | エラーコード |
| error_message | VARCHAR(1000) | | エラーメッセージ |
| completeness_json | JSON | | 評価完了度（部分障害時の情報） |

**状態遷移**:
```
submitted → working → completed
submitted → working → failed
submitted → failed（即時失敗）
```

---

### 2.10 ResponseCache（cq_response_cache）

応答キャッシュ。

| フィールド | 型 | 制約 | 説明 |
|------------|-----|------|------|
| cache_key | VARCHAR(255) | PK | キャッシュキー |
| query_hash | VARCHAR(64) | NOT NULL, INDEX | クエリハッシュ |
| result_json | JSON | NOT NULL | キャッシュされた結果 |
| created_at | TIMESTAMP | NOT NULL, DEFAULT CURRENT_TIMESTAMP | 作成日時 |
| expires_at | TIMESTAMP | NOT NULL | 有効期限 |

---

## 3. Pydantic モデル（API レイヤー）

### 3.1 CostSummary

```python
class CostSummary(BaseModel):
    current_total: Decimal
    previous_total: Decimal | None
    delta: Decimal | None
    currency: str = "USD"
    top_drivers: list[CostDriver]
    period: Period
    comparison_period: Period | None
    completeness: str  # "complete" / "partial"
    missing_periods: list[str] | None
```

### 3.2 CostForecast

```python
class CostForecast(BaseModel):
    next_month_estimate: Decimal
    confidence: str  # "high" / "medium" / "low"
    note: str  # 参考値である旨の注記
    trend_direction: str  # "increasing" / "stable" / "decreasing"
    data_months_used: int  # 予測に使用した月数
```

### 3.3 LimitStatus

```python
class LimitStatus(BaseModel):
    service_name: str
    limit_name: str
    scope_type: str  # "AD" / "REGION" / "GLOBAL"
    scope_value: str
    current_usage: Decimal
    limit_value: Decimal
    usage_ratio: Decimal
    risk_level: str  # "normal" / "approaching" / "critical" / "exceeded"
    trend_direction: str | None
```

### 3.4 InventoryCandidate

```python
class InventoryCandidate(BaseModel):
    resource_id: str
    resource_type: str
    cleanup_score: int  # 0〜100
    confidence: str  # "high" / "medium" / "low"
    signals: InventorySignals
    scoring_breakdown: dict[str, int]
```

### 3.5 InventorySignals

```python
class InventorySignals(BaseModel):
    created_at_old: bool  # 作成から 90 日以上
    no_recent_change: bool
    stopped_or_idle: bool
    few_dependencies: bool
    low_usage_signal: bool | None  # 利用実態シグナル（未提供の場合 None）
    relatively_high_cost: bool
```

### 3.6 Issue

```python
class Issue(BaseModel):
    issue_id: str
    issue_type: str  # "cost_spike" / "cost_high_persistent" / "limit_near_exhaustion" / "cleanup_candidate"
    severity: str  # "high" / "medium" / "low"
    priority_score: int  # 0〜100
    summary: str
    affected_resources: list[AffectedResource]
    owner_candidates: list[OwnerCandidate]
    main_evidence: list[str]
    recommended_action: str
    requires_notification: bool
    cost_impact: CostImpact | None
    limit_impact: LimitImpact | None
    cleanup_score: int | None
```

---

## 4. Converged Database 活用マッピング

| データ特性 | 格納方式 | テーブル |
|------------|----------|----------|
| コスト集計値（ランキング・比較） | Relational | cq_cost_metrics |
| limit 状態（使用率計算・フィルタ） | Relational | cq_limit_metrics |
| issue ヘッダ（優先度ソート・集計） | Relational | cq_issue_headers |
| issue 詳細（根拠・推奨アクション） | JSON | cq_issue_details.detail_json |
| 評価フォーカス設定 | JSON | cq_evaluation_runs.focus_json |
| 評価完了度情報 | JSON | cq_evaluation_runs.completeness_json |
| 応答キャッシュ | JSON | cq_response_cache.result_json |

# CQ: Cost & Quota Agent 仕様書

| 項目 | 内容 |
|------|------|
| ドキュメントID | SPEC-CQ-v1.0 |
| 対象エージェント | Cost & Quota Agent (CQ) |
| 開発フェーズ | Phase 1 |
| 自律度 | Read Only |
| 最終更新 | 2026-03-22 |

---

## 1. エージェント概要

### 1.1 役割

OCIテナントのコスト分析・予測およびService Limit監視を行う読み取り専用エージェント。コスト増減の要因分析、将来コストの予測、サービス制限の閾値監視、推奨アクションの提示を担当する。

### 1.2 Agent Card

```json
{
  "name": "Cost & Quota",
  "description": "OCIテナントのコスト分析・予測およびService Limit監視を行う。",
  "url": "https://<cq-endpoint>/.well-known/agent-card.json",
  "capabilities": {
    "streaming": true,
    "pushNotifications": false
  },
  "skills": [
    {
      "id": "cost-analysis",
      "name": "Cost Analysis",
      "description": "テナント全体または指定スコープのコストを取得し、期間比較（前月比・前年同月比）で差分を分析する"
    },
    {
      "id": "cost-forecast",
      "name": "Cost Forecast",
      "description": "過去のコスト傾向から今後のコスト推移を予測する（線形回帰ベース、異常値自動除外、参考値として提示）"
    },
    {
      "id": "limit-monitor",
      "name": "Service Limit Monitor",
      "description": "Service Limitに対する現在の利用状況を取得し、閾値超過・閾値接近のサービスを検出する"
    },
    {
      "id": "recommend-actions",
      "name": "Recommend Actions",
      "description": "コスト・制限の問題に対する推奨アクション（リソース削除依頼、SR起票等）を生成する"
    }
  ],
  "defaultInputModes": ["text"],
  "defaultOutputModes": ["text", "data"]
}
```

### 1.3 利用シナリオ

| シナリオ | 利用パターン | 呼び出し元 |
|----------|-------------|------------|
| S1 棚卸し | オーケストレーターから委託（コスト分析、予測、制限監視、推奨アクション） | ORCH |
| S2-B キャッチアップ | ENVエージェントからピアツーピア（制約情報参照） | ENV |

---

## 2. スキル詳細仕様

### 2.1 cost-analysis（コスト分析）

#### 目的

テナント全体または指定スコープのコストを取得し、期間比較で差分を分析する。

#### Task入出力コントラクト

**Input（Message）**:

| パラメータ | 型 | 必須 | 説明 |
|------------|------|------|------|
| period | object | はい | 分析期間 `{ "start": "2026-01-01", "end": "2026-01-31" }` |
| comparison_period | object | いいえ | 比較対象期間。未指定時は前月を自動設定 |
| scope | string | いいえ | スコープ: `"tenancy"` / `"compartment"` / `"tag"`。デフォルト: `"tenancy"` |
| scope_filter | object | いいえ | スコープの詳細条件（コンパートメントOCID、タグキー・バリュー等） |
| granularity | string | いいえ | `"DAILY"` / `"MONTHLY"`。デフォルト: `"MONTHLY"` |

**Output（Artifact）**:

```json
{
  "artifact_type": "cost_report",
  "version": "1.0",
  "agent_id": "CQ",
  "created_at": "<ISO 8601>",
  "data": {
    "period": { "start": "2026-01-01", "end": "2026-01-31" },
    "comparison_period": { "start": "2025-12-01", "end": "2025-12-31" },
    "total_cost": {
      "current": 125000.50,
      "previous": 110000.00,
      "delta": 15000.50,
      "delta_percent": 13.6,
      "currency": "JPY"
    },
    "cost_by_service": [
      {
        "service_name": "Compute",
        "current_cost": 50000.00,
        "previous_cost": 42000.00,
        "delta": 8000.00,
        "delta_percent": 19.0
      }
    ],
    "top_cost_resources": [
      {
        "resource_ocid": "ocid1.instance.oc1.ap-tokyo-1.xxx",
        "resource_name": "gpu-instance-01",
        "resource_type": "Instance",
        "cost": 25000.00,
        "cost_percent_of_total": 20.0
      }
    ]
  }
}
```

#### 対応する要件

| 要件ID | 要件 |
|--------|------|
| S1-F01 | テナント全体のコスト情報を取得し、期間比較で差分を提示 |
| S1-F02 | コスト増減の要因となったリソースを特定 |

---

### 2.2 cost-forecast（コスト予測）

#### 目的

過去のコスト傾向から今後のコスト推移を予測する。

#### Task入出力コントラクト

**Input（Message）**:

| パラメータ | 型 | 必須 | 説明 |
|------------|------|------|------|
| forecast_months | int | いいえ | 予測対象月数（デフォルト: 3） |
| scope | string | いいえ | スコープ。`cost-analysis` と同様 |
| scope_filter | object | いいえ | スコープ詳細条件 |
| lookback_months | int | いいえ | 予測に使用する過去データの月数（デフォルト: 6） |

**Output（Artifact）**:

```json
{
  "artifact_type": "cost_report",
  "version": "1.0",
  "agent_id": "CQ",
  "created_at": "<ISO 8601>",
  "data": {
    "forecast": [
      {
        "month": "2026-04",
        "predicted_cost": 130000.00,
        "confidence_lower": 120000.00,
        "confidence_upper": 140000.00
      },
      {
        "month": "2026-05",
        "predicted_cost": 135000.00,
        "confidence_lower": 122000.00,
        "confidence_upper": 148000.00
      }
    ],
    "method": "linear_regression",
    "excluded_months": [
      {
        "month": "2025-11",
        "cost": 250000.00,
        "reason": "Detected as anomaly (>2σ from trend)"
      }
    ],
    "disclaimer": "本予測は過去の傾向に基づく参考値であり、精度を保証するものではありません。"
  }
}
```

#### 予測ロジック

1. 過去 `lookback_months` 月分の月額コストを取得
2. 異常値検出: 平均 ±2σ を超える月をスパイク月として自動除外
3. 残った月のデータに対して線形回帰を適用
4. `forecast_months` 月先までの予測値と信頼区間を算出
5. **精度保証は行わない**: 結果には常にdisclaimerを付与

#### 対応する要件

| 要件ID | 要件 |
|--------|------|
| S1-F07 | コスト傾向から今後のコスト推移を予測。線形回帰ベース、異常値自動除外、参考値として提示 |

---

### 2.3 limit-monitor（サービス制限監視）

#### 目的

Service Limitに対する現在の利用状況を取得し、閾値超過・閾値接近のサービスを検出する。

#### Task入出力コントラクト

**Input（Message）**:

| パラメータ | 型 | 必須 | 説明 |
|------------|------|------|------|
| threshold_percent | int | いいえ | 検出閾値（デフォルト: 80）。この割合以上の利用率のサービスを検出 |
| regions | string[] | いいえ | 対象リージョン。未指定時は全サブスクライブ済みリージョン |

**Output（Artifact）**:

```json
{
  "artifact_type": "cost_report",
  "version": "1.0",
  "agent_id": "CQ",
  "created_at": "<ISO 8601>",
  "data": {
    "threshold_percent": 80,
    "alerts": [
      {
        "service_name": "Compute",
        "limit_name": "vm-standard-e4-flex-count",
        "region": "ap-tokyo-1",
        "limit_value": 50,
        "current_usage": 48,
        "usage_percent": 96.0,
        "status": "exceeded",
        "scope_type": "AD",
        "availability_domain": "AP-TOKYO-1-AD-1"
      },
      {
        "service_name": "BlockStorage",
        "limit_name": "total-storage-gb",
        "region": "ap-tokyo-1",
        "limit_value": 10000,
        "current_usage": 8500,
        "usage_percent": 85.0,
        "status": "approaching"
      }
    ],
    "summary": {
      "total_limits_checked": 250,
      "exceeded_count": 1,
      "approaching_count": 3
    },
    "quota_constraints": [
      {
        "quota_name": "member-yuki.sogawa_quota",
        "compartment_path": "member:yuki.sogawa",
        "statements": [
          {"service": "compute-core", "limit": "/*-core-count*/", "value": 3},
          {"service": "block-storage", "limit": "total-storage-gb", "value": 1000}
        ]
      }
    ]
  }
}
```

#### ステータス定義

| ステータス | 条件 |
|------------|------|
| `exceeded` | usage_percent ≥ 100% |
| `approaching` | threshold_percent ≤ usage_percent < 100% |
| `normal` | usage_percent < threshold_percent（出力に含めない） |

#### 対応する要件

| 要件ID | 要件 |
|--------|------|
| S1-F06 | サービス制限に対する利用状況を取得し、閾値超過・接近のリソースを検出 |

---

### 2.4 recommend-actions（推奨アクション）

#### 目的

コスト分析やサービス制限監視の結果に基づき、推奨アクションを生成する。

#### Task入出力コントラクト

**Input（Message）**:

| パラメータ | 型 | 必須 | 説明 |
|------------|------|------|------|
| source_artifact | object | はい | `cost-analysis` または `limit-monitor` の結果Artifact |
| context | string | いいえ | 追加のコンテキスト情報（例: 「年度末でコスト削減が求められている」） |

**Output（Artifact）**:

```json
{
  "artifact_type": "action_plan",
  "version": "1.0",
  "agent_id": "CQ",
  "created_at": "<ISO 8601>",
  "data": {
    "actions": [
      {
        "action_id": "ACT-001",
        "action_type": "resource_review",
        "priority": "high",
        "target_resource": {
          "ocid": "ocid1.instance.oc1.ap-tokyo-1.xxx",
          "name": "gpu-instance-01",
          "resource_type": "Instance"
        },
        "description": "月額コスト25,000円のGPUインスタンス。利用状況を確認し、不要であれば停止・削除を検討してください。",
        "estimated_savings": 25000.00
      },
      {
        "action_type": "service_request",
        "priority": "high",
        "target_service": "Compute",
        "limit_name": "vm-standard-e4-flex-count",
        "description": "Computeインスタンス数がService Limitの96%に達しています。Service Limit引き上げのSR（Service Request）起票を推奨します。",
        "sr_template": {
          "subject": "Service Limit引き上げ申請: vm-standard-e4-flex-count (ap-tokyo-1)",
          "body_template": "..."
        }
      },
      {
        "action_type": "cost_optimization",
        "priority": "medium",
        "description": "STOPPEDステータスが30日以上継続しているインスタンスが5台あります。不要であれば削除を検討してください。",
        "target_resources": ["ocid1...", "ocid1..."]
      }
    ]
  }
}
```

#### アクションタイプ定義

| action_type | 説明 | 優先度決定基準 |
|-------------|------|----------------|
| resource_review | リソースの利用状況確認・削除検討 | コスト上位 or 長期未使用 |
| service_request | SR起票推奨 | 制限超過 or 90%以上 |
| cost_optimization | コスト最適化提案 | STOPPEDリソース、未使用ボリューム等 |
| tag_remediation | タグ未設定リソースへのタグ付け推奨 | ガバナンス観点 |

#### 対応する要件

| 要件ID | 要件 |
|--------|------|
| S1-F08 | 推奨アクション（リソース削除依頼、SR起票など）を提示 |

---

## 3. MCPツール（内部）

| MCPツール | OCI API | 用途 |
|-----------|---------|------|
| query-cost | Cost Management API | コストデータ取得 |
| list-budgets | Cost Management API | 予算情報取得 |
| list-usage-reports | Cost Management API | 使用量レポート取得 |
| list-service-limits | Limits API | サービス制限一覧取得 |
| get-resource-availability | Limits API | リソース可用性（現在の使用量）取得 |
| list-quota-policies | Quotas API | クォータポリシー取得 |

---

## 4. ピアツーピア連携仕様

### 4.1 RIエージェントへの呼び出し（S1）

**ユースケース**: コスト分析結果の上位リソースについて詳細情報を取得する場合

**呼び出しパターン**:
- CQ → RI.resource-search（コスト高リソースの詳細情報取得）

### 4.2 ENVエージェントからの呼び出し（S2-B）

**ユースケース**: 新メンバーが環境の制約情報を確認する場合

**呼び出しパターン**:
- ENV → CQ.limit-monitor（クォータ残量確認）

---

## 5. 非機能要件

| ID | 要件 | 備考 |
|----|------|------|
| CQ-NF01 | すべての操作はRead Only。コスト設定・制限変更は行わない | S1-NF01準拠 |
| CQ-NF02 | 月次実行を基本としつつ、任意タイミングでのアドホック実行にも対応 | S1-NF02準拠 |
| CQ-NF03 | コスト分析結果は履歴として保持し、過去結果との比較に利用可能とする。保持期間は最低13ヶ月 | S1-NF03準拠 |
| CQ-NF04 | コスト予測は参考値であり、精度保証は行わない旨をdisclaimerとして付与 | S1-F07準拠 |

---

## 6. セキュリティ要件

| ID | 要件 |
|----|------|
| SEC-01 | 最小権限の専用認証情報を使用 |
| SEC-03 | 操作ログは監査証跡として記録 |

### 6.1 必要なOCI IAMポリシー例

```
Allow dynamic-group cq-agent-dg to read usage-reports in tenancy
Allow dynamic-group cq-agent-dg to read usage-budgets in tenancy
Allow dynamic-group cq-agent-dg to read limits in tenancy
Allow dynamic-group cq-agent-dg to read resource-availability in tenancy
Allow dynamic-group cq-agent-dg to read quotas in tenancy
```

---

## 7. エラーハンドリング

| エラー種別 | 処理 |
|------------|------|
| OCI APIレート制限（429） | exponential backoffでリトライ（最大3回） |
| OCI API認証エラー（401/403） | Taskを `failed` に遷移。エラー詳細をArtifactに含める |
| コストデータ未生成（当月分） | 利用可能な最新データまでで分析し、データ不完全である旨をArtifactに含める |
| 予測用データ不足（lookback_months分のデータがない） | 利用可能な月数で予測し、信頼性が低い旨を警告 |
| ステップ数ガードレール超過 | 即座にTaskを `failed` に遷移。部分結果をArtifactに含める |

---

## 8. データ保持

| ID | 要件 |
|----|------|
| DATA-01 | コスト分析結果、予測結果、制限監視結果は履歴として保持 |
| DATA-02 | 保持期間は最低13ヶ月 |
| DATA-03 | 時系列で比較可能な形式で蓄積（トレンド分析・コスト予測のインプット） |
| DATA-04 | 共有データストアに格納し、他エージェントから参照可能 |

---

## 9. Observability

| 項目 | 仕様 |
|------|------|
| トレーシング | ORCHから伝搬されたW3C traceparentを使用 |
| ロギング | API呼び出し、分析条件、検出アラート件数をログに記録 |
| メトリクス | 分析実行時間、検出アラート件数、APIエラー率を収集 |

---

## 10. 外部依存

| 依存先 | 種別 | 備考 |
|--------|------|------|
| OCI Cost Management API | MCP | コスト分析・予測 |
| OCI Limits & Quotas API | MCP | 制限監視 |
| RI Agent | A2A | コスト要因リソースの詳細取得（ピアツーピア） |
| ORCH Agent | A2A | Task受信元 |
| 共有データストア | 内部 | 結果履歴保持 |

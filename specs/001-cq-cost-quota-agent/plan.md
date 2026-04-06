# Implementation Plan: CQ（Cost & Quota Agent）

**Branch**: `001-cq-cost-quota-agent` | **Date**: 2026-04-03 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-cq-cost-quota-agent/spec.md`

## Summary

CQ は OCI テナントのコスト分析・予測、service limit/quota 監視、棚卸し候補評価を行い、issue 生成・優先順位付け・推奨アクション生成を提供する Read Only エージェントである。ルールベース + 簡易予測でスコアリングを行い、A2A（HTTP）経由で ORCH に issue と推奨アクションを返す。データストアは Oracle Database（Relational 主体 + JSON 補助）を使用し、Chainlit による単体 UI も提供する。

## Technical Context

**Language/Version**: Python 3.11+
**Primary Dependencies**: FastAPI, Pydantic, SQLAlchemy, oracledb, httpx, Chainlit, LiteLLM
**Storage**: Oracle Database（CQ スキーマ、Relational 主体 + JSON 補助）
**Testing**: pytest（単体・結合）、Playwright（E2E）
**Target Platform**: Linux（OKE / Kubernetes）
**Project Type**: web-service（A2A エージェント + Chainlit UI）
**Performance Goals**: 評価リクエストに対し 30 秒以内に応答（PoC 水準）
**Constraints**: Read Only（OCI リソースへの変更操作禁止）、Instance Principal 認証基本
**Scale/Scope**: 単一テナント対象、PoC フェーズ

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則 | 状態 | 備考 |
|------|------|------|
| I. テスト完全パスによる完了定義 | ✅ 準拠予定 | pytest（単体・結合）+ Playwright（E2E）を計画。全テストパスを完了条件とする |
| II. E2E テスト必須検証 | ✅ 準拠予定 | Kubernetes デプロイ後の Playwright E2E を 20 シナリオ以上実施予定 |
| III. 修正ループの徹底 | ✅ 準拠予定 | テスト失敗時は原因特定→修正→再テストのサイクルを徹底する |
| IV. 不明点の事前確認 | ✅ 準拠済み | spec.md の Clarifications で閾値・スコア範囲・データ期間等を事前確認済み |
| V. 日本語ドキュメント | ✅ 準拠予定 | 仕様書・設計書・テスト計画書等は日本語で作成する |

**ゲート判定: PASS** — 全原則に対して準拠計画あり。違反なし。

## Project Structure

### Documentation (this feature)

```text
specs/001-cq-cost-quota-agent/
├── plan.md              # 本ファイル
├── research.md          # Phase 0 出力
├── data-model.md        # Phase 1 出力
├── quickstart.md        # Phase 1 出力
├── contracts/           # Phase 1 出力
└── tasks.md             # Phase 2 出力（/speckit.tasks で生成）
```

### Source Code (repository root)

```text
src/
├── api/                 # FastAPI ルーター、A2A エンドポイント
│   ├── routes/
│   │   ├── tasks.py     # POST /tasks, GET /tasks/{id}, POST /tasks/{id}/cancel
│   │   ├── health.py    # GET /health
│   │   └── agent_card.py # GET /agent-card
│   └── dependencies.py
├── models/              # Pydantic モデル（リクエスト・レスポンス・内部）
│   ├── issue.py
│   ├── cost.py
│   ├── limit.py
│   ├── cleanup.py
│   └── task.py
├── services/            # ビジネスロジック
│   ├── cost_analyzer.py
│   ├── cost_forecaster.py
│   ├── limit_monitor.py
│   ├── cleanup_evaluator.py
│   ├── issue_generator.py
│   ├── scoring.py
│   └── evaluation_orchestrator.py
├── collectors/          # OCI データ取得
│   ├── cost_collector.py
│   └── limit_collector.py
├── db/                  # DB アクセス層
│   ├── session.py
│   ├── repositories/
│   └── schemas/         # SQLAlchemy テーブル定義
├── auth/                # 認証（Instance Principal / API Key）
├── cache/               # 応答キャッシュ
├── ui/                  # Chainlit UI
│   └── app.py
├── query_service/       # UI 向けクエリサービス
├── observability/       # ログ・メトリクス
├── config.py            # 設定管理
└── main.py              # アプリケーションエントリーポイント

tests/
├── unit/                # 単体テスト
│   ├── test_cost_analyzer.py
│   ├── test_limit_monitor.py
│   ├── test_cleanup_evaluator.py
│   ├── test_issue_generator.py
│   └── test_scoring.py
├── integration/         # 結合テスト
│   ├── test_api_endpoints.py
│   ├── test_db_repositories.py
│   └── test_evaluation_flow.py
└── e2e/                 # E2E テスト
    ├── playwright/
    └── scenarios/
```

**Structure Decision**: 単一プロジェクト構成を採用。技術仕様書の推奨モジュール構成（§22）に準拠しつつ、`src/` 配下に整理。`collectors/` でデータ取得、`services/` で評価ロジック、`api/` で A2A エンドポイントを分離する。

## Complexity Tracking

> 違反なし。追加の正当化は不要。

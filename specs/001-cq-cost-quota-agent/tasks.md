# Tasks: CQ（Cost & Quota Agent）

**Input**: Design documents from `/specs/001-cq-cost-quota-agent/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Constitution（原則 I, II）およびテスト実施ルールドキュメントにより、全レベルのテストを必須とする。

**Organization**: タスクはユーザーストーリー単位で整理。各ストーリーは独立して実装・テスト可能。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 並列実行可能（異なるファイル、依存なし）
- **[Story]**: 所属ユーザーストーリー（US1〜US5）

---

## Phase 1: Setup（プロジェクト初期化）

**Purpose**: プロジェクト構造の作成と依存関係の設定

- [x] T001 plan.md のプロジェクト構造に従い src/ および tests/ のディレクトリツリーを作成する
- [x] T002 Python プロジェクトを初期化し pyproject.toml に FastAPI, Pydantic, SQLAlchemy, oracledb, httpx, Chainlit, LiteLLM, pytest, playwright の依存関係を定義する
- [x] T003 [P] requirements.txt を生成し、開発用依存（pytest, playwright, ruff, mypy）を requirements-dev.txt に分離する
- [x] T004 [P] ruff による linting と formatting の設定を pyproject.toml に追加する
- [x] T005 [P] Dockerfile を作成し、src/ をコピーして uvicorn で起動するコンテナイメージを定義する
- [x] T006 [P] k8s/ ディレクトリに Deployment, Service, Ingress の基本マニフェストを作成する

---

## Phase 2: Foundational（基盤構築）

**Purpose**: 全ユーザーストーリーの前提となるコアインフラストラクチャ

**⚠️ CRITICAL**: このフェーズが完了するまでユーザーストーリーの実装を開始してはならない

- [x] T007 src/config.py に環境変数ベースの設定管理（DB接続、OCI認証、LiteLLM、キャッシュTTL等）を実装する
- [x] T008 [P] src/db/session.py に SQLAlchemy + oracledb による非同期セッション管理を実装する
- [x] T009 [P] src/auth/__init__.py に Instance Principal / API Key の切り替え認証クライアントを実装する
- [x] T010 [P] src/observability/__init__.py に構造化ログ設定とメトリクス基盤を実装する
- [x] T011 src/models/task.py に A2A Task モデル（TaskRequest, TaskResponse, TaskStatus enum）を Pydantic で定義する
- [x] T012 src/main.py に FastAPI アプリケーションのエントリーポイントを実装する（CORS、ミドルウェア、ルーター登録）
- [x] T013 [P] src/api/routes/health.py に GET /health エンドポイントを実装する
- [x] T014 [P] src/api/routes/agent_card.py に GET /agent-card エンドポイントを contracts/a2a-task-api.md の仕様に従い実装する
- [x] T015 [P] src/api/dependencies.py に Bearer Token 認証の依存性注入を実装する
- [x] T016 [P] src/cache/__init__.py に query_hash ベースの応答キャッシュ機構を実装する
- [x] T017 src/db/schemas/base.py に SQLAlchemy Base と共通カラム（created_at, updated_at）のミックスインを定義する
- [x] T018 tests/unit/test_config.py に設定管理の単体テストを実装する
- [x] T019 [P] tests/unit/test_health.py に /health エンドポイントの単体テストを実装する
- [x] T020 [P] tests/unit/test_agent_card.py に /agent-card エンドポイントの単体テストを実装する

**Checkpoint**: 基盤完了。/health と /agent-card が応答し、DB 接続・認証・キャッシュが機能する状態

---

## Phase 3: User Story 1 — コスト差分分析と増加要因の把握 (Priority: P1) 🎯 MVP

**Goal**: 指定期間のコスト差分を計算し、増加要因の上位サービスを特定して返す

**Independent Test**: テナント全体・コンパートメント別・サービス別のコスト差分を計算し、増加要因の上位サービスを差分額とともに返すことで単独検証できる

### テスト（US1）

- [x] T021 [P] [US1] tests/unit/test_cost_analyzer.py にコスト差分計算・増加要因特定・欠損期間処理の単体テストを実装する
- [x] T022 [P] [US1] tests/unit/test_cost_collector.py にコストデータ取得（正常・欠損・障害時）の単体テストをモックで実装する
- [x] T023 [P] [US1] tests/integration/test_cost_flow.py にコスト取得→差分計算→結果返却の結合テストを実装する

### 実装（US1）

- [x] T024 [P] [US1] src/models/cost.py に CostSummary, CostDriver, CostDelta, Period モデルを data-model.md §3.1 に従い Pydantic で定義する
- [x] T025 [P] [US1] src/db/schemas/cost_snapshot.py に cq_cost_snapshots テーブルを data-model.md §2.1 に従い SQLAlchemy で定義する
- [x] T026 [P] [US1] src/db/schemas/cost_metric.py に cq_cost_metrics テーブルを data-model.md §2.2 に従い SQLAlchemy で定義する
- [x] T027 [US1] src/db/repositories/cost_repository.py にコストスナップショット・メトリクスの CRUD リポジトリを実装する
- [x] T028 [US1] src/collectors/cost_collector.py に OCI Usage API（oci.usage_api.UsageapiClient）経由のコストデータ取得を research.md §1 に従い実装する
- [x] T029 [US1] src/services/cost_analyzer.py に期間比較によるコスト差分計算、dimension 別集計、増加要因上位抽出（top_drivers）を実装する
- [x] T030 [US1] src/services/cost_analyzer.py にコストデータ欠損時の部分評価と欠損期間明示（FR-017）を追加する

**Checkpoint**: コスト差分分析が単独で機能。テナント全体・コンパートメント別・サービス別の差分と増加要因を返せる

---

## Phase 4: User Story 2 — service limit / quota リスク評価 (Priority: P2)

**Goal**: 各サービスの利用状況と上限を比較し、逼迫リソースをリスクレベル付きで返す

**Independent Test**: service limit の利用率を計算し、リスクレベル（normal/approaching/critical/exceeded）の判定結果を返すことで単独検証できる

### テスト（US2）

- [x] T031 [P] [US2] tests/unit/test_limit_monitor.py に usage_ratio 計算・リスクレベル判定（80%/90%/100% 閾値）・部分取得時の処理の単体テストを実装する
- [x] T032 [P] [US2] tests/unit/test_limit_collector.py に limit データ取得（正常・一部失敗・全失敗）の単体テストをモックで実装する
- [x] T033 [P] [US2] tests/integration/test_limit_flow.py に limit 取得→リスク判定→結果返却の結合テストを実装する

### 実装（US2）

- [x] T034 [P] [US2] src/models/limit.py に LimitStatus, LimitRiskLevel enum を data-model.md §3.3 に従い Pydantic で定義する
- [x] T035 [P] [US2] src/db/schemas/limit_snapshot.py に cq_limit_snapshots テーブルを data-model.md §2.3 に従い SQLAlchemy で定義する
- [x] T036 [P] [US2] src/db/schemas/limit_metric.py に cq_limit_metrics テーブルを data-model.md §2.4 に従い SQLAlchemy で定義する
- [x] T037 [US2] src/db/repositories/limit_repository.py に limit スナップショット・メトリクスの CRUD リポジトリを実装する
- [x] T038 [US2] src/collectors/limit_collector.py に OCI Limits API（oci.limits.LimitsClient）経由の limit データ取得を research.md §2 に従い実装する
- [x] T039 [US2] src/services/limit_monitor.py に usage_ratio 計算、リスクレベル判定（normal < 0.8 ≤ approaching < 0.9 ≤ critical < 1.0 ≤ exceeded）、trend_direction 算出を実装する
- [x] T040 [US2] src/services/limit_monitor.py に一部サービスの limit 情報取得失敗時の部分評価と不完全性明示（FR-018）を追加する

**Checkpoint**: limit 監視が単独で機能。各サービスの usage_ratio とリスクレベルを返せる

---

## Phase 5: User Story 3 — 棚卸し候補の評価とスコアリング (Priority: P3)

**Goal**: RI の静的シグナルを入力として棚卸し候補度スコア（0〜100）を算出し、候補リストを返す

**Independent Test**: RI から受け取った静的シグナルを入力として棚卸し候補度スコアを計算し、候補リストを返すことで単独検証できる

### テスト（US3）

- [x] T041 [P] [US3] tests/unit/test_cleanup_evaluator.py に各シグナル別加点・複数シグナル総合判断・confidence 算出・RI データ不足時の処理の単体テストを実装する
- [x] T042 [P] [US3] tests/unit/test_scoring.py に棚卸しスコア計算（research.md §4 の重み付けテーブル準拠）と 0〜100 クリッピングの単体テストを実装する
- [x] T043 [P] [US3] tests/integration/test_cleanup_flow.py にシグナル入力→スコア計算→候補リスト返却の結合テストを実装する

### 実装（US3）

- [x] T044 [P] [US3] src/models/cleanup.py に InventoryCandidate, InventorySignals, ScoringBreakdown モデルを data-model.md §3.4, §3.5 に従い Pydantic で定義する
- [x] T045 [US3] src/services/scoring.py に棚卸しスコアリングエンジンを実装する（created_at_old: +20, no_recent_change: +20, stopped_or_idle: +25, few_dependencies: +10, low_usage_signal: +15, relatively_high_cost: +10、合計 0〜100 クリッピング）
- [x] T046 [US3] src/services/cleanup_evaluator.py に RI シグナルの受け取り、scoring.py 呼び出し、confidence 算出（提供シグナル数 / 全シグナル数）、候補リスト生成を実装する
- [x] T047 [US3] src/services/cleanup_evaluator.py に RI データ不足時の confidence 低下処理（FR-019）を追加する

**Checkpoint**: 棚卸し候補評価が単独で機能。シグナル入力からスコア付き候補リストを返せる

---

## Phase 6: User Story 4 — コスト予測（参考値） (Priority: P4)

**Goal**: 過去のコスト推移から次月の予測値と信頼度を参考値として返す

**Independent Test**: 過去のコスト推移データから次月の予測値・信頼度・注記を返すことで単独検証できる

**依存**: US1（コストデータ取得基盤を共有）

### テスト（US4）

- [x] T048 [P] [US4] tests/unit/test_cost_forecaster.py に線形回帰予測・IQR 異常値除去・3ヶ月未満の予測不可判定・confidence（R²ベース）算出の単体テストを実装する

### 実装（US4）

- [x] T049 [P] [US4] src/models/cost.py に CostForecast モデル（next_month_estimate, confidence, note, trend_direction, data_months_used）を追加する
- [x] T050 [US4] src/services/cost_forecaster.py に過去月次コスト推移に対する線形回帰（最小二乗法）予測を research.md §3 に従い実装する
- [x] T051 [US4] src/services/cost_forecaster.py に IQR 法による異常値除去、3ヶ月未満データの予測不可返却、R² ベースの confidence 変換（high/medium/low）を追加する
- [x] T052 [US4] src/services/cost_forecaster.py に予測結果が参考値であることを明示する note 生成を追加する

**Checkpoint**: コスト予測が単独で機能。過去データから次月予測値・信頼度・注記を返せる

---

## Phase 7: User Story 5 — issue 生成・優先順位付け・推奨アクション (Priority: P5)

**Goal**: コスト・limit・棚卸しの 3 観点で issue を生成し、優先度スコア付きで返す。推奨アクションと根拠を付与する

**Independent Test**: 各分析結果を入力として issue リストを生成し、優先度スコア・推奨アクション・根拠を含む形で返すことで単独検証できる

**依存**: US1, US2, US3, US4（各分析結果を入力として使用）

### テスト（US5）

- [x] T053 [P] [US5] tests/unit/test_issue_generator.py に issue_type 別の issue 生成、同一リソース複数 issue、issue 0 件の場合の単体テストを実装する
- [x] T054 [P] [US5] tests/unit/test_scoring_priority.py に cost_spike / limit_near_exhaustion / cleanup_candidate の優先度スコア計算（research.md §5 のルール準拠）の単体テストを実装する
- [x] T055 [P] [US5] tests/integration/test_evaluation_flow.py にコスト分析→limit 監視→棚卸し評価→issue 生成→優先順位付けの統合フローテストを実装する
- [x] T056 [P] [US5] tests/integration/test_api_endpoints.py に POST /tasks → GET /tasks/{id} の A2A タスクフロー結合テストを実装する

### 実装（US5）

- [x] T057 [P] [US5] src/models/issue.py に Issue, AffectedResource, OwnerCandidate, CostImpact, LimitImpact モデルを data-model.md §3.6 に従い Pydantic で定義する
- [x] T058 [P] [US5] src/db/schemas/issue_header.py に cq_issue_headers テーブルを data-model.md §2.5 に従い SQLAlchemy で定義する
- [x] T059 [P] [US5] src/db/schemas/issue_detail.py に cq_issue_details テーブル（JSON カラム）を data-model.md §2.6 に従い SQLAlchemy で定義する
- [x] T060 [P] [US5] src/db/schemas/issue_resource.py に cq_issue_resources テーブルを data-model.md §2.7 に従い SQLAlchemy で定義する
- [x] T061 [P] [US5] src/db/schemas/issue_owner.py に cq_issue_owners テーブルを data-model.md §2.8 に従い SQLAlchemy で定義する
- [x] T062 [P] [US5] src/db/schemas/evaluation_run.py に cq_evaluation_runs テーブルを data-model.md §2.9 に従い SQLAlchemy で定義する
- [x] T063 [US5] src/db/repositories/issue_repository.py に issue ヘッダ・詳細・リソース・オーナーの CRUD と優先度ランキング取得を実装する
- [x] T064 [US5] src/db/repositories/evaluation_repository.py に評価実行の CRUD と状態遷移管理を実装する
- [x] T065 [US5] src/services/scoring.py に issue_type 別の優先度スコア計算（cost_spike: delta_ratio/amount 加点、limit_near_exhaustion: usage_ratio 加点、cleanup_candidate: 棚卸しスコア直接使用）を research.md §5 に従い追加する
- [x] T066 [US5] src/services/issue_generator.py にコスト分析結果→cost_spike/cost_high_persistent issue 変換、limit 結果→limit_near_exhaustion issue 変換、棚卸し結果→cleanup_candidate issue 変換を実装する
- [x] T067 [US5] src/services/issue_generator.py に同一リソースへの複数 issue 生成（FR-012）と根拠（main_evidence）付与を実装する
- [x] T068 [US5] src/services/issue_generator.py に推奨アクション生成（「やや具体的」レベル、FR-015）を実装する
- [x] T069 [US5] src/services/evaluation_orchestrator.py に評価実行全体の統合オーケストレーション（cost→limit→cleanup→forecast→issue 生成→ランキング）を実装する
- [x] T070 [US5] src/services/evaluation_orchestrator.py に部分障害時の completeness 管理（コスト失敗→limit/cleanup のみ等）を追加する
- [x] T071 [US5] src/api/routes/tasks.py に POST /tasks（タスク作成）、GET /tasks/{task_id}（状態・結果取得）、POST /tasks/{task_id}/cancel（キャンセル）を contracts/a2a-task-api.md に従い実装する
- [x] T072 [US5] src/api/routes/tasks.py にタスク状態遷移（submitted→working→completed/failed/cancelled）と polling 対応を実装する

**Checkpoint**: 全 5 スキルが統合動作。ORCH からの tenant_issue_evaluation タスクで issue 一覧・優先順位・推奨アクションが返る

---

## Phase 8: Chainlit UI

**Purpose**: 単体 UI での対話的な評価結果確認

- [x] T073 [P] src/query_service/__init__.py に UI 向けクエリサービス（コスト差分サマリ、limit 状況、cleanup 候補、issue 詳細の取得）を実装する
- [x] T074 src/ui/app.py に Chainlit アプリケーションを実装する（初回問い合わせ→上位 issue 要約表示、コスト/limit/cleanup 起点ビュー切替、issue 深掘り、絞り込み条件入力、履歴参照）
- [x] T075 src/ui/app.py に LiteLLM 経由の自然言語問い合わせ補助と LLM 障害時の定型文フォールバックを追加する

**Checkpoint**: Chainlit UI で「今月のコスト増加要因を見せて」等の対話的操作が機能する

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: 品質向上、ドキュメント整備、デプロイ準備

- [x] T076 [P] src/db/schemas/response_cache.py に cq_response_cache テーブルを data-model.md §2.10 に従い SQLAlchemy で定義する
- [x] T077 [P] src/db/migrate.py にスキーママイグレーション（全テーブルの CREATE）を実装する
- [x] T078 [P] tests/unit/test_auth.py に認証切り替え（Instance Principal / API Key）の単体テストを実装する
- [x] T079 [P] tests/unit/test_cache.py にキャッシュ hit/miss/TTL 超過の単体テストを実装する
- [x] T080 tests/integration/test_db_repositories.py にコスト・limit・issue リポジトリの DB 結合テストを実装する
- [x] T081 [P] k8s/ の Deployment マニフェストに環境変数、readiness/liveness probe、リソース制限を追加する
- [x] T082 [P] k8s/ にモックエージェント（ORCH モック）の Deployment を作成し A2A 通信テスト用の Pod を定義する
- [x] T083 tests/e2e/scenarios/e2e_scenarios.md に E2E テストシナリオ（20 件以上）を test_rule_document.md のテンプレートに従い定義する
- [x] T084 tests/e2e/playwright/ に Playwright E2E テストコードを実装する（Ingress 経由接続、スクリーンショット取得含む）
- [x] T085 quickstart.md の手順に従い、ローカル起動→ヘルスチェック→タスク実行→UI アクセスの動作確認を実施する

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 依存なし — 即開始可能
- **Foundational (Phase 2)**: Setup 完了後に開始 — **全ユーザーストーリーをブロック**
- **US1 (Phase 3)**: Foundational 完了後に開始
- **US2 (Phase 4)**: Foundational 完了後に開始 — US1 と並列実行可能
- **US3 (Phase 5)**: Foundational 完了後に開始 — US1/US2 と並列実行可能
- **US4 (Phase 6)**: **US1 完了後** に開始（コストデータ取得基盤を共有）
- **US5 (Phase 7)**: **US1, US2, US3, US4 完了後** に開始（全分析結果を統合）
- **Chainlit UI (Phase 8)**: US5 完了後に開始（全スキルの結果を表示）
- **Polish (Phase 9)**: US5 完了後に開始

### User Story Dependencies

```
Phase 1 (Setup) → Phase 2 (Foundational)
                        │
                        ├── US1 (P1) ──┐
                        │               ├── US4 (P4) ──┐
                        ├── US2 (P2) ──┤               ├── US5 (P5) → UI (Phase 8) → Polish (Phase 9)
                        │               │               │
                        └── US3 (P3) ──┘───────────────┘
```

### Within Each User Story

- テストを先に記述し、FAIL することを確認
- モデル → リポジトリ → コレクター/サービス → API の順で実装
- コア実装 → エラーハンドリング → 統合の順で進める

### Parallel Opportunities

- **Phase 2 内**: T008, T009, T010, T013, T014, T015, T016 は並列実行可能
- **US1, US2, US3 は Foundational 完了後に並列実行可能**
- **各ストーリー内**: テストタスク（[P] マーク）は並列実行可能
- **各ストーリー内**: モデル・スキーマ定義タスク（[P] マーク）は並列実行可能

---

## Parallel Example: User Story 1

```text
# US1 のテストを並列で起動:
Task: "T021 tests/unit/test_cost_analyzer.py"
Task: "T022 tests/unit/test_cost_collector.py"
Task: "T023 tests/integration/test_cost_flow.py"

# US1 のモデル・スキーマを並列で起動:
Task: "T024 src/models/cost.py"
Task: "T025 src/db/schemas/cost_snapshot.py"
Task: "T026 src/db/schemas/cost_metric.py"
```

## Parallel Example: US1 + US2 + US3 を同時進行

```text
# Foundational 完了後、3 ストーリーを並列で開始:
Developer A: US1 (T021〜T030) — コスト差分分析
Developer B: US2 (T031〜T040) — limit リスク評価
Developer C: US3 (T041〜T047) — 棚卸し候補評価
```

---

## Implementation Strategy

### MVP First（User Story 1 のみ）

1. Phase 1: Setup 完了
2. Phase 2: Foundational 完了
3. Phase 3: User Story 1（コスト差分分析）完了
4. **STOP and VALIDATE**: コスト差分分析が単独で正しく動作することを検証
5. 動作確認できれば MVP としてデプロイ可能

### Incremental Delivery

1. Setup + Foundational → 基盤完了
2. US1 完了 → コスト差分分析が動作 → **MVP デモ可能**
3. US2 完了 → limit リスク評価が追加
4. US3 完了 → 棚卸し候補評価が追加
5. US4 完了 → コスト予測が追加
6. US5 完了 → issue 統合・優先順位付けが動作 → **フル機能デモ可能**
7. UI + Polish → Chainlit UI と E2E テスト → **PoC 完成**

### Parallel Team Strategy

```
Team 全員: Phase 1 (Setup) + Phase 2 (Foundational)
    ↓
Developer A: US1 (コスト差分) → US4 (コスト予測)
Developer B: US2 (limit 監視)
Developer C: US3 (棚卸し評価)
    ↓
全員合流: US5 (issue 統合) → UI → Polish → E2E
```

---

## Notes

- [P] タスク = 異なるファイルを対象とし、他タスクへの依存なし
- [Story] ラベルでタスクのトレーサビリティを確保
- 各ユーザーストーリーは独立して完了・テスト可能
- テストは先に記述し、FAIL を確認してから実装
- タスク完了ごとまたは論理グループごとにコミット
- チェックポイントで各ストーリーの独立動作を検証

# Research: CQ（Cost & Quota Agent）

**Branch**: `001-cq-cost-quota-agent` | **Date**: 2026-04-03

---

## 1. OCI コスト / Usage API の利用方式

### Decision
OCI Usage API（`oci.usage_api.UsageapiClient`）を使用し、`request_summarized_usages` でコスト集計を取得する。

### Rationale
- OCI SDK for Python が公式にサポートする API であり、テナント全体・コンパートメント別・サービス別の集計が可能
- granularity として DAILY / MONTHLY を指定でき、期間比較に適している
- Instance Principal 認証に対応しており、OKE 上での利用に適合する

### Alternatives Considered
- **Cost Management Export**: CSV エクスポートベースで柔軟性が低い。リアルタイム性に欠ける
- **Billing API**: 請求書レベルの粒度であり、サービス別・コンパートメント別の分析には不十分

---

## 2. OCI Service Limit / Quota API の利用方式

### Decision
`oci.limits.LimitsClient` の `list_limit_values` と `list_limit_definitions` を組み合わせて service limit を取得し、`oci.limits.QuotasClient` および `get_resource_availability` で compartment レベルの quota 制約と実効的なリソース上限を取得する。

### Rationale
- service limit は `LimitsClient` で取得でき、scope（AD / Region / Global）ごとの limit 値と usage を取得可能。実装済み
- quota は `QuotasClient` で compartment レベルの制約を取得する。実装済み。service limit と quota の両方を取得する
- `QuotasClient` は **HOME REGION** へのアクセスが必要であり、クライアント生成時にホームリージョンのエンドポイントを指定する
- `get_resource_availability` は `effective_quota_value`（quota ポリシー適用後の実効上限）、`available`、`used` を limit / compartment / AD の組み合わせごとに返す。これにより quota ステートメントによる実効制約を正確に把握できる
- OCI API Key 認証を Limits / Quotas API に使用する（Instance Principal では必要な権限が不足するため）
- usage_ratio の計算は `current_usage / limit_value` で行い、リスクレベル判定（80% / 90% / 100%）に直結する。quota 適用時は `effective_quota_value` を上限として評価する

### Alternatives Considered
- **Quota のみ**: compartment 制約だけでは全体の逼迫を把握できない
- **Monitoring Metrics 経由**: 間接的でデータ遅延が大きい

---

## 3. コスト予測ロジック

### Decision
直近 3〜6 ヶ月の月次コスト推移に対して線形回帰（最小二乗法）を適用し、次月の参考予測値を算出する。異常値除去には IQR（四分位範囲）法を使用する。

### Rationale
- PoC では説明可能性を最優先するため、シンプルな線形回帰が適切
- IQR 法による異常値除去は統計的に堅実かつ実装が容易
- 3 ヶ月未満のデータでは予測不可として返す（spec 記載の要件）
- confidence は決定係数 R² をベースに high / medium / low に変換する

### Alternatives Considered
- **指数平滑法**: 季節性を考慮できるが PoC には過剰
- **ARIMA**: 統計的に強力だが、データ量が少ない PoC では不安定
- **単純移動平均**: 方向性は出せるが予測値の算出に不向き

---

## 4. 棚卸しスコアリングロジック

### Decision
加点方式のルールベーススコアリングを採用する。各シグナルに固定の重み付けを行い、合計を 0〜100 にクリッピングする。

### Rationale
- spec で定義された `InventorySignals`（created_at_old, no_recent_change, stopped_or_idle, few_dependencies, low_usage_signal, relatively_high_cost）をそのまま入力とする
- 説明可能性を重視し、「どのシグナルが何点寄与したか」を根拠として返せる
- 初期の重み付けは固定値とし、運用を通じて調整する（spec の Assumptions に記載）

### Scoring Design
| シグナル | 基本点 | 備考 |
|----------|--------|------|
| created_at_old（90日以上） | +20 | 作成から90日以上で該当 |
| no_recent_change | +20 | 直近変更なし |
| stopped_or_idle | +25 | 停止・アイドル状態 |
| few_dependencies | +10 | 依存先が少ない |
| low_usage_signal | +15 | 利用実態シグナルが低い |
| relatively_high_cost | +10 | 相対的に高コスト |

合計を 0〜100 にクリッピング。confidence は提供されたシグナル数 / 全シグナル数で算出。

### Alternatives Considered
- **ML ベース**: データ量不足、説明可能性低下
- **単一条件判定**: 複数シグナル総合判断の要件（FR-010）を満たせない

---

## 5. issue 優先度スコアリング

### Decision
issue_type ごとに異なるスコアリングルールを適用し、0〜100 の整数スコアを算出する。

### Rationale
- コスト系は delta_ratio と delta_amount を主要因子とする
- limit 系は usage_ratio と headroom を主要因子とする
- 棚卸し系は棚卸しスコアをそのまま利用する
- 各 issue_type 間の優先度比較は、severity（high/medium/low）を第一キー、スコアを第二キーとする

### Priority Scoring Rules
#### cost_spike
- delta_ratio > 50%: +40
- delta_ratio > 30%: +25
- delta_amount > $1000: +30
- delta_amount > $500: +15
- 連続増加傾向: +15
- 重要サービス: +15

#### limit_near_exhaustion
- usage_ratio >= 100%: +50（超過）
- usage_ratio >= 90%: +40（逼迫）
- usage_ratio >= 80%: +25（接近）
- 増加傾向: +20
- 重要サービス: +15

#### cleanup_candidate
- 棚卸しスコアをそのまま使用（0〜100）

### Alternatives Considered
- **統一スコアリング**: issue_type の特性を反映しにくい
- **LLM ベースランキング**: 再現性・説明可能性が低い

---

## 6. A2A 通信方式

### Decision
ADK（Agent Development Kit）ベースの HTTP Task API を使用する。ORCH からの評価依頼を `POST /tasks` で受け付け、評価結果を返す。

### Rationale
- 技術仕様書（§11）で定義された API 仕様に準拠する
- Task の状態管理（submitted → working → completed / failed）を行い、重い評価は polling で対応
- Agent Card（`GET /agent-card`）でスキル一覧を公開する

### Alternatives Considered
- **gRPC**: Kubernetes 内通信には適するが、PoC では HTTP の方がデバッグしやすい
- **メッセージキュー**: 非同期通信だが、PoC の同期中心の方針に合わない

---

## 7. Oracle Database の利用方式

### Decision
SQLAlchemy + oracledb ドライバを使用し、Relational テーブルと JSON カラムを組み合わせる。

### Rationale
- 技術仕様書（§12, §13）で定義された「Relational 主体 + JSON 補助」方針に準拠
- コスト集計・limit 状態・issue ランキングは Relational で構造化
- issue 詳細・根拠・推奨アクションは JSON で柔軟に保持
- SQLAlchemy の JSON type サポートを活用し、Oracle の JSON カラムにマッピング

### Alternatives Considered
- **全 JSON**: 集計・ランキングクエリが非効率
- **全 Relational**: issue 詳細の柔軟性が失われる
- **別データストア併用**: Converged Database の訴求に反する

---

## 8. LLM 利用方式

### Decision
LiteLLM 経由で LLM に接続し、issue サマリ文生成・推奨アクション文面生成・UI の自然言語問い合わせ補助に限定使用する。

### Rationale
- 技術仕様書（§18）の方針に準拠し、評価コアはルールベースで実装
- LLM は文章生成の補助に限定し、判定・スコアリング・ランキングには使用しない
- LLM 障害時は定型文でフォールバック（技術仕様書 §20.2）

### Alternatives Considered
- **LLM 中心の評価**: 再現性・説明可能性が低く、PoC の方針に合わない
- **LLM なし**: サマリ文の自然さが低下し、UI 体験が劣化する

---

## 9. 認証方式

### Decision
OCI API 呼び出しには Instance Principal を基本とし、必要時のみ API Key にフォールバック。A2A 認証は Bearer Token を使用する。

### Rationale
- 技術仕様書（§17）に準拠
- OKE 上での運用では Instance Principal が最も自然
- A2A 認証は PoC では Bearer Token で十分。本番では mTLS への移行を推奨

### Alternatives Considered
- **API Key のみ**: 鍵管理のリスクが高い
- **mTLS**: PoC では証明書管理が過剰

---

## 10. エラーハンドリング方針

### Decision
部分障害許容の方針を採用する。一部データ取得失敗時も、取得できた範囲で評価結果を返す。

### Rationale
- 技術仕様書（§20）の方針に準拠
- コストデータ取得失敗 → limit / cleanup のみ評価
- limit 取得失敗 → cost / cleanup のみ評価
- 各評価結果に `completeness` フィールドを含め、不完全性を明示する
- LLM 失敗時は定型文でサマリを返す

### Alternatives Considered
- **全失敗扱い**: ユーザー体験が悪化し、部分的な価値も提供できない
- **サイレント省略**: 不完全性が隠蔽され、誤判断のリスクがある

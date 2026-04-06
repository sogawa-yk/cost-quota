# クイックスタート: CQ（Cost & Quota Agent）

**Branch**: `001-cq-cost-quota-agent` | **Date**: 2026-04-03

---

## 1. 前提条件

- Python 3.11+
- Oracle Database（接続可能な状態）
- OCI テナントへのアクセス権（Instance Principal or API Key）
- LiteLLM エンドポイント（LLM 機能利用時）

---

## 2. セットアップ

### 2.1 リポジトリのクローンとブランチ切り替え

```bash
git clone <repository-url>
cd cost-quota
git checkout 001-cq-cost-quota-agent
```

### 2.2 仮想環境の作成と依存関係のインストール

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2.3 環境変数の設定

```bash
# Oracle Database
export CQ_DB_DSN="host:port/service_name"
export CQ_DB_USER="cq_user"
export CQ_DB_PASSWORD="<password>"

# OCI 認証（API Key 使用時）
export OCI_CONFIG_FILE="~/.oci/config"
export OCI_CONFIG_PROFILE="DEFAULT"

# OCI 認証（Instance Principal 使用時）
export CQ_AUTH_TYPE="instance_principal"

# LiteLLM
export LITELLM_API_BASE="http://litellm-service:4000"
export LITELLM_MODEL="gemini-2.5-pro"

# A2A 認証
export CQ_A2A_BEARER_TOKEN="<token>"

# アプリケーション設定
export CQ_LOG_LEVEL="INFO"
export CQ_CACHE_TTL_SECONDS="3600"
```

---

## 3. データベースの準備

```bash
# スキーマ作成（DDL 実行）
python -m src.db.migrate
```

---

## 4. 起動

### 4.1 API サーバー（A2A エンドポイント）

```bash
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

### 4.2 Chainlit UI

```bash
chainlit run src/ui/app.py --port 8001
```

---

## 5. 動作確認

### 5.1 ヘルスチェック

```bash
curl http://localhost:8000/health
```

期待レスポンス:
```json
{"status": "healthy", "version": "0.1.0"}
```

### 5.2 Agent Card

```bash
curl http://localhost:8000/agent-card
```

### 5.3 評価タスク実行

```bash
# タスク作成
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{
    "task_type": "tenant_issue_evaluation",
    "inputs": {
      "tenant_id": "ocid1.tenancy.oc1..example",
      "period": {"from": "2026-03-01", "to": "2026-03-31"},
      "focus": ["cost", "limits", "cleanup"]
    }
  }'

# タスク結果取得
curl http://localhost:8000/tasks/cq-task-001 \
  -H "Authorization: Bearer <token>"
```

### 5.4 Chainlit UI

ブラウザで `http://localhost:8001` にアクセスし、以下を入力:
- 「今月のコスト増加要因を見せて」
- 「limit 逼迫が近いものを見せて」
- 「cleanup 候補を優先順で見せて」

---

## 6. テスト実行

### 6.1 単体テスト

```bash
pytest tests/unit/ -v
```

### 6.2 結合テスト

```bash
pytest tests/integration/ -v
```

### 6.3 E2E テスト（ローカル）

```bash
# Playwright のインストール
pip install playwright
playwright install

# E2E テスト実行
pytest tests/e2e/playwright/ -v
```

---

## 7. Kubernetes デプロイ

### 7.1 コンテナイメージのビルドとプッシュ

```bash
docker build -t <registry>/cq-agent:latest .
docker push <registry>/cq-agent:latest
```

### 7.2 デプロイ

```bash
kubectl apply -f k8s/
```

### 7.3 Ingress 経由のアクセス確認

```bash
curl https://<ingress-host>/cq/health
```

---

## 8. 主要ディレクトリ構成

```
src/
├── api/          # FastAPI ルーター、A2A エンドポイント
├── models/       # Pydantic モデル
├── services/     # ビジネスロジック（評価・スコアリング）
├── collectors/   # OCI データ取得
├── db/           # DB アクセス層
├── auth/         # 認証
├── cache/        # 応答キャッシュ
├── ui/           # Chainlit UI
├── query_service/ # UI 向けクエリサービス
├── observability/ # ログ・メトリクス
├── config.py     # 設定管理
└── main.py       # エントリーポイント

tests/
├── unit/         # 単体テスト
├── integration/  # 結合テスト
└── e2e/          # E2E テスト
```

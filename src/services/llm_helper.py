"""LLM helper for CQ Agent.

Uses LiteLLM proxy for:
- Issue summary generation (§18.2)
- Recommended action text generation (§18.2)
- Natural language query interpretation for UI (§18.2)
- Evidence explanation formatting (§18.2)

Falls back to static templates on LLM failure (§20.2).
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import httpx

from src.config import get_settings

logger = logging.getLogger(__name__)


class LLMHelper:
    """LLM-assisted text generation with fallback to templates."""

    def __init__(self) -> None:
        settings = get_settings()
        self.api_base = settings.litellm_api_base
        self.model = settings.litellm_model
        self.api_key = settings.litellm_api_key

    def _call_llm(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """Call LiteLLM chat completion API. Returns None on failure."""
        if not self.api_base:
            return None

        try:
            with httpx.Client(timeout=30) as client:
                resp = client.post(
                    f"{self.api_base}/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 1024,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except Exception as e:
            logger.warning("LLM call failed, using fallback: %s", e)
            return None

    # ---------------------------------------------------------------
    # §18.2: Issue summary generation (single issue)
    # ---------------------------------------------------------------

    def generate_issue_summary(self, issue: Dict[str, Any]) -> str:
        """Generate a natural language summary for an issue."""
        return issue.get("summary", "")

    # ---------------------------------------------------------------
    # §18.2: Recommended action text generation (single issue)
    # ---------------------------------------------------------------

    def generate_recommended_action(self, issue: Dict[str, Any]) -> str:
        """Generate a recommended action text for an issue."""
        return issue.get("recommended_action", "")

    # ---------------------------------------------------------------
    # §18.2: Batch issue formatting (1 LLM call for multiple issues)
    # ---------------------------------------------------------------

    def format_issues_batch(self, issues: List[Dict[str, Any]]) -> Optional[str]:
        """Format multiple issues into a readable summary in a single LLM call."""
        system = (
            "あなたはOCIテナント管理の専門家です。\n"
            "以下のissue一覧を管理者向けにわかりやすくまとめてください。\n\n"
            "各issueについて:\n"
            "- 状況の簡潔なサマリ（LLMとして自然な日本語で）\n"
            "- 推奨アクション（「〜を検討してください」のような表現）\n"
            "をMarkdown形式で出力してください。\n"
            "優先度の高いものから順に番号付きで記載してください。"
        )
        compact_issues = []
        for i in issues[:5]:
            compact_issues.append({
                "issue_type": i.get("issue_type"),
                "summary": i.get("summary"),
                "priority_score": i.get("priority_score"),
                "severity": i.get("severity"),
                "main_evidence": i.get("main_evidence"),
                "recommended_action": i.get("recommended_action"),
                "cost_impact": i.get("cost_impact"),
                "limit_impact": i.get("limit_impact"),
                "cleanup_score": i.get("cleanup_score"),
            })
        user = json.dumps(compact_issues, ensure_ascii=False, default=str)

        return self._call_llm(system, user)

    # ---------------------------------------------------------------
    # §18.2: Natural language query interpretation for UI
    # ---------------------------------------------------------------

    def interpret_user_query(
        self, user_message: str, conversation_history: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """Interpret a user's natural language query and determine the intent.

        Returns a dict with:
        - intent: "cost" | "limits" | "cleanup" | "detail" | "full" | "out_of_scope"
        - filters: optional dict of filter parameters
        - original_message: the user's message
        """
        system = (
            "あなたはCQ Agent（Cost & Quota Agent）のUIアシスタントです。\n"
            "ユーザーのメッセージを解析し、以下のintentのいずれかをJSON形式で返してください。\n\n"
            "intents:\n"
            '- "cost": コスト増加要因の分析・issue検出に関する質問\n'
            '- "limits": service limit / quota の逼迫issue検出に関する質問\n'
            '- "cleanup": 棚卸し候補・整理対象のissue検出に関する質問\n'
            '- "detail": 直前のissueの詳細・深掘りの依頼\n'
            '- "full": テナント全体の評価・まとめの依頼\n'
            '- "data_cost": コスト合計・内訳・金額などのデータ参照質問（「今月のコストは？」「いくら？」等）\n'
            '- "data_limit": limit/quota の利用状況・残量のデータ参照質問（「quota残りは？」「limitの一覧」等）\n'
            '- "data_quota": 特定コンパートメントのquota制約の確認（「自分のquotaは？」「割り当ては？」等）\n'
            '- "out_of_scope": CQの対応範囲外の質問\n\n'
            "判断基準:\n"
            "- 問題点・issue・増加要因を聞いている → cost/limits/cleanup\n"
            "- 合計額・内訳・残量・一覧などデータそのものを聞いている → data_cost/data_limit/data_quota\n\n"
            "レスポンス形式（JSONのみ、他のテキスト不要）:\n"
            '{"intent": "data_quota", "filters": {"compartment": "yuki.sogawa"}}\n\n'
            "重要:\n"
            "- ユーザーがコンパートメント名やユーザー名に言及したら、filters.compartment に入れてください\n"
            "- 例: 「yuki.sogawaのquota」→ filters.compartment = \"sogawa\"\n"
            "- 例: 「自分のquota」→ filters.compartment は省略（全体を返す）\n"
            "- 会話履歴も考慮して、「この件」「さっきの」等の指示語を解決してください。"
        )

        history_text = ""
        if conversation_history:
            history_text = "\n\n過去の会話:\n"
            for msg in conversation_history[-5:]:
                role = msg.get("role", "user")
                content = msg.get("content", "")[:200]
                history_text += f"{role}: {content}\n"

        user = f"ユーザーメッセージ: {user_message}{history_text}"

        result = self._call_llm(system, user)
        if result:
            try:
                # Extract JSON from response (may be wrapped in markdown)
                clean = result.strip()
                if clean.startswith("```"):
                    clean = clean.split("\n", 1)[1].rsplit("```", 1)[0].strip()
                parsed = json.loads(clean)
                parsed["original_message"] = user_message
                return parsed
            except (json.JSONDecodeError, KeyError):
                logger.warning("Failed to parse LLM intent response: %s", result)

        # Fallback: keyword matching
        return self._keyword_fallback(user_message)

    # ---------------------------------------------------------------
    # §18.2: Evidence explanation formatting
    # ---------------------------------------------------------------

    def format_evidence_explanation(
        self, issue: Dict[str, Any]
    ) -> str:
        """Format issue evidence into a readable explanation."""
        system = (
            "あなたはOCIテナント管理の専門家です。\n"
            "issueの根拠情報を受け取り、管理者が「なぜこのissueが重要か」を\n"
            "理解できるよう、分かりやすい日本語で説明してください。\n"
            "箇条書きで3〜5項目程度にまとめてください。"
        )
        user = json.dumps(
            {
                "issue_type": issue.get("issue_type"),
                "summary": issue.get("summary"),
                "main_evidence": issue.get("main_evidence"),
                "priority_score": issue.get("priority_score"),
                "cost_impact": issue.get("cost_impact"),
                "limit_impact": issue.get("limit_impact"),
                "cleanup_score": issue.get("cleanup_score"),
            },
            ensure_ascii=False,
            default=str,
        )

        result = self._call_llm(system, user)
        if result:
            return result

        # Fallback: join evidence as bullet list
        evidence = issue.get("main_evidence", [])
        if evidence:
            return "\n".join(f"- {e}" for e in evidence)
        return "根拠情報がありません。"

    # ---------------------------------------------------------------
    # Keyword fallback (used when LLM is unavailable)
    # ---------------------------------------------------------------

    @staticmethod
    def _keyword_fallback(text: str) -> Dict[str, Any]:
        """Simple keyword matching fallback."""
        t = text.lower()
        # Data query intents (check first - more specific)
        if any(k in t for k in ["合計", "いくら", "金額", "内訳", "total"]):
            return {"intent": "data_cost", "filters": {}, "original_message": text}
        if any(k in t for k in ["quota", "クォータ", "割り当て", "残量", "残り"]):
            return {"intent": "data_quota", "filters": {}, "original_message": text}
        if any(k in t for k in ["limit一覧", "limit状況", "利用状況", "usage"]):
            return {"intent": "data_limit", "filters": {}, "original_message": text}
        # Issue detection intents
        if any(k in t for k in ["コスト", "cost", "増加", "費用"]):
            return {"intent": "cost", "filters": {}, "original_message": text}
        if any(k in t for k in ["limit", "逼迫", "上限"]):
            return {"intent": "limits", "filters": {}, "original_message": text}
        if any(k in t for k in ["cleanup", "棚卸", "整理", "候補", "不要"]):
            return {"intent": "cleanup", "filters": {}, "original_message": text}
        if any(k in t for k in ["詳しく", "詳細", "この件", "深掘"]):
            return {"intent": "detail", "filters": {}, "original_message": text}
        if any(k in t for k in ["全体", "まとめ", "テナント整理", "月次"]):
            return {"intent": "full", "filters": {}, "original_message": text}
        return {"intent": "out_of_scope", "filters": {}, "original_message": text}


# Singleton
_helper: Optional[LLMHelper] = None


def get_llm_helper() -> LLMHelper:
    global _helper
    if _helper is None:
        _helper = LLMHelper()
    return _helper

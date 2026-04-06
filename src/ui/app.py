"""Chainlit application for the CQ Agent with LLM-assisted conversation."""

from __future__ import annotations

import asyncio
from typing import Dict, List, Optional

import chainlit as cl

from src.observability import get_logger
from src.query_service import QueryService
from src.services.llm_helper import get_llm_helper

logger = get_logger(__name__)

DEFAULT_TENANT = "ocid1.tenancy.oc1..aaaaaaaa3mb7wrcy2ls3u3jsy2soq5ck3lc3q4mczitpdaymbuazc5tkguca"
DEFAULT_PERIOD_FROM = "2026-03-01"
DEFAULT_PERIOD_TO = "2026-03-31"

query_service = QueryService()
llm = get_llm_helper()


@cl.on_chat_start
async def on_start() -> None:
    """Initialize the chat session."""
    cl.user_session.set("tenant_id", DEFAULT_TENANT)
    cl.user_session.set("last_result", None)
    cl.user_session.set("conversation_history", [])
    await cl.Message(
        content=(
            "CQ Agent へようこそ。\n\n"
            "OCI テナントのコスト分析・limit 監視・棚卸し候補評価を行います。\n"
            "自然言語でお気軽にお尋ねください。\n\n"
            "例:\n"
            "- 今月のコスト増加要因を見せて\n"
            "- limit 逼迫が近いものを見せて\n"
            "- cleanup 候補を優先順で見せて\n"
            "- この件を詳しく見せて\n"
            "- テナント整理のまとめを見せて"
        )
    ).send()


@cl.on_message
async def on_message(message: cl.Message) -> None:
    """Handle user messages using LLM for intent interpretation."""
    text = message.content.strip()
    tenant_id: str = cl.user_session.get("tenant_id", DEFAULT_TENANT)
    history: List[Dict[str, str]] = cl.user_session.get("conversation_history", [])

    history.append({"role": "user", "content": text})

    try:
        # §18.2: LLM-assisted natural language query interpretation (run in thread to avoid blocking)
        intent_result = await asyncio.get_event_loop().run_in_executor(
            None, llm.interpret_user_query, text, history
        )
        intent = intent_result.get("intent", "out_of_scope")

        if intent == "cost":
            await cl.Message(content="コスト分析を実行中...").send()
            result = await query_service.get_cost_summary(
                tenant_id, DEFAULT_PERIOD_FROM, DEFAULT_PERIOD_TO
            )
            cl.user_session.set("last_result", result)
            issues = result.get("issues", [])
            if issues:
                display = await _format_issues_with_llm(issues[:5])
            else:
                display = "現在、コストに関する issue は検出されていません。"
            response_text = f"## コスト分析結果\n\n{display}"

        elif intent == "limits":
            await cl.Message(content="limit 状況を確認中...").send()
            result = await query_service.get_limit_status(tenant_id)
            cl.user_session.set("last_result", result)
            issues = result.get("issues", [])
            if issues:
                display = await _format_issues_with_llm(issues[:5])
            else:
                display = "現在、limit に関する issue は検出されていません。"
            response_text = f"## limit 状況\n\n{display}"

        elif intent == "cleanup":
            await cl.Message(content="棚卸し候補を評価中（RI からリソース情報を取得しています）...").send()
            result = await query_service.get_cleanup_candidates(tenant_id)
            cl.user_session.set("last_result", result)
            issues = result.get("issues", [])
            if issues:
                display = await _format_issues_with_llm(issues[:5])
            else:
                display = "現在、棚卸し候補は検出されていません。"
            response_text = f"## 棚卸し候補\n\n{display}"

        elif intent == "detail":
            last = cl.user_session.get("last_result")
            if last and last.get("issues"):
                issue = last["issues"][0]
                explanation = await asyncio.get_event_loop().run_in_executor(
                    None, llm.format_evidence_explanation, issue
                )
                response_text = _format_issue_detail_with_llm(issue, explanation)
            else:
                response_text = (
                    "詳細表示する issue がありません。"
                    "先にコスト・limit・cleanup の分析を実行してください。"
                )

        elif intent == "full":
            await cl.Message(content="テナント全体を評価中...").send()
            result = await query_service.get_full_evaluation(
                tenant_id, DEFAULT_PERIOD_FROM, DEFAULT_PERIOD_TO
            )
            cl.user_session.set("last_result", result)
            issues = result.get("issues", [])
            summary = result.get("summary", {})
            count = summary.get("issue_count", 0)
            if issues:
                display = await _format_issues_with_llm(issues[:5])
                response_text = f"## 評価完了: {count} 件の issue を検出\n\n{display}"
            else:
                response_text = "## 評価完了\n\n対応が必要な issue は検出されていません。"

        # --- Data query intents (CQ-F09) ---

        elif intent == "data_cost":
            await cl.Message(content="コストデータを取得中...").send()
            result = await query_service.query_cost_data(
                tenant_id, DEFAULT_PERIOD_FROM, DEFAULT_PERIOD_TO
            )
            response_text = _format_cost_data(result)

        elif intent == "data_limit":
            await cl.Message(content="limit/quota 状況を取得中...").send()
            result = await query_service.query_limit_data(tenant_id)
            response_text = _format_limit_data(result)

        elif intent == "data_quota":
            await cl.Message(content="quota 情報を取得中...").send()
            # Extract compartment filter from LLM intent or from user message directly
            filters = intent_result.get("filters", {})
            comp_filter = filters.get("compartment", None)
            if not comp_filter:
                # Fallback: extract compartment-like words from the user message
                comp_filter = _extract_compartment_hint(text)
            result = await query_service.query_quota_data(tenant_id, comp_filter)
            response_text = _format_quota_data(result)

        else:
            response_text = (
                "申し訳ありません。CQ Agent は以下の対応が可能です:\n\n"
                "- **コスト分析**: コスト増加要因の把握\n"
                "- **limit 監視**: service limit / quota の逼迫状況\n"
                "- **棚卸し候補**: 整理対象リソースの評価\n"
                "- **詳細表示**: 特定 issue の深掘り\n"
                "- **全体評価**: テナント全体のまとめ\n\n"
                "お気軽にお尋ねください。"
            )

        history.append({"role": "assistant", "content": response_text[:500]})
        cl.user_session.set("conversation_history", history[-10:])
        await cl.Message(content=response_text).send()

    except Exception as e:
        logger.error(f"Error handling message: {e}")
        await cl.Message(
            content=f"処理中にエラーが発生しました。\n\nエラー: {str(e)}"
        ).send()


def _extract_compartment_hint(text: str) -> Optional[str]:
    """Extract a compartment name hint from user message.

    Users don't know exact quota names. They say things like:
    - "yuki.sogawaコンパートメントの..."
    - "自分のquotaは？"
    - "member:aki.chaseの制限は？"

    We extract anything that looks like a username or compartment path.
    """
    import re
    # Match patterns like "user.name", "member:user.name", compartment names
    patterns = [
        r'member[:/](\S+)',           # member:yuki.sogawa or member/yuki.sogawa
        r'([a-zA-Z]+\.[a-zA-Z]+)',    # yuki.sogawa (firstname.lastname)
        r'コンパートメント\s*[「「]?(\S+?)[」」]?\s',  # コンパートメント「xxx」
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return None


async def _format_issues_with_llm(issues: List[Dict], top_n: int = 5) -> str:
    """Format issues using a single LLM batch call, with fallback to templates."""
    top_issues = issues[:top_n]

    # §18.2: Try LLM batch formatting (single API call, in thread)
    llm_result = await asyncio.get_event_loop().run_in_executor(
        None, llm.format_issues_batch, top_issues
    )
    if llm_result:
        return llm_result

    # Fallback: template-based formatting
    lines = []
    for i, issue in enumerate(top_issues, 1):
        severity = issue.get("severity", "unknown")
        badge = "🔴" if severity == "high" else "🟡" if severity == "medium" else "🟢"
        lines.append(f"{badge} **{i}. {issue.get('summary', 'N/A')}**")
        lines.append(f"   - タイプ: {issue.get('issue_type', 'N/A')}")
        lines.append(f"   - 優先度スコア: {issue.get('priority_score', 0)}")
        lines.append(f"   - 推奨: {issue.get('recommended_action', 'N/A')}")
        lines.append("")
    return "\n".join(lines)


def _format_issue_detail_with_llm(issue: Dict, explanation: str) -> str:
    """Format issue detail using LLM-generated explanation."""
    lines = [f"## issue 詳細\n"]
    lines.append(f"**{issue.get('summary', 'N/A')}**\n")
    lines.append(f"- **タイプ**: {issue.get('issue_type', 'N/A')}")
    lines.append(f"- **重要度**: {issue.get('severity', 'N/A')}")
    lines.append(f"- **優先度スコア**: {issue.get('priority_score', 'N/A')}")
    lines.append(f"\n### なぜこの issue が重要か\n")
    lines.append(explanation)
    lines.append(f"\n### 推奨アクション\n")
    lines.append(issue.get("recommended_action", "N/A"))
    affected = issue.get("affected_resources")
    if affected:
        lines.append(f"\n### 影響リソース")
        for r in affected[:10]:
            lines.append(
                f"- {r.get('resource_type', 'N/A')}: `{r.get('resource_id', 'N/A')}`"
            )
    return "\n".join(lines)


# --- Data formatting functions (CQ-F09) ---

def _format_cost_data(result: Dict) -> str:
    """Format raw cost data for display."""
    if not result.get("data_available"):
        return f"## コストデータ\n\nデータの取得に失敗しました。\n{result.get('error', '')}"

    data = result.get("data", {})
    total = data.get("total_cost", {})
    lines = ["## コストデータ\n"]
    lines.append(f"| 項目 | 金額 |")
    lines.append(f"|------|------|")
    lines.append(f"| 当月合計 | **{total.get('current', 'N/A'):,.0f} {total.get('currency', 'USD')}** |")
    if total.get("previous") is not None:
        lines.append(f"| 前月合計 | {total['previous']:,.0f} {total.get('currency', 'USD')} |")
    if total.get("delta") is not None:
        sign = "+" if total["delta"] >= 0 else ""
        lines.append(f"| 差分 | {sign}{total['delta']:,.0f} {total.get('currency', 'USD')} |")

    by_service = data.get("cost_by_service", [])
    if by_service:
        lines.append(f"\n### サービス別内訳\n")
        lines.append(f"| サービス | 当月 | 前月 | 差分 |")
        lines.append(f"|----------|------|------|------|")
        for s in by_service:
            prev = f"{s['previous']:,.0f}" if s.get("previous") is not None else "-"
            delta = f"{s['delta']:+,.0f}" if s.get("delta") is not None else "-"
            lines.append(f"| {s['service']} | {s['current']:,.0f} | {prev} | {delta} |")

    return "\n".join(lines)


def _format_limit_data(result: Dict) -> str:
    """Format raw limit/quota status data for display."""
    if not result.get("data_available"):
        return f"## Limit 状況\n\nデータの取得に失敗しました。\n{result.get('error', '')}"

    data = result.get("data", {})
    lines = ["## Limit / Quota 利用状況\n"]
    lines.append(f"- チェック済み limit 数: **{data.get('total_limits_checked', 0)}**")
    lines.append(f"- 🔴 超過 (exceeded): **{data.get('exceeded_count', 0)}**")
    lines.append(f"- 🟠 逼迫 (critical): **{data.get('critical_count', 0)}**")
    lines.append(f"- 🟡 接近 (approaching): **{data.get('approaching_count', 0)}**")
    lines.append(f"- 🟢 正常 (normal): **{data.get('normal_count', 0)}**")

    for level, label in [("exceeded", "超過"), ("critical", "逼迫"), ("approaching", "接近")]:
        items = data.get(level, [])
        if items:
            lines.append(f"\n### {label}中のリソース\n")
            lines.append(f"| サービス | Limit名 | 使用率 | 使用量/上限 |")
            lines.append(f"|----------|---------|--------|------------|")
            for item in items[:20]:
                ratio_pct = item['usage_ratio'] * 100
                lines.append(
                    f"| {item['service_name']} | {item['limit_name']} "
                    f"| {ratio_pct:.0f}% | {item['current_usage']:.0f}/{item['limit_value']:.0f} |"
                )

    return "\n".join(lines)


def _format_quota_data(result: Dict) -> str:
    """Format quota policy data for display."""
    if not result.get("data_available"):
        return f"## Quota 情報\n\nデータの取得に失敗しました。\n{result.get('error', '')}"

    data = result.get("data", {})
    lines = ["## Quota ポリシー\n"]
    lines.append(f"- 取得済みポリシー数: **{data.get('total_quotas', 0)}**")
    if data.get("filter"):
        lines.append(f"- フィルタ: `{data['filter']}`")

    for q in data.get("quotas", [])[:10]:
        lines.append(f"\n### {q['quota_name']}")
        for stmt in q.get("statements", []):
            lines.append(f"- `{stmt}`")

    if data.get("total_quotas", 0) > 10:
        lines.append(f"\n*他 {data['total_quotas'] - 10} 件のポリシーは省略*")

    return "\n".join(lines)

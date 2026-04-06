"""Agent card endpoint per A2A contract spec."""

from fastapi import APIRouter

from src.config import get_settings

router = APIRouter()


@router.get("/agent-card")
async def agent_card() -> dict:
    """Return the CQ agent card describing capabilities and endpoints."""
    settings = get_settings()
    return {
        "name": "CQ",
        "description": (
            "Cost & Quota Agent — コスト分析・予測、limit/quota 監視、"
            "棚卸し候補評価、issue 生成・優先順位付け・推奨アクション生成を行う "
            "Read Only エージェント"
        ),
        "version": settings.app_version,
        "skills": [
            {
                "name": "cost-analysis",
                "description": "指定期間のコスト差分分析と増加要因の特定",
            },
            {
                "name": "cost-forecast",
                "description": "過去データに基づくコスト傾向の参考予測",
            },
            {
                "name": "limit-monitor",
                "description": "service limit / quota の利用状況評価とリスク判定",
            },
            {
                "name": "cleanup-evaluation",
                "description": "棚卸し候補のスコアリングと優先順位付け",
            },
            {
                "name": "issue-ranking",
                "description": "コスト・limit・棚卸し観点の issue 生成・優先順位付け・推奨アクション",
            },
        ],
        "endpoints": {
            "tasks": "/tasks",
            "health": "/health",
        },
    }

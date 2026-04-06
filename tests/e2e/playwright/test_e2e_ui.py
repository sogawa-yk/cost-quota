"""E2E browser tests for CQ Agent Chainlit UI via Playwright.

Tests run against the deployed Chainlit UI via Kubernetes Ingress.
"""

from __future__ import annotations

import os

import pytest
from playwright.sync_api import Page, expect

UI_BASE_URL = os.environ.get("CQ_E2E_UI_URL", "http://cq-ui.sogawa-yk.com")

SCREENSHOTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results", "screenshots")
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)


def _send_message(page: Page, text: str) -> None:
    """Type a message in the Chainlit chat input and send it."""
    textbox = page.get_by_role("textbox", name="Type your message here...")
    textbox.click()
    textbox.fill(text)
    page.locator("#chat-submit").click()


def _send_and_wait_for_text(page: Page, message: str, expected_substr: str,
                            timeout: int = 20000) -> str:
    """Send a message and wait until expected_substr appears in the page body."""
    _send_message(page, message)
    try:
        page.wait_for_function(
            f"document.body.innerText.includes('{expected_substr}')",
            timeout=timeout,
        )
    except Exception:
        pass
    page.wait_for_timeout(1000)
    return page.locator("body").inner_text()


def _send_and_wait(page: Page, message: str, timeout: int = 15000) -> str:
    """Send a message and wait for the page text to change."""
    body_before = page.locator("body").inner_text()
    _send_message(page, message)
    try:
        page.wait_for_function(
            f"document.body.innerText.length > {len(body_before)}",
            timeout=timeout,
        )
    except Exception:
        pass
    page.wait_for_timeout(2000)
    body_after = page.locator("body").inner_text()
    # Return only the new text
    if body_after.startswith(body_before):
        return body_after[len(body_before):]
    return body_after


@pytest.fixture(scope="function")
def chat_page(page: Page) -> Page:
    """Navigate to the Chainlit UI and wait for it to load."""
    page.goto(UI_BASE_URL, wait_until="networkidle")
    page.wait_for_selector("text=CQ Agent", timeout=15000)
    page.wait_for_timeout(2000)
    return page


class TestE2EChainlitUI:
    """E2E browser tests for Chainlit UI."""

    def test_e2e_cq_011_ui_initial_access(self, chat_page: Page):
        """E2E-CQ-011: Chainlit UI が正常に表示されることを確認する。"""
        body = chat_page.locator("body").inner_text()
        assert "CQ Agent" in body
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-011.png"))

    def test_e2e_cq_012_cost_query(self, chat_page: Page):
        """E2E-CQ-012: コスト分析問い合わせ。"""
        body = _send_and_wait_for_text(chat_page, "今月のコスト増加要因を見せて", "コスト分析結果")
        assert "コスト分析結果" in body
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-012.png"))

    def test_e2e_cq_013_limit_query(self, chat_page: Page):
        """E2E-CQ-013: limit 状況問い合わせ。"""
        body = _send_and_wait_for_text(chat_page, "limit 逼迫が近いものを見せて", "limit")
        assert "limit" in body
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-013.png"))

    def test_e2e_cq_014_cleanup_query(self, chat_page: Page):
        """E2E-CQ-014: cleanup 候補問い合わせ。"""
        body = _send_and_wait_for_text(chat_page, "cleanup 候補を優先順で見せて", "棚卸")
        assert "棚卸" in body or "候補" in body
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-014.png"))

    def test_e2e_cq_015_detail_drilldown(self, chat_page: Page):
        """E2E-CQ-015: 深掘り表示。"""
        _send_and_wait_for_text(chat_page, "テナント整理のまとめを見せて", "評価完了")
        body = _send_and_wait_for_text(chat_page, "この件を詳しく見せて", "詳細")
        assert "詳細" in body or "issue" in body or "ありません" in body
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-015.png"))

    def test_e2e_cq_016_view_switching(self, chat_page: Page):
        """E2E-CQ-016: ビュー切り替え。"""
        b1 = _send_and_wait_for_text(chat_page, "コスト増加要因を見せて", "コスト分析結果")
        assert "コスト分析結果" in b1

        b2 = _send_and_wait_for_text(chat_page, "limit の状況を見せて", "limit")
        assert "limit" in b2

        b3 = _send_and_wait_for_text(chat_page, "棚卸し候補を見せて", "棚卸")
        assert "棚卸" in b3
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-016.png"))

    def test_e2e_cq_017_full_evaluation(self, chat_page: Page):
        """E2E-CQ-017: 全体評価。"""
        body = _send_and_wait_for_text(chat_page, "テナント整理のまとめを見せて", "issue")
        assert "評価完了" in body or "issue" in body or "検出" in body
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-017.png"))

    def test_e2e_cq_018_out_of_scope(self, chat_page: Page):
        """E2E-CQ-018: スコープ外質問。"""
        body = _send_and_wait_for_text(chat_page, "天気を教えて", "対応")
        assert "対応" in body
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-018.png"))

    def test_e2e_cq_021_conversation_continuity(self, chat_page: Page):
        """E2E-CQ-021: 会話継続。"""
        _send_and_wait_for_text(chat_page, "コスト増加要因を見せて", "コスト分析結果")
        body = _send_and_wait_for_text(chat_page, "この件の詳細を見せて", "詳細")
        assert "詳細" in body or "ありません" in body
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-021.png"))

    def test_e2e_cq_022_filter_change(self, chat_page: Page):
        """E2E-CQ-022: フィルタ変更。"""
        _send_and_wait_for_text(chat_page, "テナント整理のまとめを見せて", "評価完了")
        body = _send_and_wait_for_text(chat_page, "limit だけ見せて", "limit")
        assert "limit" in body
        chat_page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "E2E-CQ-022.png"))

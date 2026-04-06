"""Tests for the in-memory response cache."""

from __future__ import annotations

import time
from unittest.mock import patch, MagicMock

import pytest

from src.cache import ResponseCache


class TestResponseCache:
    """Verify cache set / get / expiry / invalidation behaviour."""

    @patch("src.cache.get_settings")
    def test_set_and_get(self, mock_settings: MagicMock) -> None:
        mock_settings.return_value.cache_ttl_seconds = 3600
        cache = ResponseCache(default_ttl=60)
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"

    @patch("src.cache.get_settings")
    def test_get_missing_key(self, mock_settings: MagicMock) -> None:
        mock_settings.return_value.cache_ttl_seconds = 3600
        cache = ResponseCache(default_ttl=60)
        assert cache.get("nonexistent") is None

    @patch("src.cache.get_settings")
    def test_ttl_expiry(self, mock_settings: MagicMock) -> None:
        mock_settings.return_value.cache_ttl_seconds = 3600
        cache = ResponseCache(default_ttl=1)
        cache.set("key1", "value1", ttl=0)  # 0 second TTL
        # Value should be expired immediately
        time.sleep(0.01)
        assert cache.get("key1") is None

    @patch("src.cache.get_settings")
    def test_invalidate(self, mock_settings: MagicMock) -> None:
        mock_settings.return_value.cache_ttl_seconds = 3600
        cache = ResponseCache(default_ttl=60)
        cache.set("key1", "value1")
        cache.invalidate("key1")
        assert cache.get("key1") is None

    def test_query_hash(self) -> None:
        hash1 = ResponseCache.query_hash("test query")
        hash2 = ResponseCache.query_hash("test query")
        hash3 = ResponseCache.query_hash("different query")
        assert hash1 == hash2  # Same input -> same hash
        assert hash1 != hash3  # Different input -> different hash
        assert len(hash1) == 64  # SHA-256 hex digest length

    @patch("src.cache.get_settings")
    def test_set_with_custom_ttl(self, mock_settings: MagicMock) -> None:
        mock_settings.return_value.cache_ttl_seconds = 3600
        cache = ResponseCache(default_ttl=60)
        cache.set("key1", "value1", ttl=120)
        assert cache.get("key1") == "value1"

    @patch("src.cache.get_settings")
    def test_overwrite_existing_key(self, mock_settings: MagicMock) -> None:
        mock_settings.return_value.cache_ttl_seconds = 3600
        cache = ResponseCache(default_ttl=60)
        cache.set("key1", "value1")
        cache.set("key1", "value2")
        assert cache.get("key1") == "value2"

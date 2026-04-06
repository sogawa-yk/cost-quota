"""T018: Unit tests for configuration management."""

import os
from unittest.mock import patch

import pytest


class TestSettings:
    """Test environment variable based settings."""

    def test_default_values(self):
        """Test that default values are set correctly."""
        with patch.dict(os.environ, {}, clear=False):
            from src.config import get_settings

            settings = get_settings()
            assert settings.app_version == "0.1.0"
            assert settings.log_level == "INFO"
            assert settings.cache_ttl_seconds == 3600
            assert settings.auth_type == "instance_principal"
            assert settings.litellm_model == "google.gemini-2.5-flash"

    def test_custom_values(self):
        """Test that custom environment variables are loaded."""
        env = {
            "CQ_LOG_LEVEL": "DEBUG",
            "CQ_CACHE_TTL_SECONDS": "7200",
            "CQ_AUTH_TYPE": "api_key",
            "CQ_A2A_BEARER_TOKEN": "test-token",
        }
        with patch.dict(os.environ, env, clear=False):
            from src.config import Settings

            settings = Settings()
            assert settings.log_level == "DEBUG"
            assert settings.cache_ttl_seconds == 7200
            assert settings.auth_type == "api_key"
            assert settings.a2a_bearer_token == "test-token"

    def test_auth_type_validation(self):
        """Test auth_type accepts valid values."""
        for auth_type in ["instance_principal", "api_key"]:
            env = {"CQ_AUTH_TYPE": auth_type}
            with patch.dict(os.environ, env, clear=False):
                from src.config import Settings

                settings = Settings()
                assert settings.auth_type == auth_type

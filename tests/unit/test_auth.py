"""Tests for the OCI authentication module."""

from __future__ import annotations

from unittest.mock import patch, MagicMock

import pytest


class TestAuth:
    """Verify OCI auth helpers select the correct authentication strategy."""

    @patch("src.auth.get_settings")
    @patch("src.auth.oci")
    def test_instance_principal_auth(self, mock_oci: MagicMock, mock_settings: MagicMock) -> None:
        mock_settings.return_value.auth_type = "instance_principal"
        mock_oci.auth.signers.get_resource_principals_signer.return_value = MagicMock()

        from src.auth import get_oci_config

        result = get_oci_config()
        mock_oci.auth.signers.get_resource_principals_signer.assert_called_once()

    @patch("src.auth.get_settings")
    @patch("src.auth.oci")
    def test_api_key_auth(self, mock_oci: MagicMock, mock_settings: MagicMock) -> None:
        mock_settings.return_value.auth_type = "api_key"
        mock_settings.return_value.oci_config_file = "~/.oci/config"
        mock_settings.return_value.oci_config_profile = "DEFAULT"
        mock_oci.config.from_file.return_value = {"user": "test"}

        from src.auth import get_oci_config

        result = get_oci_config()
        mock_oci.config.from_file.assert_called_once()

    @patch("src.auth.get_settings")
    @patch("src.auth.oci")
    def test_api_key_auth_validates_config(self, mock_oci: MagicMock, mock_settings: MagicMock) -> None:
        mock_settings.return_value.auth_type = "api_key"
        mock_settings.return_value.oci_config_file = "~/.oci/config"
        mock_settings.return_value.oci_config_profile = "DEFAULT"
        mock_oci.config.from_file.return_value = {"user": "test"}

        from src.auth import get_oci_config

        get_oci_config()
        mock_oci.config.validate_config.assert_called_once()

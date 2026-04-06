"""OCI authentication client utilities."""

from __future__ import annotations

from typing import Any

import oci

from src.config import get_settings


def get_oci_config() -> dict[str, Any] | oci.signer.Signer:
    """Return OCI auth configuration based on auth_type setting.

    Returns either an InstancePrincipalsSigner (for instance_principal)
    or a config dict loaded from file (for api_key).
    """
    settings = get_settings()

    if settings.auth_type == "instance_principal":
        return oci.auth.signers.get_resource_principals_signer()

    # api_key mode: load from OCI config file
    config = oci.config.from_file(
        file_location=settings.oci_config_file,
        profile_name=settings.oci_config_profile,
    )
    oci.config.validate_config(config)
    return config


def get_oci_client(client_class: type) -> Any:
    """Create an OCI service client with the appropriate authentication.

    Args:
        client_class: Any OCI client class, e.g. oci.usage_api.UsageapiClient.

    Returns:
        An instantiated OCI client.
    """
    settings = get_settings()
    auth = get_oci_config()

    if settings.auth_type == "instance_principal":
        return client_class({}, signer=auth)

    return client_class(auth)

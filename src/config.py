"""Environment variable based configuration using pydantic-settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = {"env_prefix": "CQ_", "case_sensitive": False}

    # Oracle DB
    db_dsn: str = ""
    db_user: str = ""
    db_password: str = ""

    # OCI authentication
    auth_type: str = "instance_principal"  # instance_principal / api_key
    oci_config_file: str = "/etc/oci/config"
    oci_config_profile: str = "DEFAULT"

    # LiteLLM
    litellm_api_base: str = ""
    litellm_model: str = "google.gemini-2.5-flash"
    litellm_api_key: str = ""

    # A2A bearer token
    a2a_bearer_token: str = ""

    # Logging
    log_level: str = "INFO"

    # Cache
    cache_ttl_seconds: int = 3600

    # RI Agent connection
    ri_agent_url: str = "http://ri-agent.ri.svc.cluster.local"
    ri_agent_token: str = ""

    # CQ API server (for UI → API calls within K8s)
    cq_api_url: str = "http://cq-agent.cq.svc.cluster.local"

    # App version
    app_version: str = "0.1.0"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()

"""Application configuration loaded from environment variables."""

from __future__ import annotations

import logging

from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Configuration for the agent API service.

    Every field can be overridden via an environment variable with the
    ``AGENT_`` prefix.  For example ``AGENT_GATEWAY_URL`` sets *gateway_url*.
    """

    gateway_url: str = "http://localhost:8080"
    gateway_api_key: str = ""
    gateway_api_key_secret_ocid: str = ""
    redis_url: str = "redis://localhost:6379"
    api_keys: list[str] = []  # valid API keys accepted by this service
    host: str = "0.0.0.0"
    port: int = 8000

    # Oracle Fusion default base URL (credentials are per-request, not stored here)
    fusion_base_url: str = ""  # e.g. https://fa-xxxx.oraclecloud.com

    model_config = {"env_prefix": "AGENT_"}

    def resolve_gateway_api_key(self) -> str:
        """Return the gateway API key, reading from OCI Vault if configured."""
        if self.gateway_api_key_secret_ocid:
            from api.vault import get_secret

            key = get_secret(self.gateway_api_key_secret_ocid)
            logger.info("config: loaded gateway_api_key from OCI Vault")
            return key
        return self.gateway_api_key


# Module-level singleton — import and use freely.
settings = Settings()

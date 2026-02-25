"""Application configuration loaded from environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configuration for the agent API service.

    Every field can be overridden via an environment variable with the
    ``AGENT_`` prefix.  For example ``AGENT_GATEWAY_URL`` sets *gateway_url*.
    """

    gateway_url: str = "http://localhost:8080"
    gateway_api_key: str = ""
    redis_url: str = "redis://localhost:6379"
    api_keys: list[str] = []  # valid API keys accepted by this service
    host: str = "0.0.0.0"
    port: int = 8000

    model_config = {"env_prefix": "AGENT_"}


# Module-level singleton — import and use freely.
settings = Settings()

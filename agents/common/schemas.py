"""Shared Pydantic models used across agents."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ConnectionProfile(BaseModel):
    """Oracle Fusion instance connection details."""

    name: str = "default"
    base_url: str  # e.g. https://fa-xxxx.oraclecloud.com
    username: str = ""
    password: str = ""  # optional if using token
    auth_token: str = ""  # optional bearer token


class FusionCredentialsMixin(BaseModel):
    """Per-request Fusion credentials mixed into agent request schemas."""

    fusion_base_url: str | None = Field(default=None, description="Fusion URL (falls back to AGENT_FUSION_BASE_URL env)")
    fusion_username: str | None = Field(default=None, description="Fusion username")
    fusion_password: str | None = Field(default=None, description="Fusion password")
    fusion_auth_token: str | None = Field(default=None, description="Fusion bearer token (alternative to user/pass)")

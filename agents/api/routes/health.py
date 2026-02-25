"""Health-check endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from api.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    """Return basic service health information."""
    return {
        "status": "ok",
        "agents": ["fbdi", "setup", "test"],
        "gateway_url": settings.gateway_url,
    }

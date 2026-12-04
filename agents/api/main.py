"""FastAPI application for the autonomous agent service."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.config import settings
from api.routes import action, chat, fbdi, health, jobs, query, setup, stream, test

logger = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup / shutdown hook.

    Currently just logs readiness.  A shared ``GatewayClient`` or Redis
    connection pool can be initialised here in the future.
    """
    logger.info("Agent API starting — gateway at %s", settings.gateway_url)
    yield
    logger.info("Agent API shutting down")


app = FastAPI(
    title="Autonomous Fusion Agents API",
    version="0.1.0",
    description="REST interface for FBDI, Setup, and Test agents",
    lifespan=lifespan,
)

# -- CORS -------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # Admin dashboard dev server
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -- Routers ----------------------------------------------------------------
app.include_router(health.router)
app.include_router(chat.router)
app.include_router(fbdi.router)
app.include_router(setup.router)
app.include_router(test.router)
app.include_router(query.router)
app.include_router(action.router)
app.include_router(jobs.router)
app.include_router(stream.router)


if __name__ == "__main__":
    uvicorn.run(
        "api.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
        log_level="info",
    )

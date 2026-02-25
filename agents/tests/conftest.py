"""Shared test fixtures."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from knowledge_base import KnowledgeBase
from otbi_agent.gateway_client import GatewayClient


@pytest.fixture
def kb() -> KnowledgeBase:
    """Knowledge base using the real JSON files."""
    return KnowledgeBase()


@pytest.fixture
def temp_kb(tmp_path: Path) -> KnowledgeBase:
    """Knowledge base using a temporary copy of the real JSON files."""
    src = Path(__file__).parent.parent / "knowledge_base"
    dst = tmp_path / "knowledge_base"
    shutil.copytree(src, dst)
    return KnowledgeBase(kb_dir=dst)


@pytest.fixture
def mock_client() -> MagicMock:
    """A mock GatewayClient that returns configurable responses."""
    client = MagicMock(spec=GatewayClient)
    client.extract_text = GatewayClient.extract_text  # use real extraction
    return client


def make_gateway_response(text: str) -> dict:
    """Build a minimal Anthropic Messages API response with the given text."""
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "content": [{"type": "text", "text": text}],
        "model": "claude-sonnet-4-20250514",
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 100, "output_tokens": 50},
    }

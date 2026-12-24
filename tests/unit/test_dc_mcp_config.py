import os
from pathlib import Path
from unittest.mock import patch

import pytest

from tools.dc_mcp_config import (
    DEFAULT_DATACOMMONS_URI,
    MSG_AUTH_REJECTED,
    MSG_MISSING_KEY,
    MSG_UNREACHABLE_PREFIX,
    datacommons_mcp_headers,
    datacommons_mcp_server_config,
    dc_api_key_from_env,
    mcp_load_error_message,
    mcp_unavailable_tool,
    missing_api_key_message,
    resolve_datacommons_uri,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _workspace_text(relative: str, marker: str) -> str:
    """Read a repo file if this checkout includes the hosted-MCP change.

    In the assistant container, tests mount at `/app/tests` while compose and
    `.env.example` come from the image at `/app` until rebuild.
    """
    path = REPO_ROOT / relative
    if not path.is_file():
        pytest.skip(f"{relative} not found at {path}")
    text = path.read_text(encoding="utf-8")
    if marker not in text:
        pytest.skip(f"{relative} at {path} is not the hosted-MCP workspace copy")
    return text


def test_resolve_uri_defaults_when_missing_or_blank():
    assert resolve_datacommons_uri(None) == DEFAULT_DATACOMMONS_URI
    assert resolve_datacommons_uri("") == DEFAULT_DATACOMMONS_URI
    assert resolve_datacommons_uri("   ") == DEFAULT_DATACOMMONS_URI
    assert DEFAULT_DATACOMMONS_URI.startswith("https://")


def test_resolve_uri_honors_override():
    override = "http://data-commons-mcp:3000/mcp"
    assert resolve_datacommons_uri(override) == override
    assert resolve_datacommons_uri("  https://example.test/mcp  ") == "https://example.test/mcp"


def test_headers_omit_api_key_when_empty():
    headers = datacommons_mcp_headers(None)
    assert "X-API-Key" not in headers
    assert headers["Content-Type"] == "application/json"
    assert "text/event-stream" in headers["Accept"]
    assert "X-API-Key" not in datacommons_mcp_headers("   ")


def test_headers_include_api_key_when_set():
    headers = datacommons_mcp_headers(" secret-key ")
    assert headers["X-API-Key"] == "secret-key"


def test_server_config_uses_uri_and_headers():
    cfg = datacommons_mcp_server_config("https://api.datacommons.org/mcp", "k")
    assert cfg["url"] == "https://api.datacommons.org/mcp"
    assert cfg["transport"] == "streamable_http"
    assert cfg["headers"]["X-API-Key"] == "k"


def test_dc_api_key_from_env_prefers_dc_api_key():
    with patch.dict(os.environ, {"DC_API_KEY": "a", "DATACOMMONS_API_KEY": "b"}, clear=False):
        assert dc_api_key_from_env() == "a"
    with patch.dict(os.environ, {"DC_API_KEY": "", "DATACOMMONS_API_KEY": "b"}, clear=False):
        assert dc_api_key_from_env() == "b"
    with patch.dict(os.environ, {"DC_API_KEY": "  ", "DATACOMMONS_API_KEY": ""}, clear=False):
        assert dc_api_key_from_env() is None


def test_load_error_messages_are_stable():
    assert MSG_MISSING_KEY in missing_api_key_message()
    assert MSG_AUTH_REJECTED in mcp_load_error_message("https://api.datacommons.org/mcp", RuntimeError("401 Unauthorized"))
    unreachable = mcp_load_error_message("https://api.datacommons.org/mcp", RuntimeError("connection timed out"))
    assert MSG_UNREACHABLE_PREFIX in unreachable
    assert "https://api.datacommons.org/mcp" in unreachable


def test_mcp_unavailable_tool_raises_stable_message():
    pytest.importorskip("langchain")
    tool = mcp_unavailable_tool("search_indicators", missing_api_key_message())
    assert tool.name == "search_indicators"
    with pytest.raises(RuntimeError, match=MSG_MISSING_KEY):
        tool.invoke({"query": "poverty"})


def _active_compose_lines(text: str) -> list[str]:
    return [raw.split("#", 1)[0].rstrip() for raw in text.splitlines() if raw.split("#", 1)[0].strip()]


def test_compose_default_does_not_define_mcp_service():
    text = _workspace_text("docker-compose.yaml", "api.datacommons.org/mcp")
    active = "\n".join(_active_compose_lines(text))
    assert "container_name: data-commons-mcp" not in active
    assert "public-data-assistant" in active
    assert "api.datacommons.org/mcp" in active


def test_compose_file_keeps_commented_mcp_service():
    text = _workspace_text("docker-compose.yaml", "Custom Data Commons")
    assert "data-commons-mcp:" in text
    assert "advanced" in text.lower()


def test_env_example_defaults_to_hosted_mcp():
    text = _workspace_text(".env.example", "DATACOMMONS_URI=https://api.datacommons.org/mcp")
    assert "DATACOMMONS_URI=https://api.datacommons.org/mcp" in text
    active_image_lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert any(line.startswith("ASSISTANT_IMAGE=") for line in active_image_lines)
    assert not any(line.startswith("DATACOMMONS_MCP_IMAGE=") for line in active_image_lines)

from unittest.mock import MagicMock, patch

import pytest

pytest.importorskip("langchain")

from tools.dc_mcp_config import (
    MSG_AUTH_REJECTED,
    MSG_MISSING_KEY,
    MSG_UNREACHABLE_PREFIX,
    missing_api_key_message,
)

from react_agent import load_dc_mcp_tools


def test_load_dc_mcp_tools_stubs_when_api_key_missing():
    with patch("react_agent.dc_api_key_from_env", return_value=None):
        with patch("react_agent.McpTool") as mock_mcp:
            search, observations = load_dc_mcp_tools("https://api.datacommons.org/mcp")
    mock_mcp.assert_not_called()
    assert search.name == "search_indicators"
    assert observations.name == "get_observations"
    with pytest.raises(RuntimeError, match=MSG_MISSING_KEY):
        search.invoke({"query": "poverty"})


def test_load_dc_mcp_tools_passes_uri_and_api_key_header():
    fake_search = MagicMock(name="search_indicators")
    fake_obs = MagicMock(name="get_observations")
    loader = MagicMock()
    loader.get_tool.side_effect = lambda name: {
        "search_indicators": fake_search,
        "get_observations": fake_obs,
    }[name]

    with patch("react_agent.dc_api_key_from_env", return_value="dc-key"):
        with patch("react_agent.McpTool", return_value=loader) as mock_mcp:
            search, observations = load_dc_mcp_tools("https://api.datacommons.org/mcp")

    assert search is fake_search
    assert observations is fake_obs
    kwargs = mock_mcp.call_args.kwargs
    assert kwargs["server_name"] == "datacommons"
    cfg = kwargs["server_config"]
    assert cfg["url"] == "https://api.datacommons.org/mcp"
    assert cfg["transport"] == "streamable_http"
    assert cfg["headers"]["X-API-Key"] == "dc-key"


def test_load_dc_mcp_tools_stubs_on_connection_error():
    uri = "https://api.datacommons.org/mcp"
    with patch("react_agent.dc_api_key_from_env", return_value="dc-key"):
        with patch("react_agent.McpTool", side_effect=RuntimeError("connection timed out")):
            search, _observations = load_dc_mcp_tools(uri)
    with pytest.raises(RuntimeError, match=MSG_UNREACHABLE_PREFIX):
        search.invoke({"query": "poverty"})


def test_load_dc_mcp_tools_stubs_on_auth_error():
    with patch("react_agent.dc_api_key_from_env", return_value="dc-key"):
        with patch("react_agent.McpTool", side_effect=RuntimeError("HTTP 401 Unauthorized")):
            search, _observations = load_dc_mcp_tools("https://api.datacommons.org/mcp")
    with pytest.raises(RuntimeError, match=MSG_AUTH_REJECTED):
        search.invoke({"query": "poverty"})


def test_missing_key_message_used_by_stub():
    assert MSG_MISSING_KEY in missing_api_key_message()

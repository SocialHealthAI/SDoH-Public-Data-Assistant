"""Data Commons MCP client settings (hosted default, overridable URI, API key header)."""

from __future__ import annotations

import os
from typing import Any, Optional

DEFAULT_DATACOMMONS_URI = "https://api.datacommons.org/mcp"

MSG_MISSING_KEY = "A Data Commons API key is required"
MSG_AUTH_REJECTED = "Data Commons API key was rejected"
MSG_UNREACHABLE_PREFIX = "Cannot reach Data Commons MCP at"


def resolve_datacommons_uri(raw: Optional[str]) -> str:
    """Return a stripped MCP URL, or the hosted default when unset/blank."""
    if raw is None:
        return DEFAULT_DATACOMMONS_URI
    uri = str(raw).strip()
    return uri if uri else DEFAULT_DATACOMMONS_URI


def dc_api_key_from_env() -> Optional[str]:
    key = os.environ.get("DC_API_KEY") or os.environ.get("DATACOMMONS_API_KEY")
    if key is None:
        return None
    stripped = key.strip()
    return stripped or None


def datacommons_mcp_headers(api_key: Optional[str] = None) -> dict:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    key = (api_key or "").strip()
    if key:
        headers["X-API-Key"] = key
    return headers


def datacommons_mcp_server_config(uri: str, api_key: Optional[str] = None) -> dict:
    return {
        "url": uri,
        "transport": "streamable_http",
        "headers": datacommons_mcp_headers(api_key),
    }


def missing_api_key_message() -> str:
    return (
        f"{MSG_MISSING_KEY}. Set DC_API_KEY in .env "
        "(https://apikeys.datacommons.org)."
    )


def mcp_load_error_message(uri: str, exc: BaseException) -> str:
    text = str(exc).lower()
    auth_markers = (
        "401",
        "403",
        "unauthorized",
        "forbidden",
        "invalid api key",
        "api key was rejected",
    )
    if any(marker in text for marker in auth_markers):
        return f"{MSG_AUTH_REJECTED}; check DC_API_KEY."
    return f"{MSG_UNREACHABLE_PREFIX} {uri}."


def mcp_unavailable_tool(name: str, message: str):
    """LangChain tool that always fails with a stable operator-facing message.

    Raises RuntimeError on invoke so unified search can warn on DC and still
    return CMS / CDC PLACES results.
    """
    from langchain.tools import StructuredTool
    from pydantic import BaseModel

    try:
        from pydantic import ConfigDict

        class _FlexibleArgs(BaseModel):
            model_config = ConfigDict(extra="allow")
    except ImportError:

        class _FlexibleArgs(BaseModel):
            class Config:
                extra = "allow"

    def _fail(**kwargs: Any) -> str:
        raise RuntimeError(message)

    return StructuredTool.from_function(
        name=name,
        description=message,
        func=_fail,
        args_schema=_FlexibleArgs,
    )

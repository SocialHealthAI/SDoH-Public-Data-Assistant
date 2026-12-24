"""Keep fetched observation rows server-side so analysis tools can use a short reference.

The model otherwise copies every county row into each tool call. Several of those
calls in one response exceed the output limit, and the last call arrives empty.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

_MAX_TABLES = 12
_MEMORY: Dict[str, List[Dict[str, Any]]] = {}


def _session_cache(create: bool) -> Optional[dict]:
    try:
        import streamlit as st  # type: ignore
    except Exception:
        return None
    if st is None:
        return None
    try:
        state = st.session_state
        cache = state.get("observation_table_cache")
    except Exception:
        return None
    if isinstance(cache, dict):
        return cache
    if not create:
        return None
    try:
        state["observation_table_cache"] = {}
        return state["observation_table_cache"]
    except Exception:
        return None


def _trim(cache: dict) -> None:
    while len(cache) > _MAX_TABLES:
        oldest = next(iter(cache))
        cache.pop(oldest, None)


def _signature(rows: List[Dict[str, Any]]) -> str:
    payload = json.dumps(rows, sort_keys=True, default=str)
    return "table_" + hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]


def store_observation_table(rows: List[Dict[str, Any]]) -> Optional[str]:
    """Store rows and return a short table_ref. Empty input returns None."""
    if not rows:
        return None
    ref = _signature(rows)
    session = _session_cache(create=True)
    if session is not None:
        session[ref] = rows
        _trim(session)
    _MEMORY[ref] = rows
    _trim(_MEMORY)
    return ref


def load_observation_table(ref: str) -> Optional[List[Dict[str, Any]]]:
    if not ref:
        return None
    key = str(ref).strip()
    session = _session_cache(create=False)
    if session is not None and key in session:
        return session[key]
    return _MEMORY.get(key)


def clear_observation_tables() -> None:
    """Drop cached tables. Used by tests."""
    _MEMORY.clear()
    session = _session_cache(create=False)
    if session is not None:
        session.clear()

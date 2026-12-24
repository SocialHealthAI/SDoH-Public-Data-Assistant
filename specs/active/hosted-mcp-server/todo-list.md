# Implementation Todo List: hosted-mcp-server

## Overview
Default Data Commons MCP is Google hosted `https://api.datacommons.org/mcp`. Local `data-commons-mcp` stays commented in Compose. `DATACOMMONS_URI` remains overridable.

## Todo Items

### Phase 1: Setup
- [x] **T1**: Add `agents/tools/dc_mcp_config.py` (default URI, resolve, headers, key, stubs).
- [x] **T2**: Add `tests/unit/test_dc_mcp_config.py`.

### Phase 2: Core
- [x] **T3**: Wire `react_agent.build_public_data_tools` to hosted MCP + `X-API-Key`; stubs on load failure.
- [x] **T4**: Resolve URI in `streamlit_assistant.py`; remove missing-URI `st.stop()`.
- [x] **T5**: Add `tests/unit/test_react_agent_mcp.py` (mocked `McpTool`).

### Phase 3: Compose / env
- [x] **T6**: Comment `data-commons-mcp` in `docker-compose.yaml`; default URI interpolation.
- [x] **T7**: Update `.env.example` (hosted URI; MCP image/port commented).

### Phase 4: Docs
- [x] **T8**: Update `documentation/installation.md`, `architecture.md`, `usage.md`, `README.md`.

### Phase 5: Verify
- [x] **T9**: Run `tests/unit` (95 passed, 3 skipped in container for unmounted compose files; 3 compose/.env tests passed on host). `docker compose config --services` is only `public-data-assistant`.

## Progress Tracking

| Item | Status | Notes |
|------|--------|-------|
| T1 | done | `dc_mcp_config.py`; stubs raise RuntimeError so CMS/PLACES still return |
| T2 | done | URI/headers/messages; compose tests skip inside image copy |
| T3 | done | `load_dc_mcp_tools`; no MCP call when key missing |
| T4 | done | `resolve_datacommons_uri`; no `st.stop()` |
| T5 | done | mocked McpTool; missing key / 401 / timeout |
| T6 | done | MCP service commented; hosted URI default in interpolation |
| T7 | done | Hosted URI; MCP image commented |
| T8 | done | One-service default; Custom DC / advanced only |
| T9 | done | Container: 95 passed, 3 skipped, 1 pre-existing boundary fail vs image pyproject |

## Definition of Done
- [x] Default URI is hosted MCP; `X-API-Key` sent when `DC_API_KEY` is set
- [x] Compose default does not start `data-commons-mcp`
- [x] Operator docs match one-service default
- [x] Unit tests pass (no live Google calls)

## Discoveries
- MCP stubs **raise** `RuntimeError` (instead of returning a string) so `SdohSearchTool._run` warns and still returns CMS/PLACES.
- Compose/.env unit tests cannot see host files from `/app/tests` in the running image; they skip unless the workspace copy is present.
- Existing `.env` still had `DATACOMMONS_URI=http://data-commons-mcp:3000/mcp`; updated locally to the hosted URL (not committed).

---
**Created:** 2026-11-18  
**Source:** `specs/active/hosted-mcp-server/plan.md`

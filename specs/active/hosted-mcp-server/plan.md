# Technical Plan: Hosted Data Commons MCP

**Task ID:** hosted-mcp-server  
**Status:** Ready for Implementation  
**Based on:** spec.md  
**Created:** 2026-11-18

## Overview

Point the existing LangChain MCP client at Google’s hosted Data Commons MCP (`https://api.datacommons.org/mcp`) using `DC_API_KEY` as `X-API-Key`. Stop starting `data-commons-mcp` by default. Leave that Compose service **commented** as an optional Custom Data Commons / advanced path. CMS, CDC PLACES, and Data Commons v2 REST stay in the assistant.

No new runtime packages. Hosted MCP extras (`search_child_indicators`, `get_variable_metadata`, `get_child_observations`) are not wrapped.

## 1. System Architecture

Default path: one Compose service (`public-data-assistant`) talks HTTPS to hosted MCP and to Data Commons v2, CMS, and PLACES.

```mermaid
flowchart LR
  subgraph Docker_Compose["Docker Compose (default)"]
    DC["public-data-assistant<br/>Streamlit + agent"]
  end

  Browser((Browser))
  LLM["LLM API"]
  HostedMCP["Hosted MCP<br/>api.datacommons.org/mcp"]
  DCAPI["Data Commons v2 REST"]
  CMS["data.cms.gov"]
  PLACES["data.cdc.gov"]

  Browser -- "HTTP :8052" --> DC
  DC -- "streamable HTTP<br/>X-API-Key" --> HostedMCP
  DC -- "HTTPS<br/>DC_API_KEY" --> DCAPI
  DC -- "HTTPS" --> LLM
  DC -- "HTTPS" --> CMS
  DC -- "HTTPS" --> PLACES
```

Optional: operator uncomments `data-commons-mcp` and sets `DATACOMMONS_URI=http://data-commons-mcp:3000/mcp`. That path is **Custom Data Commons / advanced only**; it is not a guaranteed fix for public datacommons.org search while `/v2/agent/*` remains 404.

### Architecture decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| MCP server (default) | Google hosted `https://api.datacommons.org/mcp` | Public Agent HTTP API is gone; Google documents hosted MCP for base DC. |
| Auth | Same `DC_API_KEY` as `X-API-Key` on MCP requests | Hosted MCP and v2 REST share one key; no second secret. |
| URI override | `DATACOMMONS_URI` wins; code + Compose + `.env.example` default to hosted | Spec FR-3; old `.env` without the var still works. |
| Local MCP in Compose | Full service block **commented**, not a Compose profile | Spec: default `up` must not create the container; operator restores by uncommenting. |
| MCP image build files | Keep `datacommons_server_build/` | Commented service still needs a Dockerfile if uncommented. |
| Extra hosted tools | Do not wrap | Spec: no new practitioner tools. |
| Missing URI | Code default; do not `st.stop()` | Spec NFR + open question resolved in preview. |
| MCP load failure | Streamlit starts; DC MCP tools become error stubs | CMS/PLACES/v2 must work without MCP; NFR reliability. |
| Local MCP docs | Label **Custom Data Commons / advanced only** | Local package still POSTs `/v2/agent/*` against public DC. |

## 2. Technology Stack

| Layer | Technology | Version | Rationale |
|-------|------------|---------|-----------|
| MCP client | `langchain-mcp-adapters` `MultiServerMCPClient` | existing 1.x pin | Already used in `McpTool`. |
| Transport | `streamable_http` | existing | Hosted MCP is HTTP MCP, not stdio. |
| Auth header | `X-API-Key` | Google hosted MCP contract | Same key as v2 (`DC_API_KEY`). |
| HTTP APIs | Data Commons v2, CMS, PLACES | unchanged | Not MCP. |
| Deploy | Docker Compose 3.8, one default service | existing | Matches FR-4. |

**Dependencies:** none added. Do not bump `datacommons-mcp` in the assistant image; the assistant does not run that package.

```json
{
  "unchanged": ["langchain-mcp-adapters", "mcp", "datacommons-client", "sdoh-core"],
  "added": [],
  "removed_from_default_runtime": ["data-commons-mcp container"]
}
```

## 3. Component Design

### 3.1 `dc_mcp_config` (new helper)

- **Purpose:** Single place for hosted default URL, URI resolution, and MCP headers.
- **Responsibilities:**
  - `DEFAULT_DATACOMMONS_URI = "https://api.datacommons.org/mcp"`
  - `resolve_datacommons_uri(raw: str | None) -> str` — strip; empty → default
  - `datacommons_mcp_headers(api_key: str | None) -> dict` — existing Accept/Content-Type plus `X-API-Key` when key non-empty
  - `dc_api_key_from_env() -> str | None` — `DC_API_KEY` or `DATACOMMONS_API_KEY` (match v2 helpers)
- **Interfaces:** pure functions; no network.
- **Dependencies:** `os` only.
- **Suggested path:** `agents/tools/dc_mcp_config.py` (unit-testable without Streamlit/MCP).

### 3.2 MCP client wiring (`react_agent.py` + `mcp_tool.py`)

- **Purpose:** Load `search_indicators` and `get_observations` from the resolved URI.
- **Responsibilities:**
  - Build `server_config` from helper (`url`, `transport: streamable_http`, headers).
  - Catch load failures (connection, 401, missing tools).
  - Replace missing tools with a `StructuredTool` stub that returns a stable error string (missing key vs unreachable vs auth rejected).
  - Never put `None` on the agent tool list (`get_observations` is currently listed directly).
- **Interfaces:** `build_public_data_tools(mcp_uri, llm)` signature stays; callers pass resolved URI.
- **Dependencies:** `McpTool`, `SdohSearchTool`, `SdohObservationsTool`.

### 3.3 Streamlit entry (`streamlit_assistant.py`)

- **Purpose:** Resolve URI before agent build.
- **Responsibilities:** `datacommons_uri = resolve_datacommons_uri(os.environ.get("DATACOMMONS_URI"))`. Remove `st.stop()` for missing URI. Optional sidebar/log note is not required.
- **Dependencies:** `dc_mcp_config`.

### 3.4 Search/observations wrappers (minimal)

- **Purpose:** Keep practitioner tools unchanged.
- **Responsibilities:** If DC search stub returns an error string, `_call_dc_search` already raises after failed invokes; `_run` should surface that as the Data Commons bucket failure without dropping CMS/PLACES. Confirm `_run` already isolates DC exceptions; if it currently fails the whole search, wrap DC-only errors so CMS/PLACES still return (FR-6).
- **Out of scope unless hosted payload differs:** `_normalize_dc_results`. If a live/fixture hosted payload does not parse, extend the existing parser (already handles `variableCandidates` and `dcidNameMappings`).

### 3.5 Compose + env

- **Purpose:** One-service default; commented local MCP.
- **Responsibilities:**
  - Comment the entire `data-commons-mcp` service.
  - Header comment: how to uncomment; set `DATACOMMONS_URI=http://data-commons-mcp:3000/mcp`; Custom DC / advanced only.
  - Assistant env: `DATACOMMONS_URI=${DATACOMMONS_URI:-https://api.datacommons.org/mcp}` so Compose interpolation does not pass empty.
  - Keep `datacommons_server_build/dockerfile` as-is.
- **`.env.example`:** `DATACOMMONS_URI=https://api.datacommons.org/mcp`; comment `DATACOMMONS_CONTAINER_PORT`, `DATACOMMONS_MCP_IMAGE`, and local MCP image line; Hub default is **only** `ASSISTANT_IMAGE`.

### 3.6 Operator docs

- **Purpose:** FR-7 / `documentation.mdc`.
- **Files:** `documentation/installation.md`, `documentation/architecture.md`, `documentation/usage.md`, `README.md`.
- **Do not edit:** `documentation internal/`.

## 4. Data Model

No database. Config record only:

```python
class DatacommonsMcpSettings(TypedDict):
    uri: str          # default https://api.datacommons.org/mcp
    api_key: str | None
    headers: dict     # Content-Type, Accept, optional X-API-Key
```

**Relationships:** `api_key` is also used by `dc_v2_helpers`, `geojson_tool`, `dc_place_expand` (unchanged). MCP and v2 share the secret; they do not share the HTTP client.

## 5. API Contracts

Client of Google hosted MCP (streamable HTTP). We do not add product HTTP routes.

| Method | Path | Description |
|--------|------|-------------|
| MCP | `https://api.datacommons.org/mcp` | Streamable HTTP MCP endpoint |
| MCP tool | `search_indicators` | Indicator/topic search (existing wrapper) |
| MCP tool | `get_observations` | Observation fallback (existing wrapper) |

Google also exposes `search_child_indicators`, `get_variable_metadata`, `get_child_observations` — **not bound**.

### Request (MCP client config)

```json
{
  "url": "https://api.datacommons.org/mcp",
  "transport": "streamable_http",
  "headers": {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
    "X-API-Key": "<DC_API_KEY>"
  }
}
```

### Error strings (stub / tool failure)

| Condition | Message (stable substring for tests) |
|-----------|--------------------------------------|
| Missing key | `A Data Commons API key is required` |
| Auth rejected | `Data Commons API key was rejected` |
| Unreachable | `Cannot reach Data Commons MCP at` + URI |

Do not log or echo the key.

### Compose default command

```
docker compose up -d --no-build
```

Creates **only** `public-data-assistant`. Does not pull or start `data-commons-mcp`.

## 6. Security Considerations

- **Authentication:** Hosted MCP and v2 use `DC_API_KEY`. Send `X-API-Key` only when the key is non-empty. Do not call hosted MCP unauthenticated.
- **Authorization:** No user roles; one operator-configured key per deployment.
- **Data protection:** `.env` stays gitignored. Stubs and Streamlit errors must not include the key. HTTPS for the default URI.
- **Header on local override:** Sending `X-API-Key` to a local MCP is acceptable (same key the container already has). Do not special-case localhost.

**Checklist**

- [ ] No keys in git, logs, or chat
- [ ] Empty key → no `X-API-Key` header
- [ ] Hosted default is HTTPS
- [ ] Local HTTP URI allowed only via explicit override

## 7. Performance Strategy

| Target | Approach |
|--------|----------|
| Compose start | No MCP healthcheck on the default path |
| MCP tool load | Same as today (once per process); failures become stubs instead of blocking CMS |
| `search_indicators` | Existing place-scoped call; no new retries beyond `_call_dc_search` attempts |
| Observations | Unchanged: v2 batch preferred |
| Timeouts | Rely on existing HTTP client timeouts; do not add a hanging wait on MCP at Streamlit import beyond current `get_tool` |

Scaling: one assistant replica to hosted MCP is enough.

## 8. Implementation Phases

### Phase 1 — Setup (config + tests)

- [ ] Add `agents/tools/dc_mcp_config.py` (default URI, resolve, headers, key from env).
- [ ] Add `tests/unit/test_dc_mcp_config.py` (empty/whitespace URI → hosted; override honored; header present/absent).
- [ ] Add MCP stub factory (same module or `react_agent.py`) with unit coverage of error strings.

**Touched files:** `agents/tools/dc_mcp_config.py`, `tests/unit/test_dc_mcp_config.py`  
**Estimate:** S (2–4h)

### Phase 2 — Core (client wiring)

- [ ] `react_agent.build_public_data_tools`: use helper headers; try/except around `McpTool.get_tool`; stubs if missing key, load error, or tool name absent.
- [ ] Isolate DC search failures in `SdohSearchTool._run` if they currently abort CMS/PLACES.
- [ ] `streamlit_assistant.py`: resolve URI; remove missing-URI `st.stop()`.
- [ ] Unit tests: wiring headers/URI with mocked `McpTool` (no live Google call in CI).

**Touched files:** `agents/react_agent.py`, `agents/streamlit_assistant.py`, `agents/tools/sdoh_search_tool.py` (only if isolation needed), `tests/unit/test_react_agent_mcp.py` (new)  
**Estimate:** M (4–8h)  
**Depends on:** Phase 1

### Phase 3 — Integration (Compose / env)

- [ ] Comment `data-commons-mcp` in `docker-compose.yaml`; default URI interpolation; enable comments.
- [ ] Update `.env.example` (hosted URI; MCP image/port commented; Hub assistant image only).
- [ ] Keep `datacommons_server_build/` unchanged.

**Touched files:** `docker-compose.yaml`, `.env.example`  
**Estimate:** S (2–4h)  
**Depends on:** none (can parallel Phase 2; merge after)

### Phase 4 — Polish (docs + parser check)

- [ ] `documentation/installation.md`: one service; Option 1 pulls only assistant image; optional uncomment MCP for Custom DC; `DC_API_KEY` required for hosted MCP + v2.
- [ ] `documentation/architecture.md`: diagrams and Data Commons row → hosted MCP; local container optional.
- [ ] `documentation/usage.md`: connected sources row.
- [ ] `README.md` Quickstart: drop required `DATACOMMONS_MCP_IMAGE`.
- [ ] If a captured hosted `search_indicators` fixture fails `_normalize_dc_results`, extend parser + `tests/unit/test_sdoh_search_tool.py`.
- [ ] Manual smoke (not CI): Compose `ps` shows one container; DC search with key; CMS/PLACES without MCP container.

**Touched files:** `documentation/installation.md`, `documentation/architecture.md`, `documentation/usage.md`, `README.md`, possibly `agents/tools/sdoh_search_tool.py` + tests  
**Estimate:** S–M (3–6h)  
**Depends on:** Phase 2–3

```
Phase 1 ──► Phase 2 ──► Phase 4
Phase 3 ──► Phase 4
```

## 9. Risk Assessment

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Hosted `search_indicators` schema differs | Empty DC results | Medium | Existing multi-shape parser; add fixture if live payload differs |
| `McpTool.get_tool` at import still talks to network | Slow or failed Streamlit start | Medium | Catch errors → stubs; do not `st.stop()` |
| Operator `.env` still has old container URI | Search fails to hostname | High after upgrade | Docs + `.env.example`; Compose default only applies when var unset |
| Local uncommented MCP still 404s on public Agent API | Operator thinks fallback restores search | High | Docs: Custom DC / advanced only |
| Sending `X-API-Key` breaks a future local MCP | Local override fails | Low | Document; local package already uses the same key |
| Hub `data-commons-mcp` still documented in stale copies | Extra pull / confusion | Medium | README + installation in same change |
| Lazy vs eager MCP: first chat slower | UX | Low | Keep eager load; stub on failure |

## 10. Testing Strategy

- **Unit:** URI resolve; headers; stub messages; mocked `McpTool` does not require a server; CMS/PLACES search tests remain green with DC stubbed (existing `test_sdoh_search_tool.py` / `test_sdoh_search_cms.py`).
- **Integration:** None required against live Google in CI (no key in CI). Optional developer smoke with `.env`.
- **E2E / manual:** `docker compose up` → one container; indicator search returns DC names; observations via v2; CMS and PLACES still search.

Do not add tests that print or assert live API keys.

## 11. Open Questions

- [x] Hosted tool names: **`search_indicators` and `get_observations` exist**; extras unused.
- [x] Local MCP docs wording: **Custom Data Commons / advanced only**.
- [x] Missing `DATACOMMONS_URI`: **code + Compose + `.env.example` default to hosted**; no `st.stop()`.
- [ ] Capture one hosted `search_indicators` JSON fixture during implementation if parser needs an update (implementation discovery, not a blocker for `/tasks`).

## Next Steps

1. Review this plan
2. Run `/tasks hosted-mcp-server` to generate implementation tasks
3. Run `/implement hosted-mcp-server` to start building

*Plan created with SDD 6.0*

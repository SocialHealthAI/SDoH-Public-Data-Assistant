# Specification: Hosted Data Commons MCP

**Task ID:** hosted-mcp-server  
**Created:** 2026-11-18  
**Status:** Ready for Planning  
**Version:** 1.0

## 1. Problem Statement

- **The Problem:** Data Commons indicator search (and the MCP observation fallback) fail because the assistant talks to a local `data-commons-mcp` container that calls Google’s public Agent HTTP API (`/v2/agent/search_indicators` and related routes). Those routes now return ESP 404 (“not defined by this API”). Practitioners cannot discover Data Commons indicators.
- **Current Situation:** Docker Compose always starts two services: `public-data-assistant` and `data-commons-mcp`. `DATACOMMONS_URI` defaults to `http://data-commons-mcp:3000/mcp`. The assistant loads MCP tools `search_indicators` and `get_observations` from that URL without sending an API key header. CMS, CDC PLACES, and Data Commons v2 observation/map/place-expansion calls do not use the MCP container and still work.
- **Desired Outcome:** The default stack uses Google’s hosted MCP at `https://api.datacommons.org/mcp`, authenticated with the existing Data Commons API key. Compose starts only the assistant. The local MCP service definition remains in Compose as comments so an operator can opt in later. `DATACOMMONS_URI` stays overridable. Search and MCP observation fallback work again. CMS, PLACES, and v2 Data Commons fetch stay unchanged.

## 2. User Personas

### Primary User: Practitioner

- **Who:** Public-health, SDoH, or policy analyst using the Streamlit chat UI to find and chart indicators.
- **Goals:** Search Data Commons for statistical variables by topic and place; fetch observations; keep using CMS and CDC PLACES in the same session.
- **Pain points:** Indicator search returns errors or empty results even when `DC_API_KEY` is set; the failure looks like an assistant bug rather than a removed Google Agent HTTP API.

### Secondary User: Operator

- **Who:** Developer or deployer who clones the repo, copies `.env`, and runs Docker Compose (Hub pull or local build).
- **Goals:** A one-service default that works with keys they already have; a documented optional path to run a local MCP container if they need it; no surprise extra container on `docker compose up`.
- **Pain points:** Compose currently always builds/pulls and starts `data-commons-mcp`; install docs describe a two-service stack; Hub `data-commons-mcp` image is part of the default quickstart even though it cannot serve public Data Commons search.

## 3. Functional Requirements

### FR-1: Default MCP endpoint is Google hosted

**Description:** Out of the box, the assistant connects to Google’s hosted Data Commons MCP at `https://api.datacommons.org/mcp` (streamable HTTP). No local MCP process is required for that default.

**User Story:**
> As a practitioner, I want indicator search to use Google’s hosted MCP so that Data Commons discovery works without a local MCP container.

**Acceptance Criteria:**
- [ ] Given a fresh `.env` from `.env.example`, when the assistant starts, then MCP tool loading uses `https://api.datacommons.org/mcp` unless `DATACOMMONS_URI` was changed.
- [ ] Given that hosted URL, when the agent calls Data Commons search, then it uses MCP `search_indicators` on the hosted server (not a local `data-commons-mcp` hostname).
- [ ] Given the default configuration, when Compose starts, then MCP traffic does not require a container named `data-commons-mcp`.

**Priority:** Must Have

### FR-2: Hosted MCP uses the existing Data Commons API key

**Description:** Hosted MCP requires an API key on the request (Google documents `X-API-Key`). The product already collects `DC_API_KEY` for v2 REST. That same key must authenticate hosted MCP. Secrets stay in env; they are not committed.

**User Story:**
> As an operator, I want the Data Commons key I already set in `.env` to authenticate hosted MCP so that I do not maintain a second credential.

**Acceptance Criteria:**
- [ ] Given `DC_API_KEY` is set, when the assistant connects to the hosted MCP URL, then MCP requests include that key in the way Google’s hosted MCP expects.
- [ ] Given `DC_API_KEY` is missing or empty, when the assistant cannot authenticate to hosted MCP, then the UI or logs state that a Data Commons API key is required—not a generic MCP connection failure only.
- [ ] Given a valid key, when MCP tools load, then `search_indicators` and `get_observations` are available to the agent (same tool names the assistant already wraps).

**Priority:** Must Have

### FR-3: `DATACOMMONS_URI` remains overridable

**Description:** Operators can point MCP at another URL without a code change. The default is the hosted endpoint; a local or other MCP URL is a configuration override.

**User Story:**
> As an operator, I want to set `DATACOMMONS_URI` so that I can use the hosted server by default or a local MCP URL when I opt in.

**Acceptance Criteria:**
- [ ] Given `DATACOMMONS_URI` is unset in the environment, when the assistant starts, then it uses the hosted default URL (or fails only if the product still requires the variable to be present in Compose interpolation—then `.env.example` must supply the hosted default).
- [ ] Given `DATACOMMONS_URI` is set to a non-default URL, when the assistant starts, then MCP tools load from that URL instead of the hosted default.
- [ ] Given `.env.example` and install docs, when an operator copies them, then they see the hosted URL as the default and the local container URL as the optional override.

**Priority:** Must Have

### FR-4: Local MCP service is commented optional; Compose does not start it by default

**Description:** `data-commons-mcp` is not removed from `docker-compose.yaml`. It remains as comments (or equivalent fully inert text in that file) so `docker compose up` / `docker compose up -d --no-build` starts **only** `public-data-assistant`. An operator who wants the local container uncomments that service and points `DATACOMMONS_URI` at it.

**User Story:**
> As an operator, I want Compose not to create the MCP container unless I opt in, and I want the service definition still in the file as comments so I can restore it without hunting another repo.

**Acceptance Criteria:**
- [ ] Given default Compose files and `.env.example`, when the operator runs `docker compose up` (Hub or local assistant image), then no `data-commons-mcp` container is created or started.
- [ ] Given `docker-compose.yaml`, when an operator reads it, then they can see a commented `data-commons-mcp` service (image, port, `DC_API_KEY`) sufficient to restore the previous local MCP container.
- [ ] Given the operator uncomments that service and sets `DATACOMMONS_URI` to the local MCP URL, when they run Compose, then both assistant and local MCP can start (best-effort; local MCP against public Agent API may still 404—see Open Questions).
- [ ] Given default Hub quickstart, when images are pulled, then pulling/running a `data-commons-mcp` image is not required.

**Priority:** Must Have

### FR-5: Existing Data Commons search and observation-fallback behavior is preserved

**Description:** Product tools keep wrapping MCP `search_indicators` and MCP `get_observations`. Place-scoped search (default United States) and v2-preferred observations remain. Hosted MCP is a new **server**, not a new practitioner-facing tool set.

**User Story:**
> As a practitioner, I want to search Data Commons indicators and fetch values the same way as before so that prompts and tool names do not change.

**Acceptance Criteria:**
- [ ] Given a prompt that needs Data Commons indicator discovery, when the agent runs, then it still uses `search_sdoh_indicators` backed by MCP `search_indicators`.
- [ ] Given `DC_API_KEY` is set, when fetching Data Commons values, then `get_sdoh_observations` still prefers v2 REST (not MCP) for observations.
- [ ] Given v2 is unavailable and MCP `get_observations` is used as fallback, when the hosted (or overridden) MCP is reachable, then that fallback still runs against the configured `DATACOMMONS_URI`.
- [ ] Given a successful hosted `search_indicators` payload, when the assistant parses it, then practitioners see indicator names/DCIDs comparable to the pre-404 behavior (empty results vs parse failure must be distinguishable in tests or logs).

**Priority:** Must Have

### FR-6: CMS, CDC PLACES, and Data Commons v2 geo/place stay independent of MCP

**Description:** CMS catalog/dataset APIs, CDC PLACES Socrata, Data Commons v2 observation, GeoJSON, and place expansion do not go through MCP and must keep working with the MCP container absent.

**User Story:**
> As a practitioner, I want CMS, PLACES, and Data Commons maps/observations to work without a local MCP container so that only indicator **search** depends on hosted MCP.

**Acceptance Criteria:**
- [ ] Given no `data-commons-mcp` container, when the agent searches CMS or CDC PLACES, then those paths succeed or fail for their own APIs—not because MCP is missing.
- [ ] Given `DC_API_KEY` and no MCP container, when the agent fetches Data Commons observations via v2, expands places, or loads GeoJSON, then those calls succeed without MCP.

**Priority:** Must Have

### FR-7: Operator-facing docs match the one-service default

**Description:** Installation, architecture, usage, and README quickstart currently describe a two-service stack and Hub `DATACOMMONS_MCP_IMAGE`. They must describe hosted MCP as default, overridable `DATACOMMONS_URI`, and commented local MCP as optional. (Internal-only docs under `documentation internal/` stay out of this change.)

**User Story:**
> As an operator, I want install and architecture docs to match what Compose actually starts so that I do not pull or debug a container the default path no longer uses.

**Acceptance Criteria:**
- [ ] Given `documentation/installation.md` and README Quickstart, when an operator follows Option 1, then they start only the assistant, set `DC_API_KEY`, and use hosted MCP—no required `DATACOMMONS_MCP_IMAGE` pull.
- [ ] Given `documentation/architecture.md`, when a reader looks at the service diagram and Data Commons row, then the default MCP target is hosted Google MCP; local `data-commons-mcp` is optional/commented.
- [ ] Given `documentation/usage.md`, when a practitioner reads connected sources, then Data Commons search is described as hosted MCP (URI overridable), not “local MCP container required.”
- [ ] Given `.env.example`, when copied, then `DATACOMMONS_URI` defaults to `https://api.datacommons.org/mcp` and local MCP image/port settings are clearly optional/commented.

**Priority:** Must Have

## 4. Non-Functional Requirements

- **Performance:** Hosted MCP tool load and a single `search_indicators` call should complete within the same order of magnitude as other public HTTP tools (tens of seconds worst case under load is acceptable; the assistant must not hang indefinitely). Default Compose startup must not wait on an MCP container healthcheck.
- **Security:** `DC_API_KEY` is sent only to Data Commons endpoints (hosted MCP and existing v2 REST). It is not written to git, logs, Streamlit chat, or document files. `.env` remains gitignored. Hosted MCP is HTTPS.
- **Reliability:** Missing key, 401/403, timeout, and DNS/connection failure produce an actionable message. The assistant process should start even if hosted MCP is temporarily unreachable; the failure appears when MCP tools are loaded or first used—not as a Compose dependency on a second service.
- **Operability:** Default `docker compose up` creates one container. Optional local MCP is restored by uncommenting Compose plus setting `DATACOMMONS_URI`; no undocumented extra compose file is required for that fallback.
- **Compatibility:** LangChain MCP client remains HTTP/streamable-http. Practitioner-facing tool names (`search_sdoh_indicators`, `get_sdoh_observations`, MCP `get_observations`) do not change.
- **Accessibility:** No new UI chrome; existing Streamlit error for missing `DATACOMMONS_URI` (if still required) must mention the hosted default or how to set it.
- **Scalability:** One assistant replica to hosted MCP is sufficient. No requirement to scale a local MCP service.

## 5. Out of Scope

- ❌ **Custom Data Commons as a product feature** — Hosted MCP is for base datacommons.org. Custom instance support is only the optional commented local MCP + URI override, not a guided setup.
- ❌ **Restoring Google’s public `/v2/agent/*` HTTP API** — We cannot fix Google’s gateway. We stop depending on it for the default path.
- ❌ **Removing `data-commons-mcp` from the Compose file** — The service stays as comments for opt-in fallback.
- ❌ **Making Compose start the MCP container by default** — Including Docker Compose profiles that still create the service unless every operator passes extra flags. Default `up` must not create it.
- ❌ **Changing CMS or CDC PLACES** — Those sources stay on their public APIs inside the assistant.
- ❌ **Moving Data Commons observations, maps, or place expansion onto MCP** — v2 REST remains preferred when `DC_API_KEY` is set.
- ❌ **New practitioner tools or prompt redesign** — Same search/fetch/analyze flow.
- ❌ **Committing secrets or Hub-only MCP as the default install** — Hub `data-commons-mcp` is no longer part of the default path; keeping the image build files for the optional commented service is an implementation choice for `/plan`.

## 6. Edge Cases & Error Handling

| Scenario | Expected Behavior |
|----------|-------------------|
| `DC_API_KEY` missing when using hosted MCP | Assistant does not silently return empty search; operator sees that a Data Commons API key is required. |
| Invalid or revoked API key (401/403) | Search/MCP load fails with an auth-related message; CMS/PLACES still usable in the same app if those APIs work. |
| Hosted MCP unreachable (timeout, 5xx, DNS) | Clear connection/unavailable message on search or tool load; Compose still runs the assistant; v2/CMS/PLACES unaffected. |
| `DATACOMMONS_URI` still set to `http://data-commons-mcp:3000/mcp` but container not running | Connection failure to that hostname; docs tell operators to use the hosted default or uncomment local MCP. |
| Operator uncomments local MCP but leaves URI on hosted URL | Assistant keeps using hosted MCP; local container is unused (wasteful but not incorrect). |
| Operator uncomments local MCP and points URI at it | Assistant uses local MCP; if Google Agent API is still 404, search may fail—docs should warn that the optional local server is for custom/advanced DC, not a guaranteed fix for public datacommons.org. |
| Hosted `search_indicators` payload shape differs from what the parser expects | Empty or unparsed results must be detectable in tests; do not report success with zero indicators if the payload contained candidates. Parser alignment is in scope if hosted output differs. |
| `DATACOMMONS_URI` overridden to HTTP (local) | Allowed for the optional local container; default remains HTTPS hosted. |
| Hub vs local assistant image | Both default to hosted MCP via env; neither requires MCP image pull. |

| Error | User Message | System Action |
|-------|--------------|---------------|
| Missing `DC_API_KEY` for hosted MCP | A Data Commons API key is required (point to apikeys.datacommons.org / `.env`). | Do not call hosted MCP unauthenticated; stop MCP-backed DC search. |
| MCP auth rejected | Data Commons API key was rejected; check `DC_API_KEY`. | Fail that tool call; keep session up. |
| MCP server unreachable | Cannot reach Data Commons MCP at the configured `DATACOMMONS_URI`. | Fail that tool call; keep session up. |
| Empty search after a successful MCP response | Report no matching indicators for the query/place (existing empty-result behavior). | Do not treat as a connection error. |

## 7. Success Metrics

| Metric | Target | How to Measure |
|--------|--------|----------------|
| Default stack services | `docker compose up` starts exactly one service: `public-data-assistant` | Compose `ps` / no `data-commons-mcp` container |
| Hosted search works | A typical SDoH indicator query (e.g. poverty or diabetes, United States) returns named Data Commons variables via `search_sdoh_indicators` | Manual chat or unit/integration test with mocked or live hosted MCP |
| No local MCP dependency | CMS search, PLACES search, and DC v2 observations succeed with MCP container absent | Existing unit tests plus smoke of those tools |
| URI override | Setting `DATACOMMONS_URI` to a non-default URL changes the MCP client target | Config/unit test or documented env check |
| Docs accuracy | README + installation + architecture describe hosted default and commented optional local MCP | Review against running Compose |
| Secrets | No API keys in git | `git` / `.gitignore` (`.env` stays ignored) |

## 8. Open Questions

- [x] Remove local MCP from Compose vs keep commented? **Keep commented; do not start by default.**
- [x] Keep `DATACOMMONS_URI` overridable? **Yes; default hosted URL.**
- [ ] Does hosted MCP expose the same tool names (`search_indicators`, `get_observations`) and compatible argument schemas as `datacommons-mcp` 1.4.x? Confirm during `/plan` against Google’s hosted MCP docs/health.
- [ ] If local MCP against public datacommons.org still 404s, should install docs label the commented service “Custom Data Commons / advanced only” rather than “fallback for search”? Recommend yes; confirm in `/plan`.
- [ ] Should Streamlit still `st.stop()` when `DATACOMMONS_URI` is missing, or apply the hosted default in code when env is empty? Product requirement is: default hosted, URI overridable. Exact defaulting site is `/plan`.

## 9. Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-11-18 | Initial specification |

## Next Steps

1. Review spec with stakeholders
2. Resolve open questions (hosted tool schema; wording for optional local MCP)
3. Run `/plan hosted-mcp-server` to create technical implementation plan

*Specification created with SDD 6.0*

## Usage

Start the **SDoH Public Data Assistant** at:

```
http://localhost:8052
```

Enter prompts in the chat input. When the agent finishes, you can expand **intermediate tool steps** to see which indicators were searched, which observations were fetched, and how tables were shaped for analysis. An optional **audit** reviews the run for gaps or improvements.

The sidebar **Requirements file** box starts as `sdoh_documents/` with no filename. You can explore, chart, and map without a file. To attach findings to an **AI Solution Requirements Definition**, type a file name under that folder (the file must have a Problem Definition section).

Document updates are **one section at a time**. Each **Confirm write** saves a single `##` heading (for example Data Inventory **or** Data Assessment, not both). Chat may show both drafts; only the section waiting in the Confirm pane is written. Click **Confirm write** or **Cancel** — do not type those words in chat. After a section is saved, ask for the next one and confirm it separately. **Save current draft** stays available in the sidebar.

![Assistant chat screen](image/assistant-intro-screen.png)

### Connected data sources

| Source | Access | Typical use |
|--------|--------|-------------|
| Google Data Commons | Hosted MCP search (`DATACOMMONS_URI`, default `https://api.datacommons.org/mcp`) + v2 API (with `DC_API_KEY`) | Broad SDoH, demographic, economic, and health series; map boundaries |
| Centers for Medicare & Medicaid Services (CMS) | data.cms.gov catalog + dataset APIs | Medicare utilization, prescribing, and program metrics (often age 65+) |
| CDC PLACES | Socrata API on data.cdc.gov | Small-area health and Health-Related Social Needs (HRSN) measures |

The agent discovers indicators with `search_sdoh_indicators` and fetches values with `get_sdoh_observations` (wide: one numeric column per variable, one row per place). Correlation uses that fetched table by reference: one step returns every pairwise Pearson *r* and *p*-value, including when you ask about more than two variables.

### Prompt tips

- **Name the geography and year** — e.g. “Indiana counties, 2021” or “Ohio, 2023”. Data Commons indicator search is scoped to a place (default: the United States). Naming the geography lets the agent check that series exist there.
- **Requirements file** — if the Problem Definition already names the geography and a year range, you can ask the assistant to propose variables without repeating them. It uses that county scope and the inclusive year range, for example 2017 through 2025.
- **Ask for sources when exploring** — e.g. “include repository and indicator_id”.
- **For PLACES HRSN topics** (loneliness, food insecurity, housing insecurity) — mention `cdcplaces` or use wording the agent maps to PLACES; prefer age-adjusted prevalence when comparing counties.
- **For maps** — specify level (`county`, `zip`, `tract`, `state`) and place ids or a parent state/county. ZIP maps use `zip/#####` place keys, not `geoId/#####`. National US maps crop to the contiguous states so Alaska’s Aleutian islands (across the date line) do not shrink the country.
- **Keep result sets focused** — very large county-by-county tables increase token use and can hit model rate limits. Filter to a state, limit years, or ask for top-*N* counties instead of all places nationwide.
- **Several variables at once** — ask for the Pearson correlations in one step (for example, “correlate these four county measures”). The assistant returns the full pairwise matrix. You do not need a separate question per pair.

Example (focused request):

```
Show diabetes prevalence and poverty rate for Indiana counties in 2021, then correlate the two columns.
```

Example (avoid overly broad requests):

```
List every county in the US with all CDC PLACES measures for all years.
```

### CMS notes

Many CMS metrics describe the **Medicare population (65+)**. When comparing CMS series to Data Commons or PLACES, prefer age-adjusted or clearly labeled measures and note population differences in your interpretation.

CMS geography datasets (for example Medicare Part D opioid prescribing rates) often publish **only the latest year** in the current catalog snapshot. Asking for an older year (such as 2023) still returns a map when later data exists; the assistant substitutes the latest available year and should say so. Rural/Urban breakouts are dropped so each state or county has one Overall rate.

**Map example:** “Show a map for states in the US for Medicare Part D Opioid Prescribing Rates - by Geography for year 2023.”

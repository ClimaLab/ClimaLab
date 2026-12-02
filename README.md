# ClimaLab

ClimaLab is a Python [Shiny](https://shiny.posit.co/py/) web application for
exploring and analyzing weather station data. It provides tools for solar path
analysis, photovoltaic energy calculations and thermal comfort assessment.
The UI is bilingual: English by default, Spanish available (see
[Language (i18n)](#language-i18n)).

## Overview

ClimaLab has two Shiny apps:

| App | File | Purpose | Run with |
|-----|------|---------|----------|
| Admin | `app_admin.py` | Import, quality-control and curate the database | `shiny run app_admin.py` |
| Explorer | `app_explorer.py` | User-facing: explore data, analysis tools | `shiny run app_explorer.py` |

Both `app_*.py` files are thin — they only wire UI + server together.

How ClimaLab compares with related open-source tools, with the source of
each claim, is in [`docs/related-tools.md`](docs/related-tools.md).

---

## Installation

ClimaLab is not a pip package — it is a self-hosted application: you
run it from a full copy of this repository (code, config, sample data).

1. **Clone or download this repo:**

   ```bash
   git clone https://github.com/climalab/climalab.git
   cd climalab
   ```

   (or *Code → Download ZIP* on GitHub and unzip.)

2. Requires Python 3.10 to 3.13 and [`uv`](https://docs.astral.sh/uv/).
   There is no separate install step: the first `uv run …` installs the
   exact dependency versions locked in `uv.lock` (Python 3.10, pinned in
   `.python-version`). Without uv, `requirements.txt` holds the same
   versions for `pip install -r requirements.txt`.

---

## Quickstart

Run both apps (two terminals):

```bash
# terminal 1 — Admin: ingest & curation
uv run shiny run -b --port 8000 app_admin.py

# terminal 2 — Explorer: analysis & downloads
uv run shiny run -b --port 8080 app_explorer.py
```

(The first run installs everything; later runs start instantly. The `-b`
flag opens your browser automatically — omit it on a headless server.)

Then load the sample data — the repo ships three real ESOLMET files in
`data/` (see §Adapting for what each one demonstrates):

1. Open the Admin at <http://localhost:8000> → Ingest → 1 · Upload
   file → pick a file from `data/` (e.g. `esolmet_2025.parquet`) →
   review the arrival check and the labeled time series (2 · Review QC)
   → 3 · Confirm ingest.
2. Open the Explorer at <http://localhost:8080>: explore, run the
   analysis tools, download curated data. Reload the page after new
   ingests.

Things worth knowing:

- **The Admin app is only needed to ingest and curate.** Once the
  database is created, the Explorer works on its own — you can stop the
  Admin and launch it again only when there is new data to load.
- **ClimaLab creates a `database/` folder NEXT TO the repo** (same level
  as the ClimaLab folder, never inside it), holding `ClimaLab.db` and the
  derived `mean-year.parquet`; `git pull` never touches your data.
  Override the location with `CLIMALAB_DB_DIR`.
- **One process writes, or several read.** Embedded DuckDB does not
  allow both at once. A query that reaches the Explorer while the Admin
  is writing an ingest waits for it to finish instead of showing "no
  data" (about half a second for a one-month file in our tests), and a
  write waits for the reads in progress. The wait is capped by
  `db_busy_timeout` in `utils/config.py` (10 s by default).
- **The Admin has no login.** ClimaLab does not implement
  authentication: whoever can reach the Admin can ingest, relabel and
  delete data. Run it on a private network or behind an authenticating
  reverse proxy, and expose only the Explorer.

Headless alternative used by the test suite: `scripts/build_demo_db.py`.

### Troubleshooting
- *"No mean year yet: ingest data in the Admin app"* — the FV and
  Statistics tabs need `mean-year.parquet`, a derived artifact built on
  every ingest: ingest once in the Admin first.
- *Empty download / "No data in the selected range"* — the selected dates
  fall outside what you ingested; the Explorer header shows the available
  record range.

---

## Layer rule: `components/` vs `utils/`

Where a file lives is decided by one question: does it depend on Shiny?

- **`components/`** — the Shiny layer: UI layouts (`*_ui.py`), server reactivity
  (`*_server.py`), nav-panel wrappers, and the docs modal. May use pandas/numpy
  to move data to the view, but not for engineering calculations.
- **`utils/`** — the logic/data layer, independent of Shiny and unit-testable
  on its own (the test suite runs against it directly): engineering calculations,
  DuckDB access, QC, config. No module here imports `shiny`.

Each tool is a strict triple: `components/tools/<tool>_ui.py` +
`components/tools/<tool>_server.py` + `utils/<tool>.py`, registered in
`components/tools_registry.py`.

---

## Project Structure

```
climalab/
├── app_explorer.py           # User app (thin: wires UI + server)
├── app_admin.py              # Admin app (thin: wires UI + server + startup DDL)
│
├── components/               # Shiny layer (UI + reactivity)
│   ├── tools_registry.py     # THE extension point: TOOLS registry + nav wrappers
│   ├── tools/                # pluggable analysis tools (the *_ui/*_server pairs)
│   │   ├── sun_path_ui.py        / sun_path_server.py         # SunPath
│   │   ├── pv_calc_ui.py         / pv_calc_server.py          # Photovoltaic
│   │   └── thermal_comfort_ui.py / thermal_comfort_server.py  # Thermal comfort
│   ├── explorer/             # public app package
│   │   ├── ui.py             # Explorer's own tabs (download/explore/stats)
│   │   └── server.py         # their reactivity
│   └── admin/                # curation app package — one module per panel
│       ├── server.py         # shared state + composition of the panels
│       ├── ingest.py         # upload → QC review → confirm (+ delete database)
│       ├── curation.py       # manual labeling + data deletion
│       ├── audit.py          # audit log (the bitácora) + exports
│       ├── coverage.py       # coverage heatmap
│       └── docs.py           # Admin docs modal (ⓘ)
│
├── utils/                    # Logic/data layer (Shiny-free, testable)
│   ├── config.py             # Site config + single source of truth
│   ├── data_importing.py     # CSV/Parquet importers (per-source extension point)
│   ├── qc.py                 # Quality-control labeling (apply_qc)
│   ├── qc_radiation.py       # Radiation QC (QCRad/BSRN via pvanalytics)
│   ├── db.py                 # Explorer-side reads (query_valid, date_range…)
│   ├── db_helpers.py         # db_connection (single connect point) + startup DDL
│   ├── bitacora.py           # Curation logbook (audit_log table)
│   ├── coverage.py           # Coverage heatmap
│   ├── mean_year.py          # Mean climatological year (builder + reader)
│   ├── solar_geometry.py     # Solar position helpers (pvlib)
│   ├── plots.py              # Explorer plots + Admin missingno plot
│   ├── templates.py          # CSV/Parquet templates
│   ├── dictionary.py         # ALL user-facing texts (en/es)
│   ├── i18n.py               # t() — text lookup per config.language
│   ├── sun_path.py           # Sun position calculations
│   ├── pv_calc.py            # PV energy calculations
│   └── thermal_comfort.py    # Thermal comfort calculations
│
├── scripts/build_demo_db.py  # End-to-end demo without UI (quickstart/CI)
├── tests/                    # Test suite (runs against utils/ only)
└── data/                     # ESOLMET sample files (2 CSV + 1 Parquet)
```

The database is not inside the repo. By default `config.py` resolves it to a
`database/` directory *next to* the repo (`../database/`, i.e. `_ROOT.parent`), so
`git pull` never touches the data. Both `ClimaLab.db` and `mean-year.parquet` are
written there. Override the location with the `CLIMALAB_DB_DIR` environment variable.

`mean-year.parquet` is a derived artifact: every mutation of `readings`
(ingest, manual labeling, deletion) regenerates it, so it never goes stale
relative to the database. If it is ever missing, one ingest from the Admin
app rebuilds it.

```
<parent dir>/                 # whatever contains the repo
├── climalab/                 # ← the repo (this project)
└── database/                 # ← DB dir, SIBLING of the repo (not inside it)
    ├── ClimaLab.db           # DuckDB (tables: readings, audit_log)
    └── mean-year.parquet     # Average year
```

---

## How the Apps Are Built

### Pattern: UI + Server

```
*_ui.py     →  Defines what users see (inputs, buttons, layout)
*_server.py →  Defines what happens (reactivity, rendering)
utils/*.py  →  The actual engineering calculations (Shiny-free)
```

### app_explorer.py Structure

```
app_explorer.py
    │
    ├── UI (what users see)
    │   ├── Tab: "ClimaLab"
    │   │   ├── panel_download()    ← from explorer/ui.py
    │   │   ├── panel_explorer()    ← from explorer/ui.py
    │   │   └── panel_statistics()  ← from explorer/ui.py
    │   │
    │   └── Tools (DYNAMIC: TOOLS registry × config.enabled_tools,
    │       │      registry in tools_registry.py — not a fixed list)
    │       ├── panel_sunpath()   ← wraps sun_path_ui
    │       ├── panel_pv()        ← wraps pv_calc_ui
    │       └── panel_comfort()   ← wraps thermal_comfort_ui
    │
    └── Server (logic)
        ├── explorer_server()
        ├── sun_path_server()
        ├── pv_calc_server()
        └── thermal_comfort_server()
```

### app_admin.py Structure

Each Admin panel lives in ONE module under `components/admin/` holding both
its UI and its reactivity; `admin/server.py` only creates the state the
panels share and composes them.

```
app_admin.py
    │
    ├── UI
    │   ├── Group "Ingest"                      (from admin/ingest.py)
    │   │   ├── panel_upload_file()     ← 1 · Upload file
    │   │   ├── panel_qc_review()       ← 2 · Review QC
    │   │   └── panel_load_database()   ← 3 · Confirm ingest (+ delete database)
    │   └── Group "Database"
    │       ├── panel_bitacora()        ← audit.py: curation log
    │       ├── panel_admin_database()  ← curation.py: labeling, deletion
    │       ├── panel_coverage()        ← coverage.py: coverage heatmap
    │       └── panel_export()          ← audit.py: raw / full audit export
    │
    └── Server → admin_server()  (in components/admin/server.py:
        shared state + ingest_server + curation_server + audit_server
        + coverage_server)
```

### Manual labeling in the Manage panel

The Manage panel (`components/admin/curation.py`) shows the labeled record
and relabels or deletes stored readings. Every operation asks for a reason
and is recorded as an event in the audit log; `missing` readings are never
relabeled.

- **Several variables at once.** The variable selector is multiple. The
  preview draws one row per variable on a shared time axis, and the table of
  records has one column per variable.
- **By date range or by selected points.** Without a selection, *Label*
  applies to the whole date range, for every chosen variable. With the box
  select or lasso tool of the preview, it applies only to the enclosed points
  of each row; selections made on different rows add up. The two-step
  confirmation freezes the exact list of points.
- **What is hidden is not labeled.** The legend hides or shows each label, and
  hidden labels do not enter a selection. Hiding the `valid` readings makes
  it easy to select only the flagged ones over a run of days.
- **Traceable.** One audit event is written per variable, all in a single
  transaction. For a selection of points the event stores
  `"selection": "points"` and `segments`, the `[start, end]` runs of
  consecutive readings that were changed, so the change can be reviewed or
  reverted.

---

## How to Add a New Tool

### Step 1: Register the texts and create the UI file

Every visible text gets a key in `utils/dictionary.py`:

```python
"mytool.title":       {"en": "My New Tool", "es": "Mi herramienta"},
"mytool.input.param": {"en": "Parameter:", "es": "Parámetro:"},
```

Then create `components/tools/my_tool_ui.py` using `t()` (never hardcode labels):

```python
from shiny import ui
from utils.i18n import t

my_tool_ui = ui.page_fluid(
    ui.h2(t("mytool.title")),
    ui.layout_sidebar(
        ui.sidebar(
            ui.input_numeric("param1", t("mytool.input.param"), value=10),
            ui.input_action_button("calculate", t("common.btn.calculate")),
        ),
        ui.card(
            ui.output_plot("result_plot"),
            full_screen=True,
        )
    )
)
```

Check the `common.*` keys first (Calculate, Plot, Close, Year, months,
seasons, axes…) before creating new ones.

### Step 2: Create Server file

Create `components/tools/my_tool_server.py`:

```python
from shiny import render, reactive
from utils.my_tool import my_calculation

def my_tool_server(input, output, session):

    @output
    @render.plot
    @reactive.event(input.calculate)
    def result_plot():
        return my_calculation(input.param1())
```

### Step 3: Put the calculations in `utils/`

Create `utils/my_tool.py` with the engineering logic (Shiny-free, so it can be
unit-tested on its own). Figure titles, axes and hovers also go through `t()`
(`utils/i18n.py` is Shiny-free, so `utils/` modules can import it).

### Step 4: Add a nav wrapper

In `components/tools_registry.py`:

```python
def panel_my_tool():
    from components.tools.my_tool_ui import my_tool_ui
    return ui.nav_panel(t("tools.nav.mytool"), my_tool_ui, value="mytool")
```

The explicit `value=` matters: the server must compare against that stable
value (`input.herramientas() == "mytool"`), never against the visible title —
titles change with the language.

### Step 5: Register the tool

In `components/tools_registry.py`, add a server loader and one line to the
registry:

```python
def server_my_tool():
    from components.tools.my_tool_server import my_tool_server
    return my_tool_server

TOOLS = {
    ...
    "mytool": (panel_my_tool, server_my_tool),
}
```

Then enable it in `utils/config.py`:

```python
enabled_tools = ["sunpath", "pv", "comfort", "mytool"]
```

`app_explorer.py` builds the UI and registers servers by iterating
`enabled_tools` — no changes needed there. To disable a tool (e.g. for a
specific deployment), remove it from the list or set
`CLIMALAB_TOOLS="sunpath,pv,comfort"` as an environment variable.

---

## How to Modify an Existing Tool

### Change the UI (inputs, layout)

Edit the `*_ui.py` file. Example: add an input to thermal comfort:

```python
# In thermal_comfort_ui.py
ui.input_slider("new_param", "New Parameter:", min=0, max=100, value=50),
```

### Change the calculations

- **`components/*_server.py`**: reactivity (when to recalculate/render).
- **`utils/*.py`**: the actual engineering calculations.

### Change the data source or QC

- `utils/config.py` — site config, database paths, variable mappings, QC rules.
- `utils/data_importing.py` — the per-source parsing (rewrite this for a
  different logger format).

---

## Adapting ClimaLab to Your Station

This is the whole recipe. Everything downstream of the importer — QC
labeling, DuckDB storage, the audit log, coverage and every analysis tool —
is source-agnostic: it works from `config.py` and never needs to change.

### Path 1 — always: instantiate `utils/config.py`

Site identity (lat/lon/tz, sensor heights), the logger column →
canonical variable mapping (`variables`), units, and the QC parameters.
`config.py` is ordered top-to-bottom in instantiation order.

#### Adding a site-specific variable

A station may measure something beyond the ten variables the analysis
tools use. ESOLMET does: `ghi_inc`, global irradiance on a tilted plane
(logger column `I_glo_inc_Avg`). Such a variable needs four entries in
`config.py`, and nothing else changes:
`variables` (logger column → canonical name), `variables_types`, `units`
and `physical_ranges`. The last one is mandatory: ClimaLab guarantees ≥2
applicable QC tests per canonical variable (physical range + global
sentinels; see §Database), and the test suite enforces the entry. For
`ghi_inc` the range is `(-4, None)` — the BSRN night-offset floor shared
by `ghi`/`dni`/`dhi`, with no flat ceiling. It makes no assumption about
the plane's tilt, and the radiation QC layer (QCRad closure and
zenith-dependent limits) does not apply to it: that layer is defined
only for the three horizontal components. Templates, ingestion, coverage
and downloads pick the new variable up from `config.py` automatically.

### Path 2 — your logger writes CSV: write one importer function

If your CSV is not Campbell TOA5, write one function in
`utils/data_importing.py` following the documented contract:

```python
def load_myformat(path) -> tuple[pd.DataFrame, dict]:
    # returns (wide df indexed by local timestamp, mapping report)
```

(~50–100 lines; use `load_csv` as the template and `_finish_load()` for the
common tail: min_year filter, numeric coercion, dedup, report.) Then wire it
into the upload dispatch — one line in `components/admin/ingest.py`, which
currently routes by file suffix (`.parquet` → `load_parquet`, else
`load_csv`).

### Path 3 — no importer at all: bring a canonical Parquet

If you can produce a Parquet with a naive datetime index in local
station time and the canonical column names and numeric types
declared in `config.py`
(`ghi, dni, dhi, ghi_inc, uv, tdb, rh, ws, wd, p_atm, rain_acc` for ESOLMET), the
existing `load_parquet` ingests it as-is: columns are the only tolerance —
missing ones are reported, unknown ones are ignored with a notice, and only
the canonical ones reach the database. A timezone-aware index is
rejected with an actionable message (convert first with
`df.tz_convert(<station tz>).tz_localize(None)`): dropping the tz without
converting would silently shift every reading.

### The contract

```
load_*(path) -> (df_wide, report)
  df_wide : wide DataFrame indexed by local timestamp (floored to the
            MINUTE grid — the storage identity of a measurement),
            canonical columns (config.variables values), numeric
  report  : {mapped, missing, ignored, coerced, bad_timestamps,
             dropped_pre_min_year, dropped_duplicates,
             wrong_dtype*}   (*Parquet only)
```

The report is shown in the Admin upload step and stored in the audit log
with every ingest (`load_report`), so the provenance of every file —
what mapped, what was missing, what was ignored — is permanent.

### Worked examples: the three files in `data/`

| File | What it demonstrates (verified report) |
|------|----------------------------------------|
| `Esolmet_CR6_IP_TableWEB_10min.csv` | Complete TOA5 CSV → all 11 canonical variables imported (including the site-specific `ghi_inc` ← `I_glo_inc_Avg`); logger extras (`RECORD`, `I_UVA_Avg`) ignored with notice |
| `Esolmet_sin_I_dif_Avg.csv` | TOA5 **missing one variable** (`I_dif_Avg` → `dhi`): tolerant load — the report flags `missing: [I_dif_Avg]` and the other 10 variables ingest normally |
| `esolmet_2025.parquet` | Canonical Parquet with **23 columns**: only the 11 declared in `config.py` are imported; the 12 extras (`batt_v`, `panel_temp`, `tdb_max`, …) are ignored with notice — Path 3 working with zero code |

---

## Key Files Reference

| File | Purpose | When to edit |
|------|---------|--------------|
| `utils/config.py` | Site lat/lon, DB path, variable names, QC rules | Changing site or data structure |
| `utils/data_importing.py` | CSV/Parquet parsing | Adapting to a new logger/source |
| `utils/qc.py` | Quality-control labeling | Changing QC rules |
| `utils/qc_radiation.py` | Radiation QC (QCRad/BSRN profiles) | Tuning the radiation detection profiles |
| `components/tools_registry.py` | Tool registry + nav wrappers | Adding tools |
| `components/admin/*.py` | Admin panels (UI + server per module) | Adding admin panels |
| `components/*_ui.py` | Tool interfaces | Changing inputs/layout |
| `components/*_server.py` | Tool reactivity | Changing when things update |
| `utils/dictionary.py` + `utils/i18n.py` | All user-facing texts (en/es) | Adding/rewording any UI text |
| `utils/*.py` | Engineering calculations | Changing formulas/algorithms |

---

## Running the Apps

```bash
# User app (explorer)
uv run shiny run --port 8080 app_explorer.py

# Admin app (data management)
uv run shiny run --port 8000 app_admin.py

# With auto-reload during development
uv run shiny run app_explorer.py --reload

# In Spanish
CLIMALAB_LANG=es uv run shiny run app_explorer.py
```

---

## Language (i18n)

All user-visible text goes through a translation dictionary:

- **`utils/config.py`** defines the UI language: `language = "en"` (default) —
  override per run with the `CLIMALAB_LANG` environment variable (`en` | `es`).
- **`utils/dictionary.py`** holds every text as
  `"<module>.<place>.<what>": {"en": "...", "es": "..."}`. English is mandatory
  in every entry (a unit test enforces it); other languages are optional.
- **`utils/i18n.py`** provides `t(key, **kwargs)`: returns the text in the
  configured language, falls back to English, and returns the key itself if it
  is unregistered (so missing texts are visible in the UI, never a crash).
  `kwargs` fill `{placeholders}` for dynamic messages; without kwargs the text
  is returned verbatim, so plotly hover templates (`%{x:.1f}`) are safe.

The language is fixed at app startup (changing it requires a restart). Logical
values (nav-panel `value=`, select choice keys, season keys like `"spring"`,
database event names) are never translated — only their visible labels are.

To add a new language, add its code to each entry in
`utils/dictionary.py` (e.g. `"fr": "..."`). No code changes needed; missing
entries fall back to English.

---

## Data Flow

1. Raw CSV files (Campbell Scientific logger format, rows 0/2/3 are metadata)
   are ingested via the Admin app.
2. `utils/data_importing.py:load_csv()` renames columns using the mapping in
   `utils/config.py:variables`, enforces dtypes, floors timestamps to the
   minute grid and deduplicates — every drop (bad timestamps, pre-`min_year`
   logger garbage, duplicates) is counted in the arrival report, never
   silent.
3. `utils/qc.py:apply_qc()` labels each value with a verdict (`status`:
   valid/suspect/bad/missing) and its provenance bitmask (`qc_flags` —
   which test fired; see `config.QC_TESTS` and §Database), using physical ranges,
   sentinels, nighttime-irradiance rules and — for the irradiance
   components (`ghi`, `dni`, `dhi`) — the radiation QC layer
   (`utils/qc_radiation.py`: QCRad/BSRN via pvanalytics, Long & Shi
   2008). Two detection profiles are selectable in `config.py`
   (`qc_radiation_profile`): `"qcrad_default"` (literature thresholds as
   published, mid-latitude) and `"intertropical"` (the site profile:
   cloud-enhancement-tolerant ceilings, altitude-aware clear sky,
   tropical minimum envelopes). Non-destructive: ClimaLab detects and
   labels; it never modifies a measured value.
4. Cleaned data is melted to long format and stored in DuckDB (`ClimaLab.db`,
   table `readings`).
5. Explorer and tools query DuckDB and pivot back to wide format for analysis.

---

## Database

ClimaLab stores everything in DuckDB — a single analytical file
(`ClimaLab.db`, created *next to* the repo, see Quickstart) with two
tables. DuckDB was chosen because it is columnar/OLAP (fast multi-year
aggregations), zero-administration (one file, no server) and
single-writer (the Admin is the only writing process; the Explorer only
reads).

### `readings` — the measurements, in LONG format

```sql
CREATE TABLE readings (
    date     TIMESTAMP,   -- local station time, minute resolution
    variable VARCHAR,     -- canonical name (ghi, tdb, ws, …)
    value    DOUBLE,      -- as measured; NULL = the logger sent no measurement
    status   VARCHAR DEFAULT 'valid',       -- LEVEL 1: the verdict
    qc_flags USMALLINT NOT NULL DEFAULT 0,  -- LEVEL 2: provenance bitmask
    PRIMARY KEY (date, variable)
);
```

One row per timestamp × variable (long format), not one column per
variable. Example:

| date | variable | value | status | qc_flags |
|---|---|---|---|---|
| 2025-03-15 12:00 | ghi | 812.3 | valid | 0 |
| 2025-03-15 12:00 | dni | 890.1 | suspect | 16 (qcrad_closure) |
| 2025-03-15 12:00 | rh | NULL | missing | 256 (missing_gap) |
| 2025-03-15 12:01 | ghi | 9999.0 | bad | 1 (sentinel) |

Why long: adding a variable never changes the schema; QC labels attach
per measurement (not per row of a wide table); and columnar storage
makes `WHERE variable = 'ghi'` scans cheap. The apps pivot back to wide
in memory when analyzing.

Semantics that matter (design notes in the comments of `utils/config.py`,
labeling section):

- **Two levels, separate axes**: `status` answers *is it usable?* (the
  verdict, QARTOD-aligned) and `qc_flags` answers *which test(s) fired*
  (the cause). Causes never leak into the enum.
- **`status` is total**: `{valid (QARTOD 1), suspect (3), bad (4),
  missing (9)}`, defined on every row. The ingest pipeline runs with a
  guard — each test only on data still valid:
  `missing (logger gap) → bad (sentinel, physical tests) → suspect
  (non-definitive/rare tests) → valid`. QARTOD's *not_evaluated* is
  deliberately omitted: every canonical variable is guaranteed ≥2
  applicable tests (enforced by the test suite).
- **`missing` = real logger gaps only** (NaN values), never the night —
  a NULL between a sensor's own marks is *not* data loss (the coverage
  metric measures each variable against its inferred cadence).
  `df[df.status == 'valid']` never returns NaN.
- **Sentinels are a cause, not a verdict**: a 9999 is `bad` with the
  `sentinel` bit — for a downloader, sentinel and out-of-range imply the
  same action (don't use).
- **`qc_flags`** is a UINT16 bitmask (bits in `config.QC_TESTS`:
  sentinel, range_physical, bsrn_physical, bsrn_extreme, qcrad_closure,
  qcrad_diffuse, clearsky_ceiling, manual_override, missing_gap,
  night_irradiance, tropical_minima, plus a reserved `logger_epoch`
  bit). A value can carry several bits
  (e.g. closure + clear-sky ceiling). Manual re-labeling from the
  curation panel ORs in `manual_override`, preserving the original
  provenance. The full-audit Parquet export embeds the bit dictionary as
  CF Conventions `flag_masks`/`flag_meanings` metadata on the `qc_flags`
  column, so external users decode without reading the code.
- **QC is non-destructive**: values are never modified, only labeled.
  Consumption (Explorer, tools, mean year) serves
  `config.USABLE_STATUSES` = `valid` + `suspect`; `bad` and `missing`
  are hidden from consumption but stay queryable forever.
- Nighttime irradiance is stored as measured (small offsets ≠ 0);
  the night-zero and the clipping of negative daytime offsets to 0 are
  consumption-side transforms.

### `audit_log` — the bitácora: every curation event

```sql
CREATE TABLE audit_log (
    timestamp  TIMESTAMP,  -- when the event happened
    event      VARCHAR,    -- ingest | manual-labeling | data-deletion
    file_name  VARCHAR,    -- source file (ingests)
    rows       BIGINT,     -- rows inserted / points labeled / rows deleted
    start_date TIMESTAMP,  -- data range affected
    end_date   TIMESTAMP,
    detail     JSON        -- full provenance, see below
);
```

`detail` carries the deep provenance per event — e.g. an `ingest` stores
`size_bytes`, the file's `sha256` (strong identity: the same content
under any name is recognized, and `previous_ingest` references the
earlier event if the content was already ingested), `rows_skipped`,
`rows_by_variable` (rows actually inserted per variable),
`conflicts_by_variable` (existing keys whose value/status differ in
the incoming file — kept as-is but reported, never silently discarded),
the full mapping report (`load_report`), the QC label counts of the
inserted rows (`labels`) and `qc_parameters`: a snapshot of every
QC threshold in force, including the active radiation profile — so
each label in the database is traceable to the exact parameters that
produced it, without depending on git history. A `manual-labeling` event
stores the mandatory `reason` and the `status_before` distribution
(what the data was before the change — informed reversal is possible).
The event is written in the same transaction as the change it
records: there is no mutation without a trace.

### `mean-year.parquet` — the derived product

A mean climatological year built from the usable data
(`config.USABLE_STATUSES`: `valid` + `suspect`), stored next to the
DB. It is a derived artifact: every mutation of `readings` (ingest,
manual labeling, deletion) regenerates it, so it can never go stale
relative to the database.

For every variable the file also stores `<variable>_years`: the number
of years of record behind each cell (distinct years with at least one
usable reading). No minimum number of years is enforced, so the product
exists from the first year of a station. The Explorer and the
photovoltaic tool show the range of years of the variables they use,
and the mean year should be read as indicative. The Statistics tab of
the Explorer offers the complete file as a download (*Download mean
year*), so the number of years of every cell is available to the user;
the year in its dates is nominal.

### Database access (explorer side)

All explorer-side reads go through `utils/db.py`:

- `query_valid(variables, fechas)` — wide format, usable statuses only
  (`config.USABLE_STATUSES`: valid + suspect), nighttime irradiance
  zeroed and negative irradiance clipped to 0 (the consumption product).
- `date_range()` — available date span.
- `query_with_status()` — raw audit export: all labels plus the
  `qc_flags` provenance bitmask, unfiltered.

No module loads data at import time: the explorer starts without a database
and the date selectors refresh per session.

---

## License

ClimaLab is released under the MIT License. See [`LICENSE`](LICENSE).

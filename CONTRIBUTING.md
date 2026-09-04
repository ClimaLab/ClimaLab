# Contributing to ClimaLab

Thanks for your interest! ClimaLab is a small research-driven project
(IER-UNAM); contributions of every size are welcome — tools, importers,
translations, bug reports and docs.

## Development setup

```bash
git clone https://github.com/climalab/climalab.git
cd climalab
uv run pytest -q                              # first run installs everything
uv run shiny run --port 8000 app_admin.py     # Admin
uv run shiny run --port 8080 app_explorer.py  # Explorer
```

Sample data to ingest lives in `data/` (see README §Adapting for what each
file demonstrates). The database is created at `../database/`; use
`CLIMALAB_DB_DIR` to point elsewhere.

## House rules (what a PR must respect)

1. **Layer rule:** `utils/` never imports Shiny and stays unit-testable;
   Shiny lives in `components/`. The test suite runs against `utils/`.
2. **Every user-facing text goes through `t()`** (`utils/i18n.py`) with an
   entry in `utils/dictionary.py` — never hardcode labels.
3. **Logical values are English and never translated** (variable names,
   status labels like `valid`/`non-physical`, audit-log event names);
   only their visible labels are.
4. **QC is non-destructive:** values are never modified, only labeled via
   `status`. Every mutation of `readings` must regenerate
   `mean-year.parquet` and leave an audit-log event.
5. `uv run pytest` green before the PR. If you touched app behavior,
   say what you exercised manually (which tabs, which flows).

## Where each contribution goes

- **A new analysis tool** → follow README §How to Add a New Tool: create
  the pair in `components/tools/`, the calculations in `utils/<tool>.py`,
  register it in `components/tools_registry.py` (one line), enable it in
  `config.enabled_tools`.
- **A new logger/importer** → README §Adapting ClimaLab to Your Station:
  one `load_<format>(path) -> (df_wide, report)` function in
  `utils/data_importing.py` + one line in the upload dispatch
  (`components/admin/ingest.py`).
- **Admin panels** → one module per panel in `components/admin/`.
- **Engineering changes** (QC rules, comfort/PV science) → `utils/`,
  with tests; cite sources for thresholds and equations in comments.

## Translations

All texts live in **one file**: `utils/dictionary.py`, as
`"key": {"en": "...", "es": "..."}` entries. Lookup is `t(key)` in
`utils/i18n.py`, which falls back to English when a language string is
missing — so **partial translations work from day one**.

- **Improve existing Spanish/English texts:** edit the entry in
  `utils/dictionary.py`; keep the `{placeholders}` intact (they are
  `str.format` fields). Run `uv run pytest tests/test_i18n.py`.
- **Add a new language** (e.g. French):
  1. Add your code to the accepted list in `utils/config.py`
     (`language not in ("en", "es")` → include `"fr"`).
  2. Add `"fr": "..."` to entries in `utils/dictionary.py` — start with
     the surfaces you use; anything missing falls back to English.
  3. Try it: `CLIMALAB_LANG=fr uv run shiny run app_explorer.py`.
  4. Don't translate logical values (rule 3 above) or dictionary keys.

## Issues

Open a GitHub issue with:

- **Bugs:** what you did, what you expected, what happened; your OS and
  Python version; if it involves data, attach a *minimal* file that
  reproduces it (or its mapping report from the upload step).
- **Feature ideas:** the scientific/operational need first, the proposed
  UI second.

Questions that are not issues: **gbv@ier.unam.mx**.

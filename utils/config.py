"""Site configuration for a ClimaLab instance.

This is the file an adopter edits to instantiate ClimaLab for another
station: site identity and sensor heights, paths, the logger-to-canonical
variable mapping, the enabled analysis tools and the QC rules. Logical
values (variable names, status labels, event names) are always English;
user-facing text lives in utils/dictionary.py (see utils.i18n).

Sections, in instantiation order (edit top-to-bottom):

  1. Site identity
  2. Paths & environment
  3. Variables & units
  4. Analysis tools & UI flags
  5. QC: verdicts & provenance (Level 1 + Level 2)
  6. QC: deterministic rules (sentinels, ranges, night)
  7. QC: radiation profiles (QCRad/BSRN)
  8. Derived products
"""

import os
from datetime import date
from pathlib import Path

# ── Site identity ─────────────────────────────────────────────────────

name = 'ClimaLab Explorer'
latitude = 18.85
longitude = -99.23
gmt = -6                 # UTC offset of the station clock (naive local time)
site_id = 2226728
altitude = 1250          # m above sea level — Temixco
station_pressure = 875   # hPa, typical station pressure (~alt2pres(1250));
                         # Rayleigh term of the radiation QC (ideally replace
                         # with the measured p_atm when that layer consumes it)

# Measurement heights (meters)
wind_speed_height       = 50
air_temperature_height  = 50
air_pressure_height     = 50

# Wind boundary-layer profile: power-law exponent α used to bring the
# wind measured at wind_speed_height down to other heights (comfort:
# person level, 1.5 m; UTCI: its 10 m reference height), as EnergyPlus
# does (Engineering Reference, §Local Wind Speed Calculations; ASHRAE
# terrain table). Site terrain: "rough, wooded country" (α=0.22,
# δ=370 m; δ would only matter if station and site had different
# terrains — here they are the same and the two-step profile reduces
# to (z/z_met)^α).
terrain_alpha = 0.22

# ── Paths & environment ───────────────────────────────────────────────

# Resolve the project root so paths work regardless of the current
# working directory. config.py lives inside utils/, so the root is the
# parent directory of this file.
_ROOT = Path(__file__).resolve().parent.parent

# Database directory:
#   - default: one level ABOVE the repo (<root>/database/) — what
#     production expects, so deployment needs no configuration
#   - optional override: CLIMALAB_DB_DIR env var (e.g. to point
#     elsewhere during development)
_DB_DIR = Path(os.environ.get("CLIMALAB_DB_DIR", _ROOT.parent / "database"))
_DB_DIR.mkdir(parents=True, exist_ok=True)

db_name = str(_DB_DIR / 'ClimaLab.db')
mean_year_name = str(_DB_DIR / 'mean-year.parquet')

# Seconds a connection waits when the database file is in use. Embedded
# DuckDB admits one process that writes or several that read: a query
# that arrives while the Admin is writing, or a write that arrives
# during a read, is retried up to this limit before it fails.
db_busy_timeout = 10.0

# UI language: "en" (default) | "es". Texts live in utils/dictionary.py
# and are accessed via utils.i18n.t(). Optional override with the
# CLIMALAB_LANG env var; unsupported values fall back to "en" with a
# warning instead of silently mixing languages.
language = os.environ.get("CLIMALAB_LANG", "en")
if language not in ("en", "es"):
    import warnings
    warnings.warn(f"CLIMALAB_LANG={language!r} is not supported "
                  "('en' | 'es'); falling back to 'en'.")
    language = "en"

# ── Variables & units ─────────────────────────────────────────────────

# Logger column → canonical variable name (the import contract; adapt
# this mapping for another station's logger)
variables = {
    "TIMESTAMP":"timestamp",
    "I_dir_Avg": "dni",
    "I_glo_Avg": "ghi",
    "I_dif_Avg": "dhi",
    "I_glo_inc_Avg": "ghi_inc",
    "I_uv_Avg": "uv",
    "AirTC_Avg": "tdb",
    "RH": "rh",
    "WS_ms_Avg": "ws",
    "WindDir": "wd",
    "CS106_PB_Avg": "p_atm",
    "Rain_mm_Tot": "rain_acc"
    }

variables_types = {
    "dni":  "float64",
    "ghi":  "float64",
    "ghi_inc":  "float64",
    "dhi":  "float64",
    "uv":   "float64",
    "tdb":  "float64",
    "rh":   "float64",
    "ws":   "float64",
    "wd":   "float64",
    "p_atm": "float64",
    "rain_acc": "float64",
}

# Canonical units per variable (single source; templates and the UI
# import them). Pressure in hPa (= mbar, as reported by the CS106
# barometer): WMO meteorological standard.
units = {
    "dni":      "W/m2",
    "ghi":      "W/m2",
    "ghi_inc":      "W/m2",
    "dhi":      "W/m2",
    "uv":       "W/m2",
    "tdb":      "Deg C",
    "rh":       "%",
    "ws":       "m/s",
    "wd":       "degrees",
    "p_atm":    "hPa",
    "rain_acc": "mm",
}

# ── Analysis tools & UI flags ─────────────────────────────────────────

# Analysis tools enabled in the Explorer. The full registry lives in
# components/tools_registry.py (TOOLS); removing a name from this list
# disables the tab without touching code. Optional override with the
# CLIMALAB_TOOLS env var (comma-separated names, e.g.
# CLIMALAB_TOOLS="sunpath,pv,comfort").
_tools_env = os.environ.get("CLIMALAB_TOOLS")
if _tools_env is not None:
    enabled_tools = [tool.strip() for tool in _tools_env.split(",") if tool.strip()]
else:
    enabled_tools = ["sunpath", "pv", "comfort"]

# "Delete database" button in the Admin (step 3). It exists for the
# CONFIGURATION stage of an instance: while variables and QC are being
# tuned, the database is deleted and rebuilt from the raw files several
# times ("rebuild, don't migrate" policy). Deletion is irreversible and
# has no backup: in production this must stay False (default) — turning
# it on is a deliberate decision by whoever is configuring the instance.
show_delete_database = False

# Explorer downloads tab: the per-variable coverage summary (text) is
# always shown; the graphic heatmap is optional
show_coverage_heatmap = True

# ── QC: verdicts & provenance (Level 1 + Level 2) ─────────────────────

# Quality labels for the readings table — LEVEL 1: the VERDICT (is it
# usable?), QARTOD-aligned (valid=1, suspect=3, bad=4, missing=9; see
# ETIQUETADO.md). The verdict never carries the cause — that is LEVEL 2
# (QC_TESTS bitmask below). Ingest pipeline order, with guard (each test
# runs only on data still valid):
#   missing (logger gap) → bad (sentinel, physical) → suspect (soft) → valid
# QARTOD's not_evaluated (2) is deliberately omitted: every canonical
# variable is guaranteed ≥2 applicable tests (physical_ranges entry —
# enforced by test_config_sanidad — plus the global sentinels; the
# irradiance components add the QCRad battery on top).
STATUS_VALUES = ['valid', 'suspect', 'bad', 'missing']

# Colors per label (single source; the UI imports them)
STATUS_COLORS = {
    'valid':   'tab:green',
    'suspect': 'tab:orange',   # NOT olive: green's neighbor under deuteranopia
    'bad':     'tab:red',
    'missing': 'tab:gray',
}

# Statuses served to CONSUMPTION (Explorer reads, mean year, the
# useful-coverage metric). Operator decision (2026-07-14): 'suspect' —
# physically possible but improbable/inconsistent — IS served alongside
# 'valid'; 'bad' and 'missing' never are.
USABLE_STATUSES = ('valid', 'suspect')

# Statuses the maintainer can assign manually from the curation panel.
# 'missing' is excluded: only the logger produces it.
MANUAL_STATUSES = ('valid', 'suspect', 'bad')

# LEVEL 2 — provenance bitmask (UINT16, stored in readings.qc_flags;
# serialized on export as CF Conventions flag_masks/flag_meanings).
# One bit per test; a value can carry several bits. The verdict comes
# from STATUS_VALUES; these bits answer "which test(s) fired".
QC_TESTS = {
    'sentinel':          1 << 0,   # sentinel within ±sentinel_tolerance → bad
    'range_physical':    1 << 1,   # flat per-variable range → bad
    'bsrn_physical':     1 << 2,   # QCRad physically-possible (zenith-dep.) → bad
    'bsrn_extreme':      1 << 3,   # QCRad extremely-rare → suspect
    'qcrad_closure':     1 << 4,   # 3-component closure (non-definitive) → suspect
    'qcrad_diffuse':     1 << 5,   # DHI/GHI ratio (non-definitive) → suspect
    'clearsky_ceiling':  1 << 6,   # csi > csi_max (pvlib, site altitude) → suspect
    'manual_override':   1 << 7,   # maintainer intervention (curation panel)
    'missing_gap':       1 << 8,   # the logger reported nothing → missing
    'logger_epoch':      1 << 9,   # RESERVED: datalogger epoch/era
    'night_irradiance':  1 << 10,  # positive irradiance at night → bad
    'tropical_minima':   1 << 11,  # Nollas GHImin / Rayleigh DHI min → suspect
}

# ── QC: deterministic rules (sentinels, ranges, night) ────────────────

# Sentinel values per variable (sensor disconnected or failing).
# The '*' key applies to all variables.
# The 500 of p_atm is a site value, chosen by the ESOLMET staff for
# their barometer: another station must declare the failure codes of
# its own logger and sensors. The p_atm failure value observed in the
# database is ~499.945, not exactly 500.
sentinels = {
    '*':     [9999, -9999],
    'p_atm': [500],
}

# Sentinels trigger within ±tolerance: the logger applies its
# calibration to the failure value (e.g. p_atm's nominal 500 arrives
# as ~499.945), so exact equality would never match. Site value
# (ESOLMET).
sentinel_tolerance = 1.0

# Physically possible ranges per variable: (min, max).
# None = bound not defined (QC does not label on that side).
# Origin of each bound:
# - "definition": it follows from the definition of the variable (a
#   percentage, an angle, a quantity that cannot be negative) and holds
#   at any site;
# - "site (ESOLMET)": chosen by the ESOLMET staff for their station, not
#   a general value. Another station derives the pressure range from
#   its altitude and the temperature range, like any upper bound for
#   wind speed or rainfall, from the climatological record of its area.
#
# Irradiance ceilings are DELEGATED to the radiation QC
# (utils/qc_radiation.py, bsrn_physical bit): the QCRad
# physically-possible limit is zenith-dependent (~2,000 W/m² at noon,
# decreasing toward the horizon) — a flat solar-constant cap mislabeled
# real tropical cloud enhancement (>1,400 W/m² documented, Long & Shi
# 2008) as bad. The -4 W/m² floor stays: BSRN physically-possible
# minimum (thermopile night offset). NOTE: with qc_radiation_profile =
# "off", irradiance keeps only the floor and the sentinels — the
# ceiling is part of the radiation QC layer.
physical_ranges = {
    'dni':      (-4, None),
    'ghi':      (-4, None),
    'ghi_inc':  (-4, None),            # site variable (tilted plane): BSRN floor, no flat ceiling
    'dhi':      (-4, None),
    'uv':       (0, None),             # definition: non-negative
    'tdb':      (8, 55),               # °C; site (ESOLMET)
    'rh':       (0, 100),              # definition: a percentage
    'ws':       (0, None),             # definition: non-negative; no upper bound declared
    'wd':       (0, 360),              # definition: an angle
    'p_atm':    (800, 900),            # hPa; site (ESOLMET)
    'rain_acc': (0, None),             # definition: non-negative accumulation; no upper bound declared
}

# Nighttime irradiance ceiling (W/m²): with the sun below the horizon,
# real irradiance is ~0 (moonlight < 0.3 W/m²); positive values above
# this threshold are labeled bad (bit night_irradiance). pvanalytics
# does NOT recompute this: the formal BSRN nighttime maximum
# (Sa·1.5·μ0^1.2 + 100 with μ0=0 → ~100 W/m²) is too lax; 5 W/m² is the
# operational site threshold (> typical 1-5 W/m² thermopile offset).
# With the flat irradiance ceilings delegated to QCRad (above), this
# rule is the effective nighttime ceiling. The nighttime minimum needs
# no constant of its own: the -4 W/m² floor covers it (BSRN).
night_irradiance_max = 5

# ── QC: radiation profiles (QCRad/BSRN) ───────────────────────────────

# Radiation QC profiles — threshold-by-threshold configuration of the
# QCRad/BSRN battery for ghi/dhi/dni (implemented via pvanalytics; see
# utils/qc_radiation.py, and ETIQUETADO.md for the verdict/provenance
# mapping). References (full list with DOIs in QC.md §8):
# - Long, C.N. & Shi, Y. (2008). An Automated Quality Assessment and
#   Control Algorithm for Surface Radiation Measurements. The Open
#   Atmospheric Science Journal 2, 23-37.
#   doi:10.2174/1874282300802010023   [limits + consistency tests]
# - Long, C.N. & Dutton, E.G. BSRN Global Network recommended QC tests,
#   V2.0.   [physically-possible / extremely-rare limits]
# - Nollas, F.M., Salazar, G.A. & Gueymard, C.A. (2023). Renewable
#   Energy 202. doi:10.1016/j.renene.2022.11.056   [tropical minima]
#
# limits_hard = "physical" (QCRad physically-possible) is the only
# correct hard tier: failing it is physically impossible → verdict bad.
# "extreme" (extremely-rare) belongs in limits_soft → suspect: real
# tropical cloud enhancement exceeds it for minutes at a time — a hard
# "extreme" would mislabel real data. Consistency with physical_ranges:
# the flat irradiance ceiling was removed (see note above) — the
# zenith-dependent bsrn_physical limit is the single ceiling.
#
# Active profile — the two DETECTION modes:
# "qcrad_default" = literature thresholds as published (mid-latitude;
# what pvanalytics ships) — the general case and the paper's baseline;
# "intertropical" = Temixco site profile (cloud-enhancement-tolerant
# ceilings, altitude-aware clear sky, tropical minimum envelopes);
# "off" disables the layer (irradiance then keeps only floor+sentinels).
# The 3-component closure test is identical in both profiles: it is
# algebra between simultaneous sensors, not climate.
qc_radiation_profile = "intertropical"

QC_RADIATION_PROFILES = {
    "qcrad_default": {
        "limits_hard": "physical",   # physically-possible limit → bad
        "limits_soft": "extreme",    # extremely-rare limit → suspect
        "consistency": None,         # None = pvanalytics QCRAD_CONSISTENCY
        "csi_max": 1.1,              # clear-sky index ceiling → suspect
    },
    "intertropical": {
        "limits_hard": "physical",   # the physical limit is NOT touched
        # relaxed extreme ceiling: real tropical cloud-enhancement spikes
        # (>1400 W/m² for minutes; Long & Shi, tropical Pacific) → suspect
        "limits_soft": {"ghi_ub": {"mult": 1.3,  "exp": 1.2, "min": 50},
                        "dhi_ub": {"mult": 0.75, "exp": 1.2, "min": 30},
                        "dni_ub": {"mult": 0.95, "exp": 0.2, "min": 10},
                        "ghi_lb": -2.0, "dhi_lb": -2.0, "dni_lb": -2.0},
        "consistency": None,         # closure is not climatic: same test
        "csi_max": 1.25,             # tolerates enhancement over clear sky
        "minima": True,              # Nollas GHImin + Rayleigh DHI minimum
    },
}

# Evaluation guards for the radiation battery (shared by both profiles;
# they gate when a test is evaluated, not what it detects):
# - csi_min_clearsky (W/m²): the clear-sky ceiling is only evaluated
#   when modeled clear-sky GHI exceeds this floor; near sunrise/sunset
#   the measured/model ratio is unstable (model → 0) and would flag
#   trivial dawn offsets.
# - minima_max_zenith (degrees): tropical minimum envelopes are only
#   evaluated below this solar zenith angle, to avoid false positives
#   near the horizon. Nollas et al. (2023) give the envelope of global
#   irradiance as valid for zenith below 90°; the cut at 85° is a site
#   value (ESOLMET).
# - rayleigh_min_ghi (W/m²), rayleigh_max_diffuse_ratio and
#   rayleigh_margin (W/m²): the Rayleigh diffuse minimum is evaluated
#   as published (Long & Shi 2008): only when GHI exceeds the first and
#   DHI/GHI stays below the second — under an overcast sky the diffuse
#   irradiance legitimately falls below the clear-sky Rayleigh value —
#   and DHI must fall below the limit by more than the margin.
csi_min_clearsky = 50
minima_max_zenith = 85.0
rayleigh_min_ghi = 50
rayleigh_max_diffuse_ratio = 0.8
rayleigh_margin = 1.0

# ── Derived products ──────────────────────────────────────────────────

# Ingest guard: rows dated before this year are dropped (logger garbage
# timestamps — the raw archive really contains 1934/1990-dated rows);
# ESOLMET production starts 2001-04-06. Dropped rows are REPORTED in the
# arrival table (never silent). Adjust for another station (README
# §Adapting).
min_year = 2001

# Container year stamped on the mean-year index (mean-year.parquet);
# it is only the index container — figures never show the year
mean_year = date.today().year

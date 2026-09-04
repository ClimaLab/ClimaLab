"""File importers — the ingest EXTENSION POINT (per data source).

To adapt ClimaLab to another station or logger, rewrite ONLY the functions
in this module; the rest of the pipeline does not change. Both functions
fulfil the same contract:

    load_csv(path)     -> (df_wide, report)
    load_parquet(path) -> (df_wide, report)

``df_wide``
    Wide-format DataFrame indexed by local timestamp, with the canonical
    columns present (the values of ``config.variables``) as numeric types.

``report`` (dict with the raw file's arrival signals)
    ``mapped``             file columns → canonical names
    ``missing``            expected canonical columns that did not arrive
    ``ignored``            unrecognized file columns
    ``coerced``            {column: n} non-numeric values → NaN
    ``bad_timestamps``     rows with invalid timestamp, dropped
    ``dropped_pre_min_year`` rows dated before config.min_year, dropped
                           (logger clock garbage — reported, never silent)
    ``dropped_duplicates`` duplicate timestamps removed
    ``wrong_dtype``        (Parquet only) columns excluded for non-numeric type

Assumptions of the CURRENT implementations (what a new importer may change):
- **CSV**: Campbell TOA5 format — rows 0/2/3 are metadata
  (``skiprows=[0, 2, 3]``); the header row is mapped via
  ``config.variables``. Only rejection: missing ``TIMESTAMP`` column.
- **Parquet**: clean canonical schema, date as a datetime index. Only
  rejection: non-datetime index. Non-numeric columns are excluded.
- Rows before ``config.min_year`` are filtered out.
- **Resolution**: timestamps are floored to the MINUTE grid here, at the
  import boundary — the storage identity of a measurement is
  ``(date@minute, variable)`` across sources (SW-14/D5; F2.2). Sub-minute
  collisions surface as ``dropped_duplicates`` in the arrival table,
  never silently at INSERT. A true sub-minute logger requires revisiting
  this (reserved decision).
- Deduplicates by timestamp AFTER flooring (first wins).
- **Timezone**: naive local station time is the contract; a tz-aware
  Parquet index is REJECTED with an actionable message (operator
  decision, F2.2) — dropping the tz without converting would silently
  shift all data.

Next stage (NOT rewritten per source): ``df_wide`` goes to
``utils.qc.apply_qc``, which labels every value (``status``) and delivers
long format ready for the database. That QC is source-agnostic (driven by
``config``), so it is normally kept as-is.
"""

import pandas as pd

from .config import variables, min_year, variables_types
from .i18n import t


def _finish_load(df: pd.DataFrame, mapped: dict, missing: list,
                 ignored: list, bad_timestamps: int) -> tuple:
    """Pasos comunes del final de la carga tolerante.

    Filtra ``min_year``, coerciona valores no numéricos a NaN (contando por
    columna), deduplica SOLO por timestamp (el ``drop_duplicates()`` por
    valores anterior eliminaba filas legítimas de timestamps distintos con
    lecturas idénticas), ordena y arma el reporte de mapeo.
    """
    # guarda anti-basura (min_year): relojes de logger des-configurados
    # estampan fechas absurdas (el archivo crudo real trae filas de
    # 1934/1990). El descarte se CUENTA y se reporta en la tabla de
    # llegada — era el único descarte mudo del flujo (PLAN-CONFIG p.8)
    antes_min_year = len(df)
    df = df[df.index.year >= min_year].copy()
    dropped_pre_min_year = int(antes_min_year - len(df))

    # F2.2 (BUGS-from-CODEX.md): el truncado a la rejilla de MINUTO ocurre
    # AQUÍ, en la frontera de importación — el dedup de abajo cuenta las
    # colisiones a la resolución de almacenamiento real (visibles en la
    # tabla de llegada), en vez de que el INSERT las trague en silencio.
    # La llave (date, variable) es identidad a minuto ENTRE fuentes: un
    # CSV del logger y un parquet consolidado del mismo dato coinciden.
    df.index = df.index.floor("min")

    # valores no numéricos → NaN (hueco), contando por columna
    coerced = {}
    for col in df.columns:
        na_before = int(df[col].isna().sum())
        df[col] = pd.to_numeric(df[col], errors="coerce")
        n = int(df[col].isna().sum()) - na_before
        if n:
            coerced[col] = n
    df = df.astype({c: variables_types[c] for c in df.columns})

    # dedup solo por timestamp
    dropped_duplicates = int(df.index.duplicated().sum())
    df = df[~df.index.duplicated(keep="first")]
    df = df.sort_index()

    report = {
        "mapped": mapped,
        "missing": missing,
        "ignored": ignored,
        "coerced": coerced,
        "bad_timestamps": bad_timestamps,
        "dropped_pre_min_year": dropped_pre_min_year,
        "dropped_duplicates": dropped_duplicates,
        "n_rows": len(df),
    }
    return df, report


def load_csv(filepath: str) -> tuple:
    """Read a logger CSV (Campbell TOA5) with a tolerant criterion.

    Maps what it can and reports what it cannot — never rejects for
    missing/extra columns or corrupt values. Only rejection: no TIMESTAMP
    column (without time there is no series).

    Returns
    -------
    (pandas.DataFrame, dict)
        df ancho indexado por timestamps locales con las variables canónicas
        presentes, y el reporte de mapeo: mapped / missing / ignored /
        coerced / bad_timestamps / dropped_duplicates / n_rows.
    """
    df = pd.read_csv(filepath, skiprows=[0, 2, 3], low_memory=False)

    raw_expected = list(variables.keys())
    present = [c for c in raw_expected if c in df.columns]
    missing = [c for c in raw_expected if c not in df.columns]
    ignored = [c for c in df.columns if c not in raw_expected]

    # único rechazo: sin timestamp no hay serie temporal
    if "TIMESTAMP" not in present:
        raise ValueError(t("import.error.no_timestamp"))

    df = df[present].rename(columns=variables)

    # timestamps: formato del logger; si ninguno parsea, reintenta infiriendo
    ts = pd.to_datetime(df["timestamp"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
    if ts.isna().all():
        ts = pd.to_datetime(df["timestamp"], errors="coerce")
    bad_timestamps = int(ts.isna().sum())
    df["timestamp"] = ts
    df = df.dropna(subset=["timestamp"]).set_index("timestamp")

    mapped = {raw: variables[raw] for raw in present if raw != "TIMESTAMP"}
    return _finish_load(df, mapped, missing, ignored, bad_timestamps)


def load_parquet(filepath: str) -> tuple:
    """Read a canonical-schema Parquet with a strict format contract.

    Parquet is the "clean" format: the date MUST come as a datetime index
    and dtypes must be numeric (float/int, per config.variables_types).
    Tolerance is columns-only: it may bring fewer or more — missing ones
    are reported and unrecognized ones ignored with a notice; only the
    canonical columns reach the database.

    Rejection (ValueError): non-datetime index.
    """
    df = pd.read_parquet(filepath, engine="pyarrow")

    # contrato: la fecha viene como índice datetime — sin fallbacks
    if not pd.api.types.is_datetime64_any_dtype(df.index):
        raise ValueError(t("import.error.no_datetime_index"))
    # contrato: hora LOCAL naive de la estación. Un índice timezone-aware
    # se RECHAZA (decisión del operador, F2.2): soltarle el tz sin
    # convertir desplazaría todos los datos en silencio (p. ej. 6 h si
    # viniera en UTC) — el error de quien exporta debe verse, no taparse
    if getattr(df.index, "tz", None) is not None:
        raise ValueError(t("import.error.tz_aware"))
    df.index.name = "timestamp"
    bad_timestamps = int(df.index.isna().sum())
    df = df[~df.index.isna()]

    canonical = [v for v in variables.values() if v != "timestamp"]
    present = [c for c in df.columns if c in canonical]
    missing = [c for c in canonical if c not in df.columns]
    ignored = [c for c in df.columns if c not in canonical]

    # contrato: tipos numéricos (float/int) según config.variables_types;
    # una columna no numérica viola el contrato y se excluye con aviso
    wrong_dtype = [c for c in present if not pd.api.types.is_numeric_dtype(df[c])]
    present = [c for c in present if c not in wrong_dtype]
    df = df[present].astype({c: variables_types[c] for c in present})

    mapped = {c: c for c in present}   # ya viene canónico: mapeo identidad
    df, report = _finish_load(df, mapped, missing, ignored, bad_timestamps)
    report["wrong_dtype"] = wrong_dtype
    return df, report

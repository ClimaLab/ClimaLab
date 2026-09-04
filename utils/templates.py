"""Generadores de plantillas de datos.

Las plantillas se derivan de utils/config.py (variables, variables_types):
si cambia el mapeo de columnas, las plantillas cambian solas.
"""

import io

import pandas as pd

from .config import variables, variables_types, units as _UNITS

# Agregación por variable (fila 4 del TOA5, informativa)
_AGG = {
    "dni": "Avg", "ghi": "Avg", "ghi_inc": "Avg", "dhi": "Avg", "uv": "Avg",
    "tdb": "Avg", "rh": "Smp", "ws": "Avg", "wd": "Smp",
    "p_atm": "Avg", "rain_acc": "Tot",
}

# Filas de ejemplo: valores plausibles de un mediodía despejado en el sitio
# (distintas entre sí: la deduplicación de la carga es solo por timestamp).
# Una variable canónica sin valor aquí sale como 0.0 (_sample): así la
# plantilla no se rompe al agregar variables propias del sitio en config.
_SAMPLE_ROWS = {
    "2025-01-01 12:00:00": {
        "dni": 650.5, "ghi": 820.3, "ghi_inc": 905.4, "dhi": 210.7, "uv": 35.2, "tdb": 24.8,
        "rh": 45.3, "ws": 2.1, "wd": 180.5, "p_atm": 873.2, "rain_acc": 0.0,
    },
    "2025-01-01 12:10:00": {
        "dni": 655.1, "ghi": 824.9, "ghi_inc": 910.2, "dhi": 209.4, "uv": 35.6, "tdb": 25.1,
        "rh": 44.8, "ws": 2.4, "wd": 175.2, "p_atm": 873.1, "rain_acc": 0.0,
    },
    "2025-01-01 12:20:00": {
        "dni": 648.9, "ghi": 818.6, "ghi_inc": 903.8, "dhi": 212.3, "uv": 35.0, "tdb": 25.3,
        "rh": 44.2, "ws": 2.2, "wd": 182.7, "p_atm": 873.0, "rain_acc": 0.0,
    },
}


def _sample(row: dict, col: str) -> float:
    """Valor de ejemplo de una variable; 0.0 si no tiene fila propia."""
    return row.get(col, 0.0)


def _canonical_cols() -> list:
    """Variables canónicas en el orden de config, sin el timestamp."""
    return [v for v in variables.values() if v != "timestamp"]


def template_csv() -> str:
    """Plantilla CSV con la estructura Campbell TOA5 que acepta load_csv.

    Cuatro filas de encabezado (metadatos, nombres crudos, unidades,
    agregación) + filas de datos de ejemplo. Los nombres de columna son
    exactamente los que espera el mapeo de config.variables.
    """
    raw = list(variables.keys())            # TIMESTAMP primero
    canon = [variables[r] for r in raw]

    header_rows = [
        ["TOA5", "ClimaLab", "CR6", "0000", "CR6.Std",
         "CPU:plantilla-climalab", "0", "Table10min"],
        raw,
        ["TS"] + [_UNITS.get(c, "") for c in canon[1:]],
        [""] + [_AGG.get(c, "") for c in canon[1:]],
    ]
    header = "\n".join(
        ",".join(f'"{field}"' for field in row) for row in header_rows
    )
    data = "\n".join(
        ",".join([f'"{ts}"'] + [str(_sample(row, c)) for c in canon[1:]])
        for ts, row in _SAMPLE_ROWS.items()
    )
    return header + "\n" + data + "\n"


def template_parquet() -> bytes:
    """Plantilla Parquet con el schema canónico que acepta load_parquet.

    Contrato: la fecha va como ÍNDICE datetime (no como columna) y una
    columna por variable canónica con el dtype de config.variables_types.
    """
    canon = _canonical_cols()
    df = pd.DataFrame(
        {c: [_sample(row, c) for row in _SAMPLE_ROWS.values()] for c in canon},
        index=pd.DatetimeIndex(pd.to_datetime(list(_SAMPLE_ROWS.keys())),
                               name="timestamp"),
    )
    df = df.astype({c: variables_types[c] for c in canon})

    buf = io.BytesIO()
    df.to_parquet(buf, engine="pyarrow", index=True)
    return buf.getvalue()

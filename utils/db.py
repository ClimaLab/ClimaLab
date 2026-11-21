"""Acceso único a la base para el lado de consumo (explorer).

Todas las lecturas de ``readings`` del explorer pasan por aquí: el filtro
de status usable (``config.USABLE_STATUSES`` — valid y suspect, decisión
del operador 2026-07-14) y el cero nocturno de irradiancia viven en un
solo lugar, y cada consumidor pide únicamente las variables y el rango
que usa.

Criterio de errores (SW-13) — "sin datos" y "algo se rompió" no deben
verse iguales:
- Base inexistente (``Path.exists()`` ANTES de conectar — no se puede
  distinguir por excepción: archivo faltante y archivo corrupto lanzan
  la misma ``IOException``) o base sin la tabla (``CatalogException``,
  estado normal antes de la primera ingesta) → vacío en silencio; es la
  instalación fresca.
- Cualquier otro error de DuckDB (base corrupta, esquema inesperado,
  o un escritor que no liberó el archivo dentro de
  ``config.db_busy_timeout`` — ``db_connection`` espera antes de
  fallar) → se LOGUEA con contexto y se devuelve vacío: la UI sigue
  viva pero queda rastro de la causa.
- Errores fuera de DuckDB (bugs nuestros) no se capturan: deben tronar.
"""

import logging
from pathlib import Path

import duckdb
import pandas as pd

from .config import db_name, USABLE_STATUSES
from .coverage import daily_coverage
from .db_helpers import db_connection  # re-export: API pública en db.py
from .solar_geometry import zero_night_irradiance

log = logging.getLogger(__name__)

# fragmento único del filtro de consumo: "'valid', 'suspect'"
USABLE_SQL = ", ".join(f"'{s}'" for s in USABLE_STATUSES)


# Fragmento SQL único para rangos "inclusivos al día completo" (SW-4).
# El fin viene del date picker como fecha (p. ej. '2024-01-03') y la
# intención es incluir TODO ese día: intervalo semiabierto
# [inicio, fin + 1 día) — entra hasta el 2024-01-03 23:59:59.999 y NO las
# 00:00:00 del 2024-01-04 (que siempre existen a resolución de minuto y el
# operador no seleccionó). Parámetros SQL: (inicio, fin), en ese orden.
DATE_RANGE_SQL = ("date >= ?::TIMESTAMP"
                  " AND date < ?::TIMESTAMP + INTERVAL '1 day'")

# Filas que el mantenedor PUEDE re-etiquetar: un hueco del logger
# (missing / value NULL) es inmutable — ETQ-02 de BUGS-from-CODEX.md.
# Lo usan el conteo mostrado, la confirmación y el UPDATE: lo que se
# muestra = lo que se ejecuta.
LABELABLE_SQL = "COALESCE(status,'valid') <> 'missing' AND value IS NOT NULL"


def query_valid(variables=None, fechas=None, night_zero=True,
                db_path: str = db_name) -> pd.DataFrame:
    """Datos de CONSUMO: solo ``valid``, formato ancho, noche⇒0.

    Parameters
    ----------
    variables : list[str] | None
        Variables canónicas a consultar; None = todas.
    fechas : tuple | None
        ``(inicio, fin)`` — el fin es inclusivo al día completo.
    night_zero : bool
        Aplicar irradiancia nocturna = 0 (transformación de consumo;
        la base conserva lo medido).

    Returns
    -------
    pandas.DataFrame
        Formato ancho indexado por timestamp; vacío si no hay base o datos.
    """
    q = ("SELECT date, variable, value FROM readings "
         f"WHERE COALESCE(status,'valid') IN ({USABLE_SQL})")
    params = []
    if variables:
        ph = ",".join("?" * len(variables))
        q += f" AND variable IN ({ph})"
        params.extend(variables)
    if fechas is not None:
        q += f" AND {DATE_RANGE_SQL}"
        params.extend([str(fechas[0]), str(fechas[1])])
    q += " ORDER BY date"
    if not Path(db_path).exists():
        return pd.DataFrame()
    try:
        with db_connection(db_path) as con:
            df = con.execute(q, params).fetchdf()
    except duckdb.CatalogException:
        return pd.DataFrame()      # base sin tabla aún (pre-primera ingesta)
    except duckdb.Error:
        log.exception("query_valid: fallo leyendo %s", db_path)
        return pd.DataFrame()
    if df.empty:
        return pd.DataFrame()
    df = df.pivot(index="date", columns="variable", values="value")
    if night_zero:
        df = zero_night_irradiance(df)
    return df


def years_coverage(variable: str = "tdb", db_path: str = db_name) -> dict:
    """Años con datos ÚTILES de *variable* y su cobertura (0–1).

    Delegación a ``coverage.daily_coverage`` — única fuente de la métrica
    (SW-6): útil = ``value IS NOT NULL`` y status usable, contra la
    cadencia inferida por día; una hora con 1 muestra de 6 cuenta 1/6, no 1
    (antes: ``COUNT(DISTINCT hora)`` sobreestimaba, y las filas NULL
    contaban). Denominador = año calendario completo — un año con datos
    solo de abril a diciembre no puede dar 1.0. ``{}`` sin base o datos.
    """
    matriz = daily_coverage(db_path=db_path)
    if matriz.empty or variable not in matriz.columns:
        return {}
    serie = matriz[variable]
    return {
        int(anio): float(
            g.sum() / (366 if pd.Timestamp(int(anio), 12, 31).is_leap_year
                       else 365))
        for anio, g in serie.groupby(serie.index.year)
    }


def date_range(db_path: str = db_name):
    """``(min, max)`` de los datos usables (valid/suspect), o ``None`` sin base/datos.

    Para inicializar selectores de fecha con arranque seguro.
    """
    if not Path(db_path).exists():
        return None
    try:
        with db_connection(db_path) as con:
            row = con.execute(
                "SELECT min(date), max(date) FROM readings "
                f"WHERE COALESCE(status,'valid') IN ({USABLE_SQL})").fetchone()
    except duckdb.CatalogException:
        return None                # base sin tabla aún (pre-primera ingesta)
    except duckdb.Error:
        log.exception("date_range: fallo leyendo %s", db_path)
        return None
    if row is None or row[0] is None:
        return None
    return row[0], row[1]


def date_range_safe(db_path: str = db_name):
    """``(min, max)`` como Timestamps; sin base, el último año hasta hoy.

    Para construir selectores de fecha con arranque seguro: la UI se define
    a import-time y no debe tronar ni cargar datos pesados.
    """
    rango = date_range(db_path)
    if rango is None:
        hoy = pd.Timestamp.today().normalize()
        return hoy - pd.DateOffset(years=1), hoy
    return pd.to_datetime(rango[0]), pd.to_datetime(rango[1])


def query_with_status(fechas=None, db_path: str = db_name) -> pd.DataFrame:
    """Datos de AUDITORÍA: todas las etiquetas, status y procedencia, crudos.

    Sin filtro de consumo y sin noche⇒0 — entrega lo que el sensor midió,
    con el veredicto (``status``) y la máscara de procedencia
    (``qc_flags``, bits en ``config.QC_TESTS``).

    Returns
    -------
    pandas.DataFrame
        Formato largo ``(date, variable, value, status, qc_flags)``.
    """
    q = ("SELECT date, variable, value, COALESCE(status,'valid') AS status, "
         "COALESCE(qc_flags, 0) AS qc_flags FROM readings")
    params = []
    if fechas is not None:
        q += f" WHERE {DATE_RANGE_SQL}"
        params.extend([str(fechas[0]), str(fechas[1])])
    q += " ORDER BY date"
    if not Path(db_path).exists():
        return pd.DataFrame()
    try:
        with db_connection(db_path) as con:
            df = con.execute(q, params).fetchdf()
    except duckdb.CatalogException:
        return pd.DataFrame()      # base sin tabla aún (pre-primera ingesta)
    except duckdb.Error:
        log.exception("query_with_status: fallo leyendo %s", db_path)
        return pd.DataFrame()
    return df

"""Acceso único al año climatológico promedio (mean-year.parquet).

El parquet es un DERIVADO: la app Admin lo regenera con cada mutación de
`readings` (regla en `_build_mean_year`); en una instalación fresca aún no
existe. Todo consumidor pasa por aquí y maneja `None` mostrando un mensaje
accionable (clave i18n `common.msg.no_mean_year`) en vez de tronar con
FileNotFoundError (H10 / SW-7).
"""

import os

import pandas as pd
import pyarrow.parquet as pq

from . import config
from .config import mean_year_name
from .db_helpers import db_connection
from .i18n import t
from .solar_geometry import zero_night_irradiance

# Sufijo de las columnas de cobertura: `<variable>_years` guarda cuántos
# años de registro hay detrás de cada celda de `<variable>`.
YEARS_SUFFIX = "_years"


def mean_year_mtime():
    """mtime del parquet, o None si no existe — para caches por versión."""
    try:
        return os.path.getmtime(mean_year_name)
    except OSError:
        return None


def load_mean_year(columns=None):
    """DataFrame del año promedio (índice datetime ordenado), o None.

    None significa "el parquet aún no existe" (nadie ha ingestado datos);
    el llamador decide qué mensaje mostrar. `columns` recorta la lectura,
    igual que pd.read_parquet(columns=...).
    """
    try:
        df = pd.read_parquet(mean_year_name, columns=columns)
    except (FileNotFoundError, OSError):
        return None
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)
    return df.sort_index()


def mean_year_bytes():
    """Contenido de mean-year.parquet tal como está en disco, o None.

    Es la descarga del Explorer (pestaña Statistics): el producto
    completo, con el promedio y los años de registro por celda
    (``<variable>_years``) de todas las variables. None significa que el
    parquet aún no existe.
    """
    try:
        with open(mean_year_name, "rb") as f:
            return f.read()
    except (FileNotFoundError, OSError):
        return None


def mean_year_years(columns):
    """``(mín, máx)`` de años de registro por celda entre `columns`, o None.

    Lee las columnas ``<variable>_years`` del parquet. El rango cubre las
    celdas del producto: un instante del calendario sin ninguna lectura
    no tiene fila. None significa que no hay qué reportar: el parquet no
    existe, lo construyó una versión anterior (sin esas columnas) o no
    trae ninguna de las variables pedidas.
    """
    try:
        disponibles = set(pq.read_schema(mean_year_name).names)
        cols = [c + YEARS_SUFFIX for c in columns
                if c + YEARS_SUFFIX in disponibles]
        if not cols:
            return None
        years = pd.read_parquet(mean_year_name, columns=cols)
    except (FileNotFoundError, OSError):
        return None
    if years.empty:
        return None
    return int(years.min().min()), int(years.max().max())


def mean_year_years_note(columns):
    """Texto de la nota de años de registro (i18n), o None si no aplica."""
    rango = mean_year_years(columns)
    if rango is None:
        return None
    lo, hi = rango
    years = str(lo) if lo == hi else f"{lo}–{hi}"
    return t("common.note.mean_year_years", years=years)


def build_mean_year(db_path=None, out_path=None):
    """Construye mean-year.parquet desde los datos USABLES de la base
    (``config.USABLE_STATUSES``: valid y suspect — excluir suspect
    sesgaría a la baja el realce de nubes real; decisión del operador
    2026-07-14).

    Además del promedio guarda, por variable, la columna
    ``<variable>_years``: el número de años de registro detrás de cada
    celda. No se exige un mínimo de años (una estación puede empezar con
    uno solo); el producto informa cuántos tiene.

    ÚNICO constructor del derivado: la app Admin delega aquí
    (``_build_mean_year``) y el script de demo/CI lo llama sin UI.
    Defaults: las rutas de config. Regresa la ruta del parquet escrito.
    """
    if db_path is None:
        db_path = config.db_name
    if out_path is None:
        out_path = mean_year_name

    usable = ", ".join(f"'{s}'" for s in config.USABLE_STATUSES)
    # constructor del derivado: los errores se propagan — debe fallar fuerte
    with db_connection(db_path) as con:
        df = con.execute(
            "SELECT date, variable, value FROM readings "
            f"WHERE COALESCE(status, 'valid') IN ({usable}) ORDER BY date"
        ).fetchdf()
    df = df.pivot(index="date", columns="variable", values="value")
    df = zero_night_irradiance(df)  # noche⇒0 antes de promediar (en memoria)

    # sin 29-feb: no distorsionar el promedio con años bisiestos
    df = df[~((df.index.month == 2) & (df.index.day == 29))]

    keys = [df.index.month, df.index.day, df.index.hour, df.index.minute]
    average_year = df.groupby(keys).mean().copy()

    # años de registro detrás de cada celda: años DISTINTOS con al menos
    # una lectura usable (no lecturas: una resolución menor a un minuto
    # no infla la cuenta). Mismo índice que el promedio.
    years = (df.notna().groupby([df.index.year, *keys]).any()
               .groupby(level=[1, 2, 3, 4]).sum())
    average_year = pd.concat(
        [average_year, years.add_suffix(YEARS_SUFFIX)], axis=1)

    idx = average_year.index.to_frame(
        index=False, name=["month", "day", "hour", "minute"])
    typical_dates = pd.to_datetime({
        "year": config.mean_year,
        "month": idx["month"],
        "day": idx["day"],
        "hour": idx["hour"],
        "minute": idx["minute"],
    })

    average_year.index = typical_dates
    average_year = average_year.sort_index()
    average_year.to_parquet(out_path)
    return out_path

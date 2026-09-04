"""Acceso único al año climatológico promedio (mean-year.parquet).

El parquet es un DERIVADO: la app Admin lo regenera con cada mutación de
`readings` (regla en `_build_mean_year`); en una instalación fresca aún no
existe. Todo consumidor pasa por aquí y maneja `None` mostrando un mensaje
accionable (clave i18n `common.msg.no_mean_year`) en vez de tronar con
FileNotFoundError (H10 / SW-7).
"""

import os

import pandas as pd

from . import config
from .config import mean_year_name
from .db_helpers import db_connection
from .solar_geometry import zero_night_irradiance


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


def build_mean_year(db_path=None, out_path=None):
    """Construye mean-year.parquet desde los datos USABLES de la base
    (``config.USABLE_STATUSES``: valid y suspect — excluir suspect
    sesgaría a la baja el realce de nubes real; decisión del operador
    2026-07-14).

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

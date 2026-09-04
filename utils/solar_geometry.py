"""Geometría solar — helper único.

Un solo punto de cálculo de posición solar para QC, SunPath, FV y mean year:
pvlib (NREL SPA) con lat/lon/tz de utils/config.py. La geometría se calcula
al vuelo, no se almacena en la base.
"""

import numpy as np
import pandas as pd
import pvlib

from .config import latitude, longitude, gmt, altitude

# tz fija del sitio a partir del gmt de config (Etc/GMT invierte el signo)
_TZ = f"Etc/GMT{'+' if -gmt >= 0 else '-'}{abs(gmt)}"

_LOCATION = pvlib.location.Location(
    latitude=latitude, longitude=longitude, tz=_TZ, altitude=altitude
)

IRRADIANCE_COLS = ("dni", "ghi", "dhi")


def solar_position(index: pd.DatetimeIndex) -> pd.DataFrame:
    """Posición solar (pvlib, NREL SPA) para timestamps locales.

    Acepta índice naive (se asume hora local del sitio) o tz-aware.

    Returns
    -------
    pandas.DataFrame
        Indexado igual que *index*, con columnas ``elevation`` (aparente,
        grados), ``azimuth`` y ``zenith`` (aparente).
    """
    times = index.tz_localize(_TZ) if index.tz is None else index.tz_convert(_TZ)
    solpos = _LOCATION.get_solarposition(times=times, method="nrel_numpy")
    return pd.DataFrame(
        {
            "elevation": solpos["apparent_elevation"].to_numpy(),
            "azimuth": solpos["azimuth"].to_numpy(),
            "zenith": solpos["apparent_zenith"].to_numpy(),
        },
        index=index,
    )


def clearsky_ghi(index: pd.DatetimeIndex) -> pd.Series:
    """GHI de cielo claro del sitio (Ineichen, turbidez de Linke por tabla).

    Hereda la altitud del Location (a 1250 m el techo es ~10% mayor que a
    nivel del mar). Serie alineada con *index* (naive = hora local).
    """
    times = index.tz_localize(_TZ) if index.tz is None else index.tz_convert(_TZ)
    cs = _LOCATION.get_clearsky(times, model="ineichen")
    return pd.Series(cs["ghi"].to_numpy(), index=index)


def night_mask(index: pd.DatetimeIndex) -> np.ndarray:
    """True donde el sol está bajo el horizonte (elevación aparente < 0)."""
    return (solar_position(index)["elevation"] < 0).to_numpy()


def zero_night_irradiance(df: pd.DataFrame) -> pd.DataFrame:
    """Copia de *df* con irradiancia nocturna = 0 y negativos diurnos → 0.

    Transformación de CONSUMO, en memoria: la base conserva lo que el sensor
    midió. Los NaN diurnos (huecos del logger) se conservan como NaN.
    """
    df = df.copy()
    cols = [c for c in IRRADIANCE_COLS if c in df.columns]
    if not cols:
        return df
    night = night_mask(df.index)
    for col in cols:
        df.loc[night, col] = 0.0            # noche: física documentada ⇒ 0
        df[col] = df[col].clip(lower=0.0)   # offsets negativos diurnos ⇒ 0
    return df

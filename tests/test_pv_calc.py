"""Pruebas de la tabla HSP (utils/pv_calc.py) — SW-9."""

import numpy as np
import pandas as pd

from utils.i18n import t
from utils.pv_calc import hsp_calc


def _df_sintetico():
    """Dos días de irradiancias plausibles a 10 min (día: campana; noche: 0)."""
    idx = pd.date_range("2024-03-15", periods=2 * 144, freq="10min")
    horas = idx.hour + idx.minute / 60
    campana = np.clip(np.sin((horas - 6) / 12 * np.pi), 0, None)
    return pd.DataFrame({
        "ghi": 1000 * campana,
        "dni": 800 * campana,
        "dhi": 200 * campana,
    }, index=idx)


def test_hsp_tilts_sin_negativos_y_con_fila_del_usuario():
    # surface_tilt=5 → tilt-15 se recorta a 0, no aparece -10
    df_hsp = hsp_calc(_df_sintetico(), surface_tilt=5, surface_azimuth=180)
    tilts = df_hsp[t("pv.hsp.tilt_col")]
    assert (tilts >= 0).all()
    assert 5.0 in set(tilts)      # la fila que hsp_visual selecciona por valor
    assert tilts.is_unique


def test_hsp_sin_duplicados_en_extremos():
    # tilt=0: la lista cruda sería (0, 0, 0, 15, 90) → dedupe a 3 filas
    df_hsp = hsp_calc(_df_sintetico(), surface_tilt=0, surface_azimuth=180)
    tilts = df_hsp[t("pv.hsp.tilt_col")]
    assert list(tilts) == [0.0, 15.0, 90.0]


def test_hsp_conserva_decimales_de_la_latitud():
    # el tilt default es la latitud (18.85): la fila debe existir con su valor
    df_hsp = hsp_calc(_df_sintetico(), surface_tilt=18.85, surface_azimuth=180)
    assert 18.85 in set(df_hsp[t("pv.hsp.tilt_col")])

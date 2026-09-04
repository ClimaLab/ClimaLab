"""Pruebas del helper de geometría solar — línea D del PLAN.md."""

import numpy as np
import pandas as pd

from utils.solar_geometry import solar_position, night_mask, zero_night_irradiance


# Sitio: lat 18.85, lon -99.23, GMT-6 (fechas fijas, determinista)
NOON = pd.Timestamp("2024-03-15 12:00")
MIDNIGHT = pd.Timestamp("2024-03-15 00:00")
IDX = pd.DatetimeIndex([MIDNIGHT, NOON])


def test_solar_position_signos_y_rangos():
    sp = solar_position(IDX)
    assert sp.loc[MIDNIGHT, "elevation"] < 0          # sol bajo el horizonte
    assert sp.loc[NOON, "elevation"] > 45             # mediodía de marzo, trópico
    assert 0 <= sp.loc[NOON, "azimuth"] <= 360
    assert abs(sp.loc[NOON, "zenith"] + sp.loc[NOON, "elevation"] - 90) < 0.1
    assert (sp.index == IDX).all()                    # índice original intacto


def test_night_mask_coherente_con_elevacion():
    assert night_mask(IDX).tolist() == [True, False]


def test_zero_night_noche_a_cero_incluyendo_nan():
    df = pd.DataFrame({"ghi": [-3.0, 800.0], "dni": [np.nan, 650.0]}, index=IDX)
    z = zero_night_irradiance(df)
    assert z.loc[MIDNIGHT, "ghi"] == 0.0              # offset nocturno ⇒ 0
    assert z.loc[MIDNIGHT, "dni"] == 0.0              # NaN nocturno ⇒ 0 (física conocida)
    assert z.loc[NOON, "ghi"] == 800.0                # día intacto


def test_zero_night_negativos_diurnos_y_nan_diurnos():
    df = pd.DataFrame({"ghi": [0.0, -2.0], "dhi": [0.0, np.nan]}, index=IDX)
    z = zero_night_irradiance(df)
    assert z.loc[NOON, "ghi"] == 0.0                  # negativo diurno recortado
    assert np.isnan(z.loc[NOON, "dhi"])               # NaN diurno = hueco, se conserva


def test_zero_night_no_muta_ni_toca_otras_columnas():
    df = pd.DataFrame({"ghi": [-3.0, 800.0], "tdb": [18.0, 25.0]}, index=IDX)
    z = zero_night_irradiance(df)
    assert df.loc[MIDNIGHT, "ghi"] == -3.0            # el original no se muta
    assert (z["tdb"] == df["tdb"]).all()              # no-irradiancia intacta


def test_zero_night_no_descuenta_energia():
    # con offsets nocturnos negativos, la versión noche⇒0 nunca suma menos
    # energía que los datos crudos (los negativos ya no restan)
    idx = pd.date_range("2024-03-15 00:00", periods=144, freq="10min")
    rng = np.random.default_rng(42)
    ghi = pd.Series(rng.uniform(0, 900, len(idx)), index=idx)
    ghi[night_mask(idx)] = -3.0                       # noche: offset térmico
    df = pd.DataFrame({"ghi": ghi})
    assert zero_night_irradiance(df)["ghi"].sum() >= df["ghi"].sum()

"""Golden tests del confort adaptativo (SW-12, paso C0).

Los valores esperados se congelaron el 2026-07-11 corriendo la
implementación vigente (pythermalcomfort 3.3 vía el parser del __repr__)
sobre un año sintético determinista. Guardan la CIENCIA de la pestaña
"Comfort temperature": cualquier refactor posterior (ecuaciones ASHRAE 55
hardcodeadas, media móvil vectorizada) debe reproducirlos.

Tolerancia ±0.06 °C: el parser actual hereda el redondeo a 1 decimal del
__repr__ de la librería; una implementación exacta puede diferir hasta
±0.05 sin que la ciencia haya cambiado. Un cambio real (ventana, α,
fórmula, crédito de viento) se pasa de la tolerancia y truena.

Recongelados parcialmente el 2026-07-12 por dos cambios de ciencia
DELIBERADOS (ver HECHO.md, SW-12): Morillón pasó a granularidad
mensual (CiTec 2016) y el viento de la estación se corrige por capa
límite a la altura de cada modelo (1.5 m ASHRAE, 10 m UTCI).
"""

import numpy as np
import pandas as pd
import pytest

from utils.thermal_comfort import (DDH_calc, get_ASHRAE_55_temperatures,
                                   temp_neutralidad_Morillon, utci_horario)


def _anio_sintetico():
    """2015 horario + diciembre 2014 (calentamiento de la media móvil)."""
    idx = pd.date_range("2014-12-01", "2015-12-31 23:00", freq="h")
    dia = idx.dayofyear.values
    hora = idx.hour.values
    tdb = (22 + 6 * np.sin(2 * np.pi * (dia - 100) / 365)
           + 5 * np.sin(2 * np.pi * (hora - 9) / 24))
    ws = 1.5 + 0.8 * np.sin(2 * np.pi * (hora - 12) / 24)
    return pd.DataFrame({"tdb": tdb, "ws": ws}, index=idx)


# fecha: (t_rm, tmp_cmf, 80_low, 80_up, 90_low, 90_up)
# Junio recongelado el 2026-07-12: el viento de la estación (50 m) ahora
# se lleva a nivel de persona (1.5 m) con el perfil de capa límite
# (α=0.22): ws medio 1.5 m/s → 0.69 m/s → el crédito baja de +2.2 a +1.2.
GOLDEN_ASHRAE = {
    "2015-03-15": (19.0, 23.7, 20.2, 27.2, 21.2, 26.2),  # sin crédito de viento
    "2015-06-15": (27.2, 26.2, 22.7, 30.9, 23.7, 29.9),  # crédito +1.2 (bandas asimétricas)
    "2015-09-15": (24.9, 25.5, 22.0, 29.0, 23.0, 28.0),
    "2015-12-15": (16.8, 23.0, 19.5, 26.5, 20.5, 25.5),
}


def test_golden_confort_adaptativo_ashrae55():
    r = get_ASHRAE_55_temperatures(_anio_sintetico(), "tdb", "ws")
    columnas = ("t_running_mean", "tmp_cmf", "tmp_cmf_80_low",
                "tmp_cmf_80_up", "tmp_cmf_90_low", "tmp_cmf_90_up")
    for fecha, esperados in GOLDEN_ASHRAE.items():
        fila = r.loc[fecha]
        for col, esperado in zip(columnas, esperados):
            assert fila[col] == pytest.approx(esperado, abs=0.06), (fecha, col)


def test_golden_credito_de_viento_asimetrico():
    # junio: tdb diario > 25 y ws medio 1.5 m/s en la estación → 0.69 m/s
    # a nivel de persona → el crédito (+1.2 °C) sube SOLO los límites
    # superiores; marzo (tdb < 25): bandas simétricas
    r = get_ASHRAE_55_temperatures(_anio_sintetico(), "tdb", "ws")
    jun = r.loc["2015-06-15"]
    assert jun["tmp_cmf_80_up"] - jun["tmp_cmf"] == pytest.approx(4.7, abs=0.12)
    assert jun["tmp_cmf"] - jun["tmp_cmf_80_low"] == pytest.approx(3.5, abs=0.12)
    mar = r.loc["2015-03-15"]
    assert mar["tmp_cmf_80_up"] - mar["tmp_cmf"] == pytest.approx(3.5, abs=0.12)
    assert mar["tmp_cmf"] - mar["tmp_cmf_80_low"] == pytest.approx(3.5, abs=0.12)


# mes: Tn esperada. Recongelados el 2026-07-12 al corregir Morillón a
# granularidad MENSUAL (Tn = 17.6 + 0.31·Tma del mes — Ortiz Luque &
# Morillón, CiTec 2016, ec. 1). Verificados analíticamente: el término
# horario del sintético promedia 0 en días completos, así que
# Tma_mes = 22 + 6·media(sin(2π(día−100)/365)) sobre los días del mes.
GOLDEN_MORILLON_TN = {1: 22.60, 4: 24.59, 7: 26.25, 10: 24.21}


def test_golden_morillon_mensual():
    m = temp_neutralidad_Morillon(_anio_sintetico().loc["2015"], "tdb")
    assert set(m) == {(2015, mes) for mes in range(1, 13)}
    for mes, tn in GOLDEN_MORILLON_TN.items():
        assert m[2015, mes]["temp_neutralidad"] == pytest.approx(tn, abs=0.01)
    # la Tn sigue la marcha anual: es función del mes, no del año
    assert m[2015, 7]["temp_neutralidad"] > m[2015, 1]["temp_neutralidad"]
    # oscilación diaria del sintético = 10 °C exactos todo el año → 2.5
    assert all(v["amplitud_zona_confort"] == 2.5 for v in m.values())


def test_morillon_amplitud_por_oscilacion_mensual():
    # la amplitud sale de la oscilación media del MES: dos meses con
    # distinta oscilación diaria deben caer en renglones distintos de la
    # tabla de Auliciems (10 °C → 2.5; 20 °C → 4.0)
    idx = pd.date_range("2015-01-01", "2015-06-30 23:00", freq="h")
    hora = idx.hour.values
    semiamplitud = np.where(idx.month == 1, 5.0, 10.0)
    tdb = 22 + semiamplitud * np.sin(2 * np.pi * (hora - 9) / 24)
    df = pd.DataFrame({"tdb": tdb}, index=idx)
    m = temp_neutralidad_Morillon(df, "tdb")
    assert m[2015, 1]["amplitud_zona_confort"] == 2.5
    assert m[2015, 6]["amplitud_zona_confort"] == 4.0


def test_utci_vectorizado_y_horas_excluidas():
    idx = pd.date_range("2015-01-01", periods=4, freq="h")
    df = pd.DataFrame({
        "tdb": [30.0, 25.0, 30.0, 30.0],
        "ws":  [1.5, 0.3, 1.5, 1.5],
        "rh":  [50.0, 50.0, np.nan, 50.0],
    }, index=idx)
    vals, n_fuera, n_calma = utci_horario(df)
    # golden de pythermalcomfort 3.3 con el viento llevado a 10 m
    # (1.5 m/s a 50 m → 1.05 m/s): utci(30, 30, 1.05, 50) = 30.3
    assert vals[0] == pytest.approx(30.3, abs=0.05)
    assert vals[3] == pytest.approx(30.3, abs=0.05)
    # viento en calma (0.3 m/s → 0.21 a 10 m): fuera de validez → se cuenta
    assert np.isnan(vals[1]) and n_fuera == 1 and n_calma == 1
    # sin medición (rh NaN): NaN pero NO cuenta como fuera de validez
    assert np.isnan(vals[2])


def test_ddh_modelo_desconocido_falla_claro():
    with pytest.raises(ValueError, match="ASHRAE_55"):
        DDH_calc("2015-01-01", "2015-03-31", "ashrae", _anio_sintetico())

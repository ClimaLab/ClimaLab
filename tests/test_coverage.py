"""Pruebas de la cobertura temporal de la base."""

import duckdb
import numpy as np
import pandas as pd

from utils.coverage import daily_coverage, aggregate_coverage
from utils.db_helpers import READINGS_DDL


def _db(path, frames):
    con = duckdb.connect(str(path))
    con.execute(READINGS_DDL)
    con.register("tmp", pd.concat(frames))
    con.execute("INSERT INTO readings (date, variable, value, status) "
                "SELECT * FROM tmp")
    con.close()


def _frame(idx, variable, value=1.0, status="valid"):
    valores = np.full(len(idx), np.nan) if value is None else np.full(len(idx), value)
    return pd.DataFrame({"date": idx, "variable": variable,
                         "value": valores, "status": status})


def test_dia_completo_y_medio_dia(tmp_path):
    completo = pd.date_range("2024-01-01", periods=144, freq="10min")
    medio = pd.date_range("2024-01-02", periods=72, freq="10min")
    _db(tmp_path / "t.db", [_frame(completo, "tdb"), _frame(medio, "tdb")])
    m = daily_coverage(db_path=str(tmp_path / "t.db"))
    assert m.loc["2024-01-01", "tdb"] == 1.0
    assert abs(m.loc["2024-01-02", "tdb"] - 0.5) < 0.02


def test_dia_ausente_aparece_en_cero(tmp_path):
    # el caso "conjunto olvidado": un día sin NINGUNA fila entre dos con datos
    d1 = pd.date_range("2024-01-01", periods=144, freq="10min")
    d3 = pd.date_range("2024-01-03", periods=144, freq="10min")
    _db(tmp_path / "t.db", [_frame(d1, "tdb"), _frame(d3, "tdb")])
    m = daily_coverage(db_path=str(tmp_path / "t.db"))
    assert m.loc["2024-01-02", "tdb"] == 0.0


def test_resolucion_variable_se_autoinfiere(tmp_path):
    # un día a 10 min y otro a 1 min, ambos completos ⇒ ambos 100 %
    dia_10min = pd.date_range("2024-01-01", periods=144, freq="10min")
    dia_1min = pd.date_range("2024-01-02", periods=1440, freq="1min")
    _db(tmp_path / "t.db", [_frame(dia_10min, "tdb"), _frame(dia_1min, "tdb")])
    m = daily_coverage(db_path=str(tmp_path / "t.db"))
    assert m.loc["2024-01-01", "tdb"] == 1.0
    assert m.loc["2024-01-02", "tdb"] == 1.0


def test_variables_con_cobertura_distinta(tmp_path):
    dia = pd.date_range("2024-01-01", periods=144, freq="10min")
    _db(tmp_path / "t.db", [_frame(dia, "tdb"), _frame(dia[:72], "rh")])
    m = daily_coverage(db_path=str(tmp_path / "t.db"))
    assert m.loc["2024-01-01", "tdb"] == 1.0
    assert abs(m.loc["2024-01-01", "rh"] - 0.5) < 0.02


def test_sin_base_devuelve_vacio(tmp_path):
    assert daily_coverage(db_path=str(tmp_path / "no.db")).empty


# ── SW-6: métrica útil ───────────────────────────────────────────────

def test_dia_todo_null_da_cero(tmp_path):
    # el caso rain_acc de producción: el logger entrega filas, el sensor no
    # mide — contar filas lo pintaría 100% cubierto; útil debe dar 0 y el
    # día debe seguir APARECIENDO en la matriz (no desaparecer)
    dia = pd.date_range("2024-01-01", periods=144, freq="10min")
    _db(tmp_path / "t.db", [_frame(dia, "rain_acc", value=None)])
    ruta = str(tmp_path / "t.db")
    assert daily_coverage(db_path=ruta).loc["2024-01-01", "rain_acc"] == 0.0


def test_etiquetado_no_cuenta_como_util(tmp_path):
    # medio día valid + medio día bad: útil ≈ 0.5, adquisición 1.0
    dia = pd.date_range("2024-01-01", periods=144, freq="10min")
    _db(tmp_path / "t.db", [_frame(dia[:72], "tdb"),
                            _frame(dia[72:], "tdb", status="bad")])
    ruta = str(tmp_path / "t.db")
    assert abs(daily_coverage(db_path=ruta).loc["2024-01-01", "tdb"] - 0.5) < 0.02


def test_suspect_cuenta_como_util(tmp_path):
    # suspect es usable (config.USABLE_STATUSES): medio día valid + medio
    # suspect = día completo útil
    dia = pd.date_range("2024-01-01", periods=144, freq="10min")
    _db(tmp_path / "t.db", [_frame(dia[:72], "ghi"),
                            _frame(dia[72:], "ghi", status="suspect")])
    ruta = str(tmp_path / "t.db")
    assert daily_coverage(db_path=ruta).loc["2024-01-01", "ghi"] == 1.0


def test_cadencia_por_variable_no_castiga_al_mas_lento(tmp_path):
    # el caso real 2014-2020 (D13): malla de 1 min (ghi), tdb medido a
    # 10 min — NULL entre marcas. tdb está COMPLETO a su propia cadencia:
    # útil debe dar 1.0, no 0.1
    minutos = pd.date_range("2024-01-01", periods=1440, freq="1min")
    ghi = _frame(minutos, "ghi")
    tdb = pd.DataFrame({
        "date": minutos, "variable": "tdb",
        "value": np.where(minutos.minute % 10 == 0, 25.0, np.nan),
        "status": "valid",
    })
    _db(tmp_path / "t.db", [ghi, tdb])
    ruta = str(tmp_path / "t.db")
    util = daily_coverage(db_path=ruta)
    assert util.loc["2024-01-01", "ghi"] == 1.0
    assert util.loc["2024-01-01", "tdb"] == 1.0      # completo a SU cadencia


def test_perdida_real_si_baja_la_util(tmp_path):
    # sensor a 10 min que pierde la segunda mitad del día: la moda de
    # deltas sigue en 600 s → útil ≈ 0.5 (el denominador no se auto-perdona)
    minutos = pd.date_range("2024-01-01", periods=1440, freq="1min")
    mitad = np.where((minutos.minute % 10 == 0) & (minutos.hour < 12), 25.0, np.nan)
    tdb = pd.DataFrame({"date": minutos, "variable": "tdb",
                        "value": mitad, "status": "valid"})
    _db(tmp_path / "t.db", [tdb])
    util = daily_coverage(db_path=str(tmp_path / "t.db"))
    assert abs(util.loc["2024-01-01", "tdb"] - 0.5) < 0.02


def test_moda_no_se_autoperdona_con_perdida_dispersa(tmp_path):
    # sensor a 10 min que solo conserva los minutos 0, 10, 20 y 50 de cada
    # hora (4 de 6): deltas = {600, 600, 1800, 1200} repetidos → los 600
    # son pluralidad (50%) pero NO mayoría: la moda infiere 600 → útil =
    # 4/6 ≈ 0.667; la mediana daría 900 y reportaría ~100% (auto-perdón)
    minutos = pd.date_range("2024-01-01", periods=1440, freq="1min")
    presentes = minutos.minute.isin([0, 10, 20, 50])
    tdb = pd.DataFrame({"date": minutos, "variable": "tdb",
                        "value": np.where(presentes, 25.0, np.nan),
                        "status": "valid"})
    _db(tmp_path / "t.db", [tdb])
    util = daily_coverage(db_path=str(tmp_path / "t.db"))
    assert abs(util.loc["2024-01-01", "tdb"] - 4 / 6) < 0.02


def _matriz_con_hueco():
    """Matriz diaria sintética: enero completo, con el día 15 en cero."""
    dias = pd.date_range("2024-01-01", "2024-01-31", freq="D")
    m = pd.DataFrame({"tdb": 1.0, "rh": 1.0}, index=dias)
    m.loc["2024-01-15", "tdb"] = 0.0
    return m


def test_agregacion_por_minimo_no_diluye():
    m = _matriz_con_hueco()
    mensual = aggregate_coverage(m, "mes")
    # con promedio sería ~0.97 (verde); con mínimo el mes grita en rojo
    assert mensual["tdb"].iloc[0] == 0.0
    assert mensual["rh"].iloc[0] == 1.0
    semanal = aggregate_coverage(m, "semana")
    assert (semanal["tdb"] == 0.0).sum() == 1     # solo la semana del hueco

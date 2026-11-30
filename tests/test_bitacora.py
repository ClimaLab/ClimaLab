"""Pruebas de la bitácora de curación."""

import json

import duckdb
import numpy as np
import pandas as pd
import pytest

import utils.bitacora
from utils import config
from utils.bitacora import (log_event, last_ingest, read_bitacora,
                            relabel_readings, relabel_points,
                            relabel_ranges, relabel_point_sets,
                            qc_snapshot, delete_data)
from utils.db_helpers import ensure_bitacora_table, READINGS_DDL


def test_round_trip_y_orden(tmp_path):
    db = str(tmp_path / "t.db")
    log_event("ingest", archivo="a.csv", filas=10,
              fecha_inicio=pd.Timestamp("2024-01-01"),
              fecha_fin=pd.Timestamp("2024-02-01"),
              detalle={"x": 1, "anidado": {"y": 2}}, db_path=db)
    log_event("data-deletion", filas=3, detalle={"k": 4.0}, db_path=db)
    df = read_bitacora(db_path=db)
    assert len(df) == 2
    assert df.iloc[0]["event"] == "data-deletion"          # reciente primero
    assert json.loads(df.iloc[1]["detail"])["anidado"]["y"] == 2


def test_last_ingest_ignora_otros_eventos(tmp_path):
    db = str(tmp_path / "t.db")
    assert last_ingest(db_path=db) is None              # sin base: None
    log_event("ingest", archivo="a.csv", filas=10,
              fecha_fin=pd.Timestamp("2024-06-30"), db_path=db)
    log_event("data-deletion", filas=5, db_path=db)         # posterior, otro tipo
    assert last_ingest(db_path=db)["file_name"] == "a.csv"


def test_qc_snapshot_completo():
    s = qc_snapshot()
    assert set(s) == {"physical_ranges", "sentinels", "sentinel_tolerance",
                      "night_irradiance_max",
                      "qc_radiation_profile", "qc_radiation_parameters",
                      "csi_min_clearsky", "minima_max_zenith",
                      "rayleigh_min_ghi", "rayleigh_max_diffuse_ratio",
                      "rayleigh_margin"}
    assert s["physical_ranges"]["rh"] == [0, 100]
    assert s["csi_min_clearsky"] == config.csi_min_clearsky
    assert s["minima_max_zenith"] == config.minima_max_zenith
    assert s["rayleigh_min_ghi"] == config.rayleigh_min_ghi
    assert s["rayleigh_max_diffuse_ratio"] == config.rayleigh_max_diffuse_ratio
    assert s["rayleigh_margin"] == config.rayleigh_margin
    assert s["qc_radiation_profile"] == config.qc_radiation_profile
    if config.qc_radiation_profile == "off":
        assert s["qc_radiation_parameters"] is None
    else:
        assert s["qc_radiation_parameters"] == \
            config.QC_RADIATION_PROFILES[config.qc_radiation_profile]


def _db_con_lecturas(path):
    """Base temporal con dos variables en la malla de 10 min."""
    idx = pd.date_range("2024-01-01", periods=1008, freq="10min")
    rng = np.random.default_rng(1)
    frames = [pd.DataFrame({"date": idx, "variable": v,
                            "value": rng.uniform(0, 30, len(idx)),
                            "status": "valid"}) for v in ("tdb", "rh")]
    df = pd.concat(frames)
    con = duckdb.connect(str(path))
    con.execute(READINGS_DDL)
    con.register("tmp", df)
    con.execute("INSERT INTO readings (date, variable, value, status) "
                "SELECT * FROM tmp")
    con.close()


def test_delete_data_borra_registra_y_libera(tmp_path):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    conteos = delete_data(["tdb"], "2024-01-02", "2024-01-03",
                          motivo="archivo erróneo", db_path=str(db))
    con = duckdb.connect(str(db))
    # borró exactamente tdb en el rango (inclusivo al día completo de fin)
    restantes = con.execute(
        "SELECT COUNT(*) FROM readings WHERE variable='tdb' "
        "AND date >= '2024-01-02' AND date < '2024-01-04'").fetchone()[0]
    assert restantes == 0
    assert conteos["tdb"] == 288        # 2 días × 144 muestras de 10 min, ni una más
    # la medianoche del día SIGUIENTE no fue seleccionada: sobrevive (SW-4)
    assert con.execute("SELECT COUNT(*) FROM readings WHERE variable='tdb' "
                       "AND date = '2024-01-04 00:00'").fetchone()[0] == 1
    # rh intacta
    assert con.execute("SELECT COUNT(*) FROM readings WHERE variable='rh'"
                       ).fetchone()[0] == 1008
    # slots liberados: re-insertar esos timestamps entra
    con.execute("INSERT INTO readings (date, variable, value, status) VALUES "
                "('2024-01-02 12:00', 'tdb', 25.0, 'valid')")
    con.close()
    # evento con motivo
    df = read_bitacora(db_path=str(db), evento="data-deletion")
    assert json.loads(df.iloc[0]["detail"])["reason"] == "archivo erróneo"


def test_borrado_se_revierte_si_la_bitacora_falla(tmp_path, monkeypatch):
    # SW-8.2: DELETE y registro van en la MISMA transacción — si el
    # registro truena, el borrado se revierte: no hay destrucción sin
    # rastro (antes el DELETE ya estaba commiteado cuando se registraba)
    db = tmp_path / "t.db"
    _db_con_lecturas(db)

    def _bitacora_caida(*args, **kwargs):
        raise RuntimeError("bitácora caída")

    monkeypatch.setattr(utils.bitacora, "log_event", _bitacora_caida)
    with pytest.raises(RuntimeError):
        delete_data(["tdb"], "2024-01-02", "2024-01-03",
                    motivo="x", db_path=str(db))

    con = duckdb.connect(str(db), read_only=True)
    n = con.execute(
        "SELECT COUNT(*) FROM readings WHERE variable='tdb'").fetchone()[0]
    con.close()
    assert n == 1008                    # ni una fila borrada




# ── relabel_readings (F1.1 + F1.2, BUGS-from-CODEX.md) ───────────────

def _db_con_hueco(path):
    """Base con datos valid y UN hueco missing (value NULL) en tdb."""
    _db_con_lecturas(path)
    con = duckdb.connect(str(path))
    con.execute("UPDATE readings SET value=NULL, status='missing', "
                "qc_flags=256 WHERE variable='tdb' "
                "AND date='2024-01-02 12:00'")
    con.close()


def test_relabel_etiqueta_registra_y_enciende_manual_override(tmp_path):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    n = relabel_readings("tdb", "2024-01-02", "2024-01-02", "bad", "mant.",
                         db_path=str(db))
    assert n == 144                     # un día a 10 min
    con = duckdb.connect(str(db), read_only=True)
    fila = con.execute("SELECT status, qc_flags FROM readings "
                       "WHERE variable='tdb' AND date='2024-01-02 12:00'"
                       ).fetchone()
    con.close()
    assert fila[0] == "bad"
    assert fila[1] & config.QC_TESTS["manual_override"]
    df = read_bitacora(db_path=str(db), evento="manual-labeling")
    assert len(df) == 1
    assert df.iloc[0]["rows"] == n      # el evento cuenta lo ejecutado
    # F2.3: motivo y distribución previa en el detalle — una reversión
    # informada necesita saber qué ERA el dato antes
    d = json.loads(df.iloc[0]["detail"])
    assert d["reason"] == "mant."
    assert d["status_before"] == {"valid": 144}


def test_relabel_no_toca_missing(tmp_path):
    # ETQ-02: un hueco del logger es inmutable — etiquetar su rango como
    # valid NO inventa una medición, y el conteo lo excluye
    db = tmp_path / "t.db"
    _db_con_hueco(db)
    n = relabel_readings("tdb", "2024-01-02", "2024-01-02", "valid", "rev.",
                         db_path=str(db))
    assert n == 143                     # 144 del día menos el hueco
    con = duckdb.connect(str(db), read_only=True)
    hueco = con.execute("SELECT value, status FROM readings "
                        "WHERE variable='tdb' AND date='2024-01-02 12:00'"
                        ).fetchone()
    # invariante de consumo: ningún valid/suspect con value NULL
    rotos = con.execute("SELECT COUNT(*) FROM readings WHERE value IS NULL "
                        "AND status IN ('valid','suspect')").fetchone()[0]
    con.close()
    assert hueco == (None, "missing")   # intacto
    assert rotos == 0


def test_relabel_se_revierte_si_la_bitacora_falla(tmp_path, monkeypatch):
    # ETQ-01: UPDATE y registro en la MISMA transacción — si el registro
    # truena, el re-etiquetado se revierte: no hay mutación sin rastro
    db = tmp_path / "t.db"
    _db_con_lecturas(db)

    def _bitacora_caida(*args, **kwargs):
        raise RuntimeError("bitácora caída")

    monkeypatch.setattr(utils.bitacora, "log_event", _bitacora_caida)
    with pytest.raises(RuntimeError):
        relabel_readings("tdb", "2024-01-02", "2024-01-03", "bad", "x",
                         db_path=str(db))

    con = duckdb.connect(str(db), read_only=True)
    n = con.execute("SELECT COUNT(*) FROM readings "
                    "WHERE status='bad'").fetchone()[0]
    con.close()
    assert n == 0                       # ni una fila re-etiquetada


def test_relabel_target_invalido_truena(tmp_path):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    with pytest.raises(ValueError):
        relabel_readings("tdb", "2024-01-02", "2024-01-02", "missing", "x",
                         db_path=str(db))


def test_relabel_variable_desconocida_truena(tmp_path):
    # validación de servidor (F1.3): la variable debe ser canónica —
    # ningún valor de UI manipulado alcanza el UPDATE
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    with pytest.raises(ValueError):
        relabel_readings("no_existe", "2024-01-02", "2024-01-02", "bad", "x",
                         db_path=str(db))


def test_relabel_sin_motivo_truena(tmp_path):
    # F2.3: el motivo es obligatorio — paridad con el borrado
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    for vacio in ("", "   ", None):
        with pytest.raises(ValueError):
            relabel_readings("tdb", "2024-01-02", "2024-01-02", "bad",
                             vacio, db_path=str(db))


# ── relabel_points (selección box/lasso de la vista previa) ───────────

def test_relabel_points_solo_toca_los_puntos_elegidos(tmp_path):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    # un tramo de 3 lecturas consecutivas + un punto aislado
    puntos = ["2024-01-02 12:00", "2024-01-02 12:10", "2024-01-02 12:20",
              "2024-01-03 08:00"]
    n = relabel_points("tdb", puntos, "bad", "pico de sensor",
                       db_path=str(db))
    assert n == 4
    con = duckdb.connect(str(db), read_only=True)
    malas = con.execute("SELECT date, variable, qc_flags FROM readings "
                        "WHERE status='bad' ORDER BY date").fetchall()
    con.close()
    # ni un vecino ni la otra variable (rh comparte timestamps)
    assert [str(f[0]) for f in malas] == [
        "2024-01-02 12:00:00", "2024-01-02 12:10:00", "2024-01-02 12:20:00",
        "2024-01-03 08:00:00"]
    assert {f[1] for f in malas} == {"tdb"}
    assert all(f[2] & config.QC_TESTS["manual_override"] for f in malas)

    df = read_bitacora(db_path=str(db), evento="manual-labeling")
    assert len(df) == 1
    assert df.iloc[0]["rows"] == 4
    assert str(df.iloc[0]["start_date"]) == "2024-01-02 12:00:00"
    assert str(df.iloc[0]["end_date"]) == "2024-01-03 08:00:00"
    d = json.loads(df.iloc[0]["detail"])
    assert d["reason"] == "pico de sensor"
    assert d["status_before"] == {"valid": 4}
    assert d["selection"] == "points"
    # la selección exacta es reconstruible: tramos consecutivos
    assert d["segments"] == [
        ["2024-01-02 12:00:00", "2024-01-02 12:20:00"],
        ["2024-01-03 08:00:00", "2024-01-03 08:00:00"]]


def test_relabel_points_no_toca_missing_ni_parte_el_tramo(tmp_path):
    # ETQ-02: el hueco de las 12:00 es inmutable aunque venga en la
    # selección; el tramo que lo rodea se registra como uno solo
    db = tmp_path / "t.db"
    _db_con_hueco(db)
    puntos = ["2024-01-02 11:50", "2024-01-02 12:00", "2024-01-02 12:10"]
    n = relabel_points("tdb", puntos, "suspect", "rev.", db_path=str(db))
    assert n == 2
    con = duckdb.connect(str(db), read_only=True)
    hueco = con.execute("SELECT value, status FROM readings "
                        "WHERE variable='tdb' AND date='2024-01-02 12:00'"
                        ).fetchone()
    con.close()
    assert hueco == (None, "missing")
    d = json.loads(read_bitacora(db_path=str(db),
                                 evento="manual-labeling").iloc[0]["detail"])
    assert d["segments"] == [["2024-01-02 11:50:00", "2024-01-02 12:10:00"]]


def test_relabel_points_ignora_duplicados_y_puntos_inexistentes(tmp_path):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    puntos = ["2024-01-02 12:00", "2024-01-02 12:00",   # repetido
              "2024-01-02 12:05"]                       # fuera de la malla
    n = relabel_points("tdb", puntos, "bad", "x", db_path=str(db))
    assert n == 1


def test_relabel_points_se_revierte_si_la_bitacora_falla(tmp_path,
                                                         monkeypatch):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)

    def _bitacora_caida(*args, **kwargs):
        raise RuntimeError("bitácora caída")

    monkeypatch.setattr(utils.bitacora, "log_event", _bitacora_caida)
    with pytest.raises(RuntimeError):
        relabel_points("tdb", ["2024-01-02 12:00"], "bad", "x",
                       db_path=str(db))
    con = duckdb.connect(str(db), read_only=True)
    n = con.execute("SELECT COUNT(*) FROM readings "
                    "WHERE status='bad'").fetchone()[0]
    con.close()
    assert n == 0


def test_relabel_points_valida_entradas(tmp_path):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    p = ["2024-01-02 12:00"]
    with pytest.raises(ValueError):
        relabel_points("tdb", p, "missing", "x", db_path=str(db))
    with pytest.raises(ValueError):
        relabel_points("no_existe", p, "bad", "x", db_path=str(db))
    with pytest.raises(ValueError):
        relabel_points("tdb", p, "bad", "  ", db_path=str(db))
    with pytest.raises(ValueError):
        relabel_points("tdb", [], "bad", "x", db_path=str(db))
    assert read_bitacora(db_path=str(db)).empty   # nada quedó registrado


# ── varias variables a la vez: un evento por variable, todo o nada ────

def test_relabel_ranges_varias_variables(tmp_path):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    conteos = relabel_ranges(["tdb", "rh"], "2024-01-02", "2024-01-02",
                             "bad", "mant.", db_path=str(db))
    assert conteos == {"tdb": 144, "rh": 144}
    df = read_bitacora(db_path=str(db), evento="manual-labeling")
    assert len(df) == 2                 # un evento por variable
    assert {json.loads(d)["variable"] for d in df["detail"]} == {"tdb", "rh"}
    assert set(df["rows"]) == {144}


def test_relabel_point_sets_cada_variable_con_sus_puntos(tmp_path):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    conteos = relabel_point_sets(
        {"tdb": ["2024-01-02 12:00", "2024-01-02 12:10"],
         "rh": ["2024-01-03 08:00"]},
        "suspect", "rev.", db_path=str(db))
    assert conteos == {"tdb": 2, "rh": 1}
    con = duckdb.connect(str(db), read_only=True)
    filas = con.execute("SELECT variable, date FROM readings "
                        "WHERE status='suspect' ORDER BY 1, 2").fetchall()
    con.close()
    assert [(v, str(f)) for v, f in filas] == [
        ("rh", "2024-01-03 08:00:00"),
        ("tdb", "2024-01-02 12:00:00"), ("tdb", "2024-01-02 12:10:00")]
    df = read_bitacora(db_path=str(db), evento="manual-labeling")
    detalles = {json.loads(d)["variable"]: json.loads(d) for d in df["detail"]}
    assert detalles["tdb"]["segments"] == [
        ["2024-01-02 12:00:00", "2024-01-02 12:10:00"]]
    assert detalles["rh"]["segments"] == [
        ["2024-01-03 08:00:00", "2024-01-03 08:00:00"]]


def test_relabel_varias_variables_es_todo_o_nada(tmp_path, monkeypatch):
    # la bitácora falla en la SEGUNDA variable: la primera también se
    # revierte — no queda un etiquetado a medias
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    real = utils.bitacora.log_event
    llamadas = []

    def _falla_en_la_segunda(*args, **kwargs):
        llamadas.append(1)
        if len(llamadas) == 2:
            raise RuntimeError("bitácora caída")
        return real(*args, **kwargs)

    monkeypatch.setattr(utils.bitacora, "log_event", _falla_en_la_segunda)
    with pytest.raises(RuntimeError):
        relabel_ranges(["tdb", "rh"], "2024-01-02", "2024-01-02", "bad",
                       "x", db_path=str(db))
    llamadas.clear()
    with pytest.raises(RuntimeError):
        relabel_point_sets({"tdb": ["2024-01-02 12:00"],
                            "rh": ["2024-01-02 12:00"]}, "bad", "x",
                           db_path=str(db))
    con = duckdb.connect(str(db), read_only=True)
    n = con.execute("SELECT COUNT(*) FROM readings "
                    "WHERE status='bad'").fetchone()[0]
    con.close()
    assert n == 0
    assert read_bitacora(db_path=str(db)).empty


def test_relabel_varias_variables_valida_entradas(tmp_path):
    db = tmp_path / "t.db"
    _db_con_lecturas(db)
    with pytest.raises(ValueError):
        relabel_ranges([], "2024-01-02", "2024-01-02", "bad", "x",
                       db_path=str(db))
    with pytest.raises(ValueError):
        relabel_ranges(["tdb", "no_existe"], "2024-01-02", "2024-01-02",
                       "bad", "x", db_path=str(db))
    with pytest.raises(ValueError):
        relabel_point_sets({}, "bad", "x", db_path=str(db))
    with pytest.raises(ValueError):
        relabel_point_sets({"tdb": ["2024-01-02 12:00"], "rh": []},
                           "bad", "x", db_path=str(db))
    assert read_bitacora(db_path=str(db)).empty


def test_filtro_y_ensure_idempotente(tmp_path):
    db = str(tmp_path / "t.db")
    ensure_bitacora_table(db)
    ensure_bitacora_table(db)                            # dos veces: sin error
    log_event("ingest", filas=1, db_path=db)
    log_event("data-deletion", filas=1, db_path=db)
    assert len(read_bitacora(db_path=db, evento="ingest")) == 1
    assert len(read_bitacora(db_path=db)) == 2

"""Pruebas del acceso único a la base (utils/db.py)."""

import duckdb
import numpy as np
import pandas as pd
import pytest

from utils.db import (db_connection, query_valid, date_range,
                      query_with_status, years_coverage)
from utils.db_helpers import READINGS_DDL


NOON = pd.Timestamp("2024-03-15 12:00")      # sol arriba (lat 18.85, GMT-6)
MIDNIGHT = pd.Timestamp("2024-03-15 00:00")  # sol abajo


def _db(path):
    filas = [
        (MIDNIGHT, "ghi", -3.0, "valid"),        # offset nocturno, valid
        (NOON, "ghi", 800.0, "valid"),
        (NOON, "tdb", 25.0, "valid"),
        (NOON, "ws", 2.0, "valid"),
        (NOON, "dhi", 100.0, "suspect"),          # usable: SÍ se consume
        (NOON, "rh", 150.0, "bad"),               # etiquetada: fuera de consumo
        (pd.Timestamp("2024-03-16 00:00"), "tdb", 24.0, "valid"),  # medianoche siguiente (SW-4)
        (pd.Timestamp("2024-03-20 12:00"), "tdb", 26.0, "valid"),
    ]
    df = pd.DataFrame(filas, columns=["date", "variable", "value", "status"])
    con = duckdb.connect(str(path))
    con.execute(READINGS_DDL)
    con.register("tmp", df)
    con.execute("INSERT INTO readings (date, variable, value, status) "
                "SELECT * FROM tmp")
    con.close()


def test_query_valid_excluye_etiquetados(tmp_path):
    _db(tmp_path / "t.db")
    df = query_valid(db_path=str(tmp_path / "t.db"))
    assert "rh" not in df.columns            # la bad no aparece
    assert df.loc[NOON, "tdb"] == 25.0


def test_query_valid_sirve_suspect(tmp_path):
    # decisión del operador (2026-07-14): el consumo sirve
    # config.USABLE_STATUSES = valid + suspect
    _db(tmp_path / "t.db")
    df = query_valid(db_path=str(tmp_path / "t.db"))
    assert df.loc[NOON, "dhi"] == 100.0      # la suspect SÍ aparece


def test_query_valid_solo_variables_pedidas(tmp_path):
    _db(tmp_path / "t.db")
    df = query_valid(variables=["ws"], db_path=str(tmp_path / "t.db"))
    assert list(df.columns) == ["ws"]


def test_query_valid_respeta_rango(tmp_path):
    _db(tmp_path / "t.db")
    df = query_valid(fechas=("2024-03-15", "2024-03-15"),
                     db_path=str(tmp_path / "t.db"))
    assert NOON in df.index                  # el fin es inclusivo al día
    assert pd.Timestamp("2024-03-20 12:00") not in df.index


def test_rango_excluye_medianoche_del_dia_siguiente(tmp_path):
    # SW-4: fin inclusivo al día completo = hasta 23:59:59.999; las 00:00
    # del día posterior no fueron seleccionadas y quedan fuera
    _db(tmp_path / "t.db")
    df = query_valid(fechas=("2024-03-15", "2024-03-15"),
                     db_path=str(tmp_path / "t.db"))
    assert NOON in df.index
    assert pd.Timestamp("2024-03-16 00:00") not in df.index
    dfa = query_with_status(fechas=("2024-03-15", "2024-03-15"),
                            db_path=str(tmp_path / "t.db"))
    assert pd.Timestamp("2024-03-16 00:00") not in set(dfa.date)


def test_query_valid_night_zero(tmp_path):
    _db(tmp_path / "t.db")
    con_cero = query_valid(db_path=str(tmp_path / "t.db"))
    assert con_cero.loc[MIDNIGHT, "ghi"] == 0.0          # noche ⇒ 0
    crudo = query_valid(night_zero=False, db_path=str(tmp_path / "t.db"))
    assert crudo.loc[MIDNIGHT, "ghi"] == -3.0            # lo medido


def test_date_range(tmp_path):
    assert date_range(db_path=str(tmp_path / "no.db")) is None
    _db(tmp_path / "t.db")
    lo, hi = date_range(db_path=str(tmp_path / "t.db"))
    assert lo == MIDNIGHT
    assert hi == pd.Timestamp("2024-03-20 12:00")


def test_query_with_status_es_auditoria(tmp_path):
    _db(tmp_path / "t.db")
    df = query_with_status(db_path=str(tmp_path / "t.db"))
    assert "bad" in set(df["status"])           # todas las etiquetas
    ghi_noche = df[(df.variable == "ghi") & (df.date == MIDNIGHT)]
    assert ghi_noche["value"].iloc[0] == -3.0            # crudo, sin noche⇒0


def test_lecturas_seguras_sin_base(tmp_path):
    assert query_valid(db_path=str(tmp_path / "no.db")).empty
    assert query_with_status(db_path=str(tmp_path / "no.db")).empty
    assert years_coverage(db_path=str(tmp_path / "no.db")) == {}


def test_years_coverage_usa_metrica_util(tmp_path):
    # SW-6: filas NULL con status valid NO cuentan como cobertura (antes:
    # un año entero de tdb nulo aparecía cubierto y sin ⚠ en confort)
    dia_null = pd.date_range("2023-06-01", periods=144, freq="10min")
    dia_util = pd.date_range("2024-06-01", periods=144, freq="10min")
    df = pd.concat([
        pd.DataFrame({"date": dia_null, "variable": "tdb",
                      "value": np.nan, "status": "valid"}),
        pd.DataFrame({"date": dia_util, "variable": "tdb",
                      "value": 25.0, "status": "valid"}),
    ])
    con = duckdb.connect(str(tmp_path / "t.db"))
    con.execute(READINGS_DDL)
    con.register("tmp", df)
    con.execute("INSERT INTO readings (date, variable, value, status) "
                "SELECT * FROM tmp")
    con.close()

    cob = years_coverage("tdb", db_path=str(tmp_path / "t.db"))
    assert cob[2023] == 0.0                  # puro NULL: nada útil
    assert 0.0 < cob[2024] < 0.01            # 1 día útil de 366


def test_db_connection_cierra_aunque_el_sql_truene(tmp_path):
    # SW-13: sin el finally, una excepción a media query fugaba la
    # conexión (y una de escritura fugada bloquea la base entera)
    _db(tmp_path / "t.db")
    with pytest.raises(duckdb.Error):
        with db_connection(str(tmp_path / "t.db")) as con:
            con.execute("SELECT * FROM tabla_inexistente")
    # si la conexión anterior quedó viva, esta reconexión de escritura
    # fallaría por configuración distinta sobre el mismo archivo
    with db_connection(str(tmp_path / "t.db"), read_only=False) as con:
        assert con.execute("SELECT 1").fetchone() == (1,)


def test_base_sin_tabla_es_estado_fresco(tmp_path):
    # base creada (p. ej. solo con bitácora) pero sin readings todavía:
    # vacío en silencio, igual que sin base
    duckdb.connect(str(tmp_path / "t.db")).close()
    assert query_valid(db_path=str(tmp_path / "t.db")).empty
    assert query_with_status(db_path=str(tmp_path / "t.db")).empty
    assert date_range(db_path=str(tmp_path / "t.db")) is None


def test_base_corrupta_deja_rastro(tmp_path, caplog):
    # SW-13: una base ilegible ya NO se ve igual que una base vacía —
    # devuelve vacío (la UI sigue viva) pero queda el error logueado
    mala = tmp_path / "t.db"
    mala.write_text("esto no es una base duckdb" * 100)
    with caplog.at_level("ERROR", logger="utils.db"):
        assert query_valid(db_path=str(mala)).empty
        assert date_range(db_path=str(mala)) is None
        assert query_with_status(db_path=str(mala)).empty
    assert len(caplog.records) == 3
    assert "query_valid" in caplog.records[0].message


def test_explorer_importa_sin_base(tmp_path):
    # la prueba reina de la línea I: el explorer arranca sin base
    # (antes: 6 readings a import-time, con SELECT * incluidos, tronaban)
    import subprocess, sys, os
    env = dict(os.environ, CLIMALAB_DB_DIR=str(tmp_path))  # dir vacío, sin .db
    r = subprocess.run(
        [sys.executable, "-c", "import app_explorer"],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 0, r.stderr
    # SW-13: el Explorer es solo lector — no crea la base ni escribe
    assert not (tmp_path / "ClimaLab.db").exists()


def test_admin_crea_bitacora_al_arrancar(tmp_path):
    # SW-13: el DDL corre UNA vez al arrancar el proceso Admin (no por
    # sesión); sin migraciones — el DDL siempre crea el esquema final
    import subprocess, sys, os
    env = dict(os.environ, CLIMALAB_DB_DIR=str(tmp_path))
    r = subprocess.run(
        [sys.executable, "-c", "import app_admin"],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 0, r.stderr
    with db_connection(str(tmp_path / "ClimaLab.db")) as con:
        tablas = {fila[0] for fila in con.execute("SHOW TABLES").fetchall()}
    assert "audit_log" in tablas

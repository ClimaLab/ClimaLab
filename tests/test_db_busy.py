"""Espera de ``db_connection`` cuando el archivo de la base está en uso.

DuckDB embebido admite un proceso que escribe o varios que leen. La
conexión que llega mientras la otra aplicación tiene el archivo se
rechaza; ``db_connection`` la reintenta hasta ``timeout`` segundos.
"""

import subprocess
import sys
import threading
import time

import duckdb
import pandas as pd
import pytest

from utils import db_helpers
from utils.db import db_connection, query_valid
from utils.db_helpers import READINGS_DDL

# el "Admin": otro proceso que toma el archivo en escritura y lo suelta
ESCRITOR = """
import sys, time, duckdb
con = duckdb.connect(sys.argv[1], read_only=False)
open(sys.argv[2], "w").close()          # señal: ya tengo el archivo
time.sleep(float(sys.argv[3]))
con.close()
"""


@pytest.fixture
def db(tmp_path):
    path = str(tmp_path / "t.db")
    df = pd.DataFrame([(pd.Timestamp("2024-03-15 12:00"), "tdb", 25.0, "valid")],
                      columns=["date", "variable", "value", "status"])
    con = duckdb.connect(path)
    con.execute(READINGS_DDL)
    con.register("tmp", df)
    con.execute("INSERT INTO readings (date, variable, value, status) "
                "SELECT * FROM tmp")
    con.close()
    return path


def _escritor_en_otro_proceso(db, tmp_path, segundos):
    listo = tmp_path / "listo"
    proc = subprocess.Popen(
        [sys.executable, "-c", ESCRITOR, db, str(listo), str(segundos)])
    while not listo.exists():
        time.sleep(0.01)
    return proc


def _filas(con):
    return con.execute("SELECT COUNT(*) FROM readings").fetchone()[0]


def test_lectura_espera_al_escritor_de_otro_proceso(db, tmp_path):
    proc = _escritor_en_otro_proceso(db, tmp_path, 1.0)
    t0 = time.monotonic()
    with db_connection(db, timeout=10) as con:
        assert _filas(con) == 1
    assert time.monotonic() - t0 > 0.5      # esperó: no falló ni devolvió vacío
    proc.wait()


def test_query_valid_espera_en_vez_de_devolver_vacio(db, tmp_path):
    # el caso del Explorer: una consulta que coincide con una ingesta
    proc = _escritor_en_otro_proceso(db, tmp_path, 1.0)
    df = query_valid(db_path=db)
    assert not df.empty and df["tdb"].iloc[0] == 25.0
    proc.wait()


def test_lectura_falla_al_agotarse_la_espera(db, tmp_path):
    proc = _escritor_en_otro_proceso(db, tmp_path, 1.2)
    with pytest.raises(duckdb.IOException):
        with db_connection(db, timeout=0.3):
            pass
    proc.wait()


def test_escritura_espera_al_escritor_de_otro_proceso(db, tmp_path):
    proc = _escritor_en_otro_proceso(db, tmp_path, 1.0)
    t0 = time.monotonic()
    with db_connection(db, read_only=False, timeout=10) as con:
        con.execute("INSERT INTO readings (date, variable, value, status) "
                    "VALUES ('2024-03-15 12:10', 'tdb', 26.0, 'valid')")
    assert time.monotonic() - t0 > 0.5
    proc.wait()
    with db_connection(db) as con:
        assert _filas(con) == 2


def test_escritura_espera_a_una_lectura_del_mismo_proceso(db):
    # el caso del Admin: el año promedio se regenera en un hilo (lectura)
    # mientras otra sesión pide escribir
    def lectura_lenta():
        with db_connection(db) as con:
            _filas(con)
            time.sleep(0.6)

    hilo = threading.Thread(target=lectura_lenta)
    hilo.start()
    time.sleep(0.2)                         # la lectura ya tiene el archivo
    with db_connection(db, read_only=False, timeout=10) as con:
        con.execute("INSERT INTO readings (date, variable, value, status) "
                    "VALUES ('2024-03-15 12:10', 'tdb', 26.0, 'valid')")
    hilo.join()
    with db_connection(db) as con:
        assert _filas(con) == 2


# lo que DuckDB dice en Windows cuando el sistema no le informa qué
# proceso tiene el archivo (visto en la prueba de portabilidad, corrida
# 46810051957): falta «File is already open in», y la segunda mitad es
# el mensaje de Windows, que cambia con el idioma del sistema
SIN_PROCESO = ('IO Error: Cannot open file "t.db": The process cannot access '
               'the file because it is being used by another process.')


def test_que_errores_se_reintentan(db, tmp_path, monkeypatch):
    # sin archivo no hay nada que esperar
    t0 = time.monotonic()
    with pytest.raises(duckdb.Error):
        with db_connection(str(tmp_path / "no-existe.db"), timeout=10):
            pass
    assert time.monotonic() - t0 < 1.0

    # Windows, sin nombre de proceso: es una espera si el archivo existe
    ocupado = duckdb.IOException(SIN_PROCESO)
    monkeypatch.setattr(db_helpers, "_WINDOWS", True)
    assert db_helpers._db_busy(ocupado, db)
    assert not db_helpers._db_busy(ocupado, str(tmp_path / "no-existe.db"))

    # y la conexión se reintenta hasta que el archivo se libera
    conectar, intentos = duckdb.connect, []

    def ocupado_dos_veces(*args, **kwargs):
        intentos.append(1)
        if len(intentos) <= 2:
            raise duckdb.IOException(SIN_PROCESO)
        return conectar(*args, **kwargs)

    monkeypatch.setattr(duckdb, "connect", ocupado_dos_veces)
    with db_connection(db, timeout=10) as con:
        assert _filas(con) == 1
    assert len(intentos) == 3

    # fuera de Windows ese texto no es una espera: allá el archivo en uso
    # se reporta como «Could not set lock»
    monkeypatch.setattr(db_helpers, "_WINDOWS", False)
    assert not db_helpers._db_busy(ocupado, db)

"""Pruebas del clasificador de lotes de ingesta (F2.1, BUGS-from-CODEX.md).

Con ON CONFLICT DO NOTHING el total de "omitidas" mezclaba situaciones
opuestas: aquí se verifica que new / identical / conflict se distinguen,
que labels y rango describen SOLO lo insertado, y la semántica NULL-safe.
"""

import duckdb
import pandas as pd

from utils.db_helpers import READINGS_DDL, classify_ingest_batch

COLS = ["date", "variable", "value", "status"]


def _con_base(filas):
    con = duckdb.connect(":memory:")
    con.execute(READINGS_DDL)
    if filas:
        df = pd.DataFrame(filas, columns=COLS)
        con.register("tmp", df)
        con.execute("INSERT INTO readings (date, variable, value, status) "
                    "SELECT * FROM tmp")
    return con


def _lote(filas):
    # mismo formato que df_load real: date como texto a minuto + qc_flags
    df = pd.DataFrame(filas, columns=COLS)
    df["value"] = df["value"].astype(float)
    df["qc_flags"] = 0
    return df


BASE = [
    ("2024-01-01 10:00", "ghi", 100.0, "valid"),
    ("2024-01-01 10:10", "ghi", 200.0, "valid"),
    ("2024-01-01 10:20", "ghi", 300.0, "suspect"),
]


def test_clasifica_los_cuatro_casos():
    con = _con_base(BASE)
    lote = _lote([
        ("2024-01-01 10:30", "ghi", 400.0, "valid"),    # new
        ("2024-01-01 10:00", "ghi", 100.0, "valid"),    # identical
        ("2024-01-01 10:10", "ghi", 250.0, "valid"),    # conflict: value
        ("2024-01-01 10:20", "ghi", 300.0, "valid"),    # conflict: status
    ])
    c = classify_ingest_batch(con, lote)
    con.close()
    assert c["rows_by_variable"] == {"ghi": 1}          # solo la nueva
    assert c["labels"] == {"valid": 1}                  # solo lo insertado
    assert c["conflicts_by_variable"] == {"ghi": 2}     # valor + status
    # el rango del evento es el de lo insertado, no el del lote
    assert c["date_min"] == c["date_max"] == pd.Timestamp("2024-01-01 10:30")


def test_lote_identico_todo_en_cero():
    # la re-ingesta idempotente normal reporta silencio, no ruido
    con = _con_base(BASE)
    c = classify_ingest_batch(con, _lote(BASE))
    con.close()
    assert c["rows_by_variable"] == {}
    assert c["labels"] == {}
    assert c["conflicts_by_variable"] == {}
    assert c["date_min"] is None and c["date_max"] is None


def test_archivo_corregido_se_detecta():
    # ING-01: el escenario que motivó todo — un archivo con valores
    # corregidos se descartaba en silencio; ahora el conflicto es visible
    con = _con_base(BASE)
    corregido = [(d, v, val * 1.05, s) for d, v, val, s in BASE]
    c = classify_ingest_batch(con, _lote(corregido))
    con.close()
    assert c["rows_by_variable"] == {}                  # nada entra (política)
    assert c["conflicts_by_variable"] == {"ghi": 3}     # pero se VE


def test_null_safe():
    # IS DISTINCT FROM: NULL vs NULL es idéntico; NULL vs número, conflicto
    base = [("2024-01-01 10:00", "rh", None, "missing")]
    con = _con_base(base)
    igual = classify_ingest_batch(con, _lote(base))
    distinto = classify_ingest_batch(
        con, _lote([("2024-01-01 10:00", "rh", 50.0, "valid")]))
    con.close()
    assert igual["conflicts_by_variable"] == {}
    assert distinto["conflicts_by_variable"] == {"rh": 1}

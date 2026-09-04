"""Prueba end-to-end del flujo de datos (SW-7): logger CSV → carga
tolerante → QC etiquetado → DuckDB → bitácora → mean-year.parquet,
vía scripts/build_demo_db.py (el mismo camino que corre el CI)."""

import duckdb

from scripts.build_demo_db import main
from utils.mean_year import load_mean_year


def test_construye_base_demo_completa(tmp_path):
    db = tmp_path / "demo.db"
    parquet = tmp_path / "mean-year.parquet"

    resumen = main(db_path=str(db), out_path=str(parquet))

    assert resumen["insertadas"] > 0
    con = duckdb.connect(str(db), read_only=True)
    filas = con.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
    eventos = [r[0] for r in con.execute("SELECT event FROM audit_log").fetchall()]
    con.close()
    assert filas == resumen["insertadas"]
    assert "ingest" in eventos
    assert parquet.exists()


def test_es_idempotente(tmp_path):
    db = tmp_path / "demo.db"
    parquet = tmp_path / "mean-year.parquet"

    primera = main(db_path=str(db), out_path=str(parquet))
    segunda = main(db_path=str(db), out_path=str(parquet))

    # ON CONFLICT DO NOTHING: la segunda corrida no duplica nada
    assert segunda["insertadas"] == 0
    assert segunda["omitidas"] == primera["insertadas"] + primera["omitidas"]

    # F2.1: la re-ingesta idempotente registra silencio, no ruido — su
    # evento trae labels/conteos vacíos y CERO conflictos de valor
    import json
    con = duckdb.connect(str(db), read_only=True)
    dets = [json.loads(r[0]) for r in con.execute(
        "SELECT detail FROM audit_log WHERE event='ingest'").fetchall()]
    con.close()
    assert len(dets) == 2
    assert any(d["rows_by_variable"] == {} and d["labels"] == {}
               and d["conflicts_by_variable"] == {} for d in dets)
    assert any(d["rows_by_variable"] != {} for d in dets)

    # F2.3: identidad fuerte del archivo — mismo contenido, el hash lo
    # dice: la primera corrida sin precedente, la segunda lo referencia
    import hashlib
    from scripts.build_demo_db import DEMO_CSV
    with open(DEMO_CSV, "rb") as fh:
        esperado = hashlib.sha256(fh.read()).hexdigest()
    assert all(d["sha256"] == esperado for d in dets)
    assert any(d["previous_ingest"] is None for d in dets)
    assert any(d["previous_ingest"] is not None
               and d["previous_ingest"]["file_name"] == DEMO_CSV.name
               for d in dets)

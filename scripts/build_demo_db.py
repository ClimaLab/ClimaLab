"""Construye una base demo SIN UI: el mismo flujo de la ingesta del Admin
(carga tolerante → QC etiquetado → DuckDB → bitácora → mean-year.parquet).

Uso (desde la raíz del repo):

    export CLIMALAB_DB_DIR="$PWD/.demo-db"
    uv run python scripts/build_demo_db.py [ruta.csv]

`ruta.csv` default: data/Esolmet_CR6_IP_TableWEB_10min.csv (demo incluida).
Idempotente: re-correrlo no duplica filas (ON CONFLICT DO NOTHING).
Lo usa también el CI como ejemplo end-to-end (SW-7).
"""

import hashlib
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import duckdb

from utils import config
from utils.bitacora import log_event, qc_snapshot
from utils.data_importing import load_csv
from utils.db_helpers import READINGS_DDL, BITACORA_DDL, classify_ingest_batch
from utils.mean_year import build_mean_year
from utils.qc import apply_qc

DEMO_CSV = REPO / "data" / "Esolmet_CR6_IP_TableWEB_10min.csv"


def main(csv_path=None, db_path=None, out_path=None):
    """Ingesta `csv_path` y regenera el año promedio. Regresa un resumen."""
    csv_path = str(csv_path or DEMO_CSV)
    db_path = db_path or config.db_name

    df, report = load_csv(csv_path)
    long_df = apply_qc(df)
    # las fechas ya vienen a la rejilla de minuto desde la frontera de
    # importación (F2.2). Rango del ARCHIVO: fallback si no inserta nada
    fecha_ini_archivo = long_df["date"].min()
    fecha_fin_archivo = long_df["date"].max()

    # F2.3: identidad fuerte del archivo
    with open(csv_path, "rb") as fh:
        sha256 = hashlib.sha256(fh.read()).hexdigest()

    con = duckdb.connect(db_path)
    con.execute(READINGS_DDL)
    con.execute("BEGIN TRANSACTION;")
    # F2.3: ¿este contenido ya se ingirió antes (con cualquier nombre)?
    con.execute(BITACORA_DDL)   # idempotente (base fresca)
    previo = con.execute(
        "SELECT timestamp, file_name FROM audit_log "
        "WHERE event = 'ingest' AND json_extract_string(detail, '$.sha256') = ? "
        "ORDER BY timestamp DESC LIMIT 1", [sha256],
    ).fetchone()
    antes = con.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
    # clasificación del lote ANTES de insertar (F2.1): labels y rango
    # describen lo INSERTADO; los conflictos de valor se reportan
    clasif = classify_ingest_batch(con, long_df)
    chunk = 10000
    for i in range(0, len(long_df), chunk):
        con.register("tmp", long_df.iloc[i:i + chunk])
        con.execute(
            "INSERT INTO readings (date, variable, value, status, qc_flags) "
            "SELECT * FROM tmp ON CONFLICT DO NOTHING;"
        )
    despues = con.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
    insertadas = int(despues - antes)
    omitidas = int(len(long_df) - insertadas)
    etiquetas = clasif["labels"]
    fecha_inicio = clasif["date_min"] or fecha_ini_archivo
    fecha_fin = clasif["date_max"] or fecha_fin_archivo

    # bitácora en la MISMA transacción que la ingesta (misma garantía que
    # la app Admin — antes se escribía tras el COMMIT y el "mismo camino"
    # del encabezado no era exacto; F1.2/ARC-01 de BUGS-from-CODEX.md)
    log_event(
        "ingest",
        archivo=Path(csv_path).name,
        filas=insertadas,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        detalle={
            "size_bytes": os.path.getsize(csv_path),
            "sha256": sha256,
            "previous_ingest": (
                {"timestamp": str(previo[0]), "file_name": previo[1]}
                if previo else None),
            "rows_skipped": omitidas,
            "rows_by_variable": clasif["rows_by_variable"],
            "conflicts_by_variable": clasif["conflicts_by_variable"],
            "load_report": report,
            "labels": etiquetas,
            "qc_parameters": qc_snapshot(),
        },
        con=con,
    )
    con.execute("COMMIT;")
    con.close()
    parquet = build_mean_year(db_path=db_path, out_path=out_path)

    print(f"filas insertadas : {insertadas:,}")
    print(f"filas omitidas   : {omitidas:,} (ya existían)")
    print(f"etiquetas QC     : {etiquetas}")
    print(f"rango de datos   : {fecha_inicio} → {fecha_fin}")
    print(f"base             : {db_path}")
    print(f"año promedio     : {parquet}")
    return {
        "insertadas": insertadas,
        "omitidas": omitidas,
        "labels": etiquetas,
        "rango": (str(fecha_inicio), str(fecha_fin)),
        "db": db_path,
        "parquet": str(parquet),
    }


if __name__ == "__main__":
    if "CLIMALAB_DB_DIR" not in os.environ:
        sys.exit(
            "Define CLIMALAB_DB_DIR primero (p. ej. export "
            'CLIMALAB_DB_DIR="$PWD/.demo-db") — sin ella este script '
            "escribiría en la base de PRODUCCIÓN (../database)."
        )
    # El resumen lleva caracteres fuera de ASCII («→», acentos). En
    # Windows, con la salida redirigida a un archivo o a un pipe, Python
    # la codifica en la página de códigos del sistema (cp1252) y «→» no
    # existe ahí: el script terminaba con UnicodeEncodeError después de
    # haber construido la base.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main(sys.argv[1] if len(sys.argv) > 1 else None)

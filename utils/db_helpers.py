"""Conexión y DDL de bajo nivel para la base de ClimaLab.

Sin migraciones de esquema (política 2026-07-13, ver PLAN-4-PUBLISH.md
SW-13): pre-v1.0 la base se RECONSTRUYE desde los archivos crudos cuando
el esquema cambia — el DDL de aquí siempre crea la última versión. El
DDL corre una vez al arrancar el proceso Admin (el único con rol de
escritura), nunca por sesión ni en el Explorer.
"""

import logging
from contextlib import contextmanager

import duckdb

from utils.config import db_name

log = logging.getLogger(__name__)


@contextmanager
def db_connection(db_path: str = db_name, read_only: bool = True):
    """Conexión DuckDB con cierre garantizado (``finally``).

    Único punto de ``duckdb.connect`` para toda la app (SW-13): una
    conexión fugada por una excepción a media query puede dejar la base
    bloqueada para el siguiente (DuckDB admite un solo escritor). Vive
    aquí (y no en ``db.py``) porque este módulo no depende de ningún
    otro de ``utils`` — ``db.py`` la re-exporta como API pública.
    """
    con = duckdb.connect(db_path, read_only=read_only)
    try:
        yield con
    finally:
        con.close()


# DDL único de readings — lo usan la ingesta de la app y el script
# headless (build_demo_db). qc_flags: bitmask de procedencia
# (config.QC_TESTS; ETIQUETADO.md §3) — el veredicto vive en status,
# la causa aquí. Una base creada con el esquema anterior no tiene la
# columna: se reconstruye desde los crudos (política pre-v1.0).
READINGS_DDL = """
    CREATE TABLE IF NOT EXISTS readings (
        date     TIMESTAMP,
        variable VARCHAR,
        value    DOUBLE,
        status   VARCHAR DEFAULT 'valid',
        qc_flags USMALLINT NOT NULL DEFAULT 0,
        PRIMARY KEY (date, variable)
    );
"""

# DDL único de la bitácora — lo usan el arranque del Admin y
# log_event(con=...) cuando registra dentro de una transacción ajena
BITACORA_DDL = """
    CREATE TABLE IF NOT EXISTS audit_log (
        timestamp    TIMESTAMP,
        event        VARCHAR,
        file_name    VARCHAR,
        rows         BIGINT,
        start_date   TIMESTAMP,
        end_date     TIMESTAMP,
        detail       JSON
    );
"""


def classify_ingest_batch(con, long_df) -> dict:
    """Clasifica el lote contra ``readings`` ANTES de insertar (F2.1, ING-01).

    Con ``ON CONFLICT DO NOTHING`` el total de "omitidas" mezcla
    situaciones opuestas; aquí se separan por llave ``(date, variable)``:

    - **new**: la llave no existe → entrará. De aquí salen ``labels``,
      ``rows_by_variable`` y el rango del evento — describen lo
      efectivamente insertado, no el archivo completo.
    - **identical**: llave existente con value y status iguales — la
      re-ingesta idempotente normal; no se reporta.
    - **conflict**: llave existente con value O status DISTINTOS — algo
      que el operador debe ver: la política es conservar lo existente,
      pero el conflicto se cuenta en ``conflicts_by_variable``.

    Comparaciones NULL-safe (``IS DISTINCT FROM``): NULL vs NULL es
    idéntico, NULL vs número es conflicto. Claves lógicas en inglés.
    Debe llamarse DENTRO de la transacción de ingesta, antes del INSERT.

    Returns
    -------
    dict
        ``rows_by_variable`` (solo > 0), ``labels`` (por status, solo lo
        que entrará), ``date_min``/``date_max`` (rango de lo que entrará,
        None si nada), ``conflicts_by_variable`` (solo > 0).
    """
    con.register("lote", long_df)
    nuevas = con.execute("""
        SELECT l.variable, l.status, COUNT(*),
               MIN(l.date::TIMESTAMP), MAX(l.date::TIMESTAMP)
        FROM lote l
        LEFT JOIN readings r
          ON l.date::TIMESTAMP = r.date AND l.variable = r.variable
        WHERE r.variable IS NULL
        GROUP BY l.variable, l.status
    """).fetchall()
    conflictos = dict(con.execute("""
        SELECT l.variable, COUNT(*)
        FROM lote l
        JOIN readings r
          ON l.date::TIMESTAMP = r.date AND l.variable = r.variable
        WHERE l.value IS DISTINCT FROM r.value
           OR l.status IS DISTINCT FROM r.status
        GROUP BY l.variable
    """).fetchall())
    con.unregister("lote")

    rows_by_variable, labels = {}, {}
    date_min = date_max = None
    for variable, status, n, d0, d1 in nuevas:
        rows_by_variable[variable] = rows_by_variable.get(variable, 0) + int(n)
        labels[status] = labels.get(status, 0) + int(n)
        date_min = d0 if date_min is None else min(date_min, d0)
        date_max = d1 if date_max is None else max(date_max, d1)
    return {
        "rows_by_variable": dict(sorted(rows_by_variable.items())),
        "labels": labels,
        "date_min": date_min,
        "date_max": date_max,
        "conflicts_by_variable": {k: int(v) for k, v in sorted(conflictos.items())},
    }


def ensure_bitacora_table(db_path: str) -> None:
    """Crea la tabla ``audit_log`` (la bitácora) si no existe. Idempotente.

    Escritura: crea también el archivo de la base si aún no existe. Los
    errores se PROPAGAN — un Admin que no puede crear su bitácora no
    debe servir ingestas (antes un ``except: pass`` los escondía).
    """
    with db_connection(db_path, read_only=False) as con:
        con.execute(BITACORA_DDL)

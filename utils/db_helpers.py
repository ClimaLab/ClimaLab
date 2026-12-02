"""Conexión y DDL de bajo nivel para la base de ClimaLab.

Sin migraciones de esquema (política 2026-07-13, ver PLAN-4-PUBLISH.md
SW-13): pre-v1.0 la base se RECONSTRUYE desde los archivos crudos cuando
el esquema cambia — el DDL de aquí siempre crea la última versión. El
DDL corre una vez al arrancar el proceso Admin (el único con rol de
escritura), nunca por sesión ni en el Explorer.
"""

import logging
import os
import time
from contextlib import contextmanager

import duckdb

from utils.config import db_busy_timeout, db_name

log = logging.getLogger(__name__)


_RETRY_EVERY = 0.1   # s entre reintentos de conexión
_WINDOWS = os.name == "nt"


def _db_busy(exc: duckdb.Error, db_path: str = "") -> bool:
    """¿La conexión se rechazó porque el archivo está en uso?

    DuckDB no da un tipo de excepción propio para esto; se reconoce por
    el texto que arma su código fuente (``local_file_system.cpp``,
    v1.3.1):
    - otro PROCESO tiene el archivo. En Linux y macOS, ``IOException``
      «Could not set lock on file». En Windows, ``IOException`` «Cannot
      open file "…": <mensaje del sistema>», a la que DuckDB agrega
      «File is already open in <proceso>» solo cuando Windows le dice
      qué proceso lo tiene. A veces no se lo dice (visto en la prueba
      de portabilidad el 2026-12-02), y el mensaje del sistema viene en
      el idioma de Windows. Por eso en Windows cuenta como espera todo
      «Cannot open file» sobre un archivo que existe; el costo es que
      un archivo que no se puede abrir por otra causa tarda ``timeout``
      segundos en fallar;
    - este MISMO proceso lo tiene abierto en el otro modo —
      ``ConnectionException`` «different configuration».
    Cualquier otro error (archivo inexistente o corrupto) no es una
    espera: se propaga de inmediato.
    """
    msg = str(exc)
    if isinstance(exc, duckdb.IOException):
        if "Could not set lock" in msg or "File is already open in" in msg:
            return True
        return (_WINDOWS and "Cannot open file" in msg
                and os.path.exists(db_path))
    return (isinstance(exc, duckdb.ConnectionException)
            and "different configuration" in msg)


def _connect(db_path: str, read_only: bool, timeout: float):
    """``duckdb.connect`` que espera si el archivo está en uso.

    DuckDB embebido admite un proceso que escribe o varios que leen: la
    lectura que llega mientras el Admin escribe, o la escritura que
    llega durante una lectura, se rechaza al instante. Aquí se
    reintenta hasta ``timeout`` segundos (el patrón que la documentación
    de DuckDB propone para varios procesos); agotado el tiempo, la
    excepción se propaga igual que antes. ``timeout=0`` no espera.
    """
    t0 = time.monotonic()
    while True:
        try:
            con = duckdb.connect(db_path, read_only=read_only)
        except duckdb.Error as exc:
            if not _db_busy(exc, db_path) or time.monotonic() - t0 >= timeout:
                raise
            time.sleep(_RETRY_EVERY)
        else:
            waited = time.monotonic() - t0
            if waited >= _RETRY_EVERY:
                log.info("db_connection: esperó %.1f s a que se liberara %s",
                         waited, db_path)
            return con


@contextmanager
def db_connection(db_path: str = db_name, read_only: bool = True,
                  timeout: float = db_busy_timeout):
    """Conexión DuckDB con cierre garantizado (``finally``).

    Único punto de ``duckdb.connect`` para toda la app (SW-13): una
    conexión fugada por una excepción a media query puede dejar la base
    bloqueada para el siguiente (DuckDB admite un solo escritor). Vive
    aquí (y no en ``db.py``) porque este módulo no depende de ningún
    otro de ``utils`` — ``db.py`` la re-exporta como API pública.

    Si el archivo está en uso por la otra aplicación, espera hasta
    ``timeout`` segundos antes de fallar (ver ``_connect``).
    """
    con = _connect(db_path, read_only, timeout)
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

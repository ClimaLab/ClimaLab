"""Bitácora de curación: la base registra su propia historia.

Tabla ``bitacora`` en el mismo ClimaLab.db — columnas planas para la consulta
rápida del operador (fecha, evento, archivo, filas, rango) y columna
``detalle`` (JSON) con la procedencia profunda (mapeo, parámetros de QC).
"""

import json
import logging
from pathlib import Path

import duckdb
import pandas as pd

from .config import (
    db_name,
    physical_ranges,
    sentinels,
    sentinel_tolerance,
    night_irradiance_max,
    qc_radiation_profile,
    QC_RADIATION_PROFILES,
    csi_min_clearsky,
    minima_max_zenith,
    rayleigh_min_ghi,
    rayleigh_max_diffuse_ratio,
    rayleigh_margin,
    MANUAL_STATUSES,
    QC_TESTS,
    variables_types,
)
from .db import DATE_RANGE_SQL, LABELABLE_SQL
from .i18n import t
from .db_helpers import BITACORA_DDL, db_connection, ensure_bitacora_table

log = logging.getLogger(__name__)


def qc_snapshot() -> dict:
    """Foto de los parámetros de QC vigentes.

    Se guarda en cada evento que etiqueta: cada etiqueta de la base queda
    rastreable al umbral exacto que la produjo, sin depender de git.
    """
    return {
        "physical_ranges": {k: list(v) for k, v in physical_ranges.items()},
        "sentinels": sentinels,
        "sentinel_tolerance": sentinel_tolerance,
        "night_irradiance_max": night_irradiance_max,
        # con perfil "off" queda None: el snapshot documenta la capa apagada
        "qc_radiation_profile": qc_radiation_profile,
        "qc_radiation_parameters": QC_RADIATION_PROFILES.get(qc_radiation_profile),
        "csi_min_clearsky": csi_min_clearsky,
        "minima_max_zenith": minima_max_zenith,
        "rayleigh_min_ghi": rayleigh_min_ghi,
        "rayleigh_max_diffuse_ratio": rayleigh_max_diffuse_ratio,
        "rayleigh_margin": rayleigh_margin,
    }


def log_event(evento: str, archivo: str = None, filas: int = None,
              fecha_inicio=None, fecha_fin=None, detalle: dict = None,
              db_path: str = db_name, con=None) -> None:
    """Registra un evento de curación en la bitácora.

    Es una ESCRITURA: los errores se propagan (una bitácora que falla en
    silencio destruye la promesa de auditoría).

    *con*: conexión ABIERTA del llamador — el INSERT entra en su
    transacción, antes del COMMIT del cambio que registra (SW-8.2):
    cambio y rastro se confirman juntos o se revierten juntos. Sin
    *con*, conexión propia (evento suelto, autocommit); *db_path* solo
    aplica en ese caso.
    """
    params = [evento, archivo, filas, fecha_inicio, fecha_fin,
              json.dumps(detalle or {}, ensure_ascii=False, default=str)]
    if con is not None:
        con.execute(BITACORA_DDL)   # idempotente; DDL dentro de la transacción
        con.execute(
            "INSERT INTO audit_log VALUES (now(), ?, ?, ?, ?, ?, ?)", params)
        return
    ensure_bitacora_table(db_path)
    with db_connection(db_path, read_only=False) as propia:
        propia.execute(
            "INSERT INTO audit_log VALUES (now(), ?, ?, ?, ?, ?, ?)", params)


def last_ingest(db_path: str = db_name) -> dict | None:
    """El último evento de ingesta (para el indicador de estado), o None."""
    if not Path(db_path).exists():
        return None
    try:
        with db_connection(db_path) as con:
            row = con.execute(
                "SELECT timestamp, file_name, rows, start_date, end_date "
                "FROM audit_log WHERE event = 'ingest' "
                "ORDER BY timestamp DESC LIMIT 1"
            ).fetchone()
    except duckdb.CatalogException:
        return None                # base sin tabla bitacora aún
    except duckdb.Error:
        log.exception("last_ingest: fallo leyendo %s", db_path)
        return None
    if row is None:
        return None
    return {"timestamp": row[0], "file_name": row[1], "rows": row[2],
            "start_date": row[3], "end_date": row[4]}


def _check_relabel(variables, target: str, motivo: str) -> str:
    """Validación de servidor común a todo re-etiquetado; devuelve el motivo."""
    if target not in MANUAL_STATUSES:
        raise ValueError(f"target_status inválido: {target!r} "
                         f"(permitidos: {MANUAL_STATUSES})")
    if not variables:
        raise ValueError("no hay variables que etiquetar")
    for variable in variables:
        if variable not in variables_types:
            raise ValueError(f"variable desconocida: {variable!r}")
    motivo = (motivo or "").strip()
    if not motivo:
        raise ValueError("el motivo del re-etiquetado es obligatorio")
    return motivo


def _relabel_range_tx(con, variable, fecha_inicio, fecha_fin, target,
                      motivo) -> int:
    """Re-etiqueta un rango de UNA variable dentro de la transacción de *con*."""
    params = [variable, str(fecha_inicio), str(fecha_fin)]
    # qué ERA cada fila antes del cambio — sin esto una reversión
    # informada es imposible
    status_before = dict(con.execute(
        f"SELECT COALESCE(status,'valid'), COUNT(*) FROM readings "
        f"WHERE variable = ? AND {DATE_RANGE_SQL} AND {LABELABLE_SQL} "
        f"GROUP BY 1", params,
    ).fetchall())
    status_before = {k: int(v) for k, v in status_before.items()}
    count = sum(status_before.values())
    con.execute(
        f"UPDATE readings SET status = ?, "
        f"qc_flags = qc_flags | {QC_TESTS['manual_override']} "
        f"WHERE variable = ? AND {DATE_RANGE_SQL} AND {LABELABLE_SQL}",
        [target, *params],
    )
    log_event(
        "manual-labeling",
        filas=int(count),
        fecha_inicio=pd.Timestamp(str(fecha_inicio)),
        fecha_fin=pd.Timestamp(str(fecha_fin)),
        detalle={"variable": variable, "label": target,
                 "reason": motivo, "status_before": status_before},
        con=con,
    )
    return int(count)


def _relabel_points_tx(con, variable, fechas, target, motivo) -> int:
    """Re-etiqueta puntos de UNA variable dentro de la transacción de *con*."""
    con.register("sel_points", pd.DataFrame({"date": fechas}))
    # filas de la variable que la selección toca Y se pueden etiquetar
    tocadas = (f"variable = ? AND {LABELABLE_SQL} "
               f"AND date IN (SELECT date::TIMESTAMP FROM sel_points)")
    status_before = dict(con.execute(
        f"SELECT COALESCE(status,'valid'), COUNT(*) FROM readings "
        f"WHERE {tocadas} GROUP BY 1", [variable],
    ).fetchall())
    status_before = {k: int(v) for k, v in status_before.items()}
    count = sum(status_before.values())
    # tramos: islas de lecturas etiquetables consecutivas (la numeración
    # corre sobre la serie etiquetable de la variable, así que un hueco
    # missing intermedio no parte un tramo — nunca se toca)
    segments = con.execute(
        f"""
        WITH serie AS (
            SELECT date, ROW_NUMBER() OVER (ORDER BY date) AS rn
            FROM readings
            WHERE variable = ? AND {LABELABLE_SQL}
              AND date BETWEEN ? AND ?
        ), marcadas AS (
            SELECT date,
                   rn - ROW_NUMBER() OVER (ORDER BY date) AS isla
            FROM serie
            WHERE date IN (SELECT date::TIMESTAMP FROM sel_points)
        )
        SELECT MIN(date), MAX(date) FROM marcadas
        GROUP BY isla ORDER BY 1
        """,
        [variable, fechas[0], fechas[-1]],
    ).fetchall()
    con.execute(
        f"UPDATE readings SET status = ?, "
        f"qc_flags = qc_flags | {QC_TESTS['manual_override']} "
        f"WHERE {tocadas}",
        [target, variable],
    )
    con.unregister("sel_points")
    log_event(
        "manual-labeling",
        filas=int(count),
        fecha_inicio=fechas[0],
        fecha_fin=fechas[-1],
        detalle={"variable": variable, "label": target,
                 "reason": motivo, "status_before": status_before,
                 "selection": "points",
                 "segments": [[str(a), str(b)] for a, b in segments]},
        con=con,
    )
    return int(count)


def relabel_ranges(variables, fecha_inicio, fecha_fin, target: str,
                   motivo: str, db_path: str = db_name) -> dict:
    """Re-etiquetado manual de un rango en VARIAS variables.

    Contrato (F1.1/F1.2 + F2.3, BUGS-from-CODEX.md):

    - Solo filas etiquetables (``LABELABLE_SQL``): los huecos del logger
      (``missing`` / value NULL) son inmutables — nunca se inventa una
      medición (ETQ-02).
    - Enciende ``manual_override`` en qc_flags con OR: la procedencia
      original se conserva.
    - UPDATE y bitácora en LA MISMA transacción (ETQ-01): si la bitácora
      truena, el re-etiquetado se revierte completo — no hay mutación
      sin rastro. Mismo contrato que ``delete_data``.
    - *motivo* OBLIGATORIO (F2.3, paridad con el borrado) y distribución
      ``status_before`` en el detalle: el evento responde qué era el dato
      antes y por qué se cambió.
    - Un evento de bitácora POR variable, todos en una sola transacción:
      se etiquetan todas las variables o ninguna.

    Returns
    -------
    dict
        ``{variable: filas_re-etiquetadas}``.
    """
    variables = list(dict.fromkeys(variables))
    motivo = _check_relabel(variables, target, motivo)
    with db_connection(db_path, read_only=False) as con:
        con.execute("BEGIN TRANSACTION;")
        conteos = {v: _relabel_range_tx(con, v, fecha_inicio, fecha_fin,
                                        target, motivo)
                   for v in variables}
        con.execute("COMMIT;")
    return conteos


def relabel_readings(variable: str, fecha_inicio, fecha_fin, target: str,
                     motivo: str, db_path: str = db_name) -> int:
    """Re-etiquetado manual de un rango de UNA variable (ver
    ``relabel_ranges``). Devuelve las filas re-etiquetadas."""
    return relabel_ranges([variable], fecha_inicio, fecha_fin, target,
                          motivo, db_path=db_path)[variable]


def relabel_point_sets(points: dict, target: str, motivo: str,
                       db_path: str = db_name) -> dict:
    """Re-etiquetado manual de PUNTOS sueltos (selección box/lasso).

    *points* es ``{variable: timestamps}``. Mismo contrato que
    ``relabel_ranges`` — solo filas etiquetables, ``manual_override`` con
    OR, motivo obligatorio, un evento por variable y todo en una sola
    transacción — pero la selección es la lista exacta de timestamps de
    cada variable, no un rango de fechas.

    Un lasso no se reconstruye desde las fechas extremas, así que el
    detalle guarda ``segments``: pares ``[inicio, fin]`` (inclusivos) de
    lecturas etiquetables CONSECUTIVAS de la variable que se tocaron. Un
    punto aislado es un tramo con inicio == fin. Con eso el cambio se
    puede revisar o revertir.

    Returns
    -------
    dict
        ``{variable: filas_re-etiquetadas}``.
    """
    motivo = _check_relabel(list(points), target, motivo)
    fechas_por_variable = {}
    for variable, timestamps in points.items():
        fechas = pd.DatetimeIndex(pd.to_datetime(list(timestamps))).unique()
        if len(fechas) == 0:
            raise ValueError(f"la selección de {variable!r} no tiene puntos")
        fechas_por_variable[variable] = fechas.sort_values()
    with db_connection(db_path, read_only=False) as con:
        con.execute("BEGIN TRANSACTION;")
        conteos = {v: _relabel_points_tx(con, v, fechas, target, motivo)
                   for v, fechas in fechas_por_variable.items()}
        con.execute("COMMIT;")
    return conteos


def relabel_points(variable: str, timestamps, target: str, motivo: str,
                   db_path: str = db_name) -> int:
    """Re-etiquetado manual de puntos de UNA variable (ver
    ``relabel_point_sets``). Devuelve las filas re-etiquetadas."""
    return relabel_point_sets({variable: timestamps}, target, motivo,
                              db_path=db_path)[variable]


def delete_data(variables, fecha_inicio, fecha_fin, motivo: str,
                db_path: str = db_name) -> dict:
    """Borra físicamente filas de ingestas erróneas y registra el evento.

    SOLO para errores operativos (archivo equivocado, resolución incorrecta);
    las mediciones malas se etiquetan, no se borran. El rango es inclusivo
    al día completo de *fecha_fin*. El rastro (variables, rango, motivo,
    conteos) persiste en la bitácora aunque el dato no.

    Returns
    -------
    dict
        ``{variable: filas_borradas}``.
    """
    variables = list(variables)
    ph = ",".join("?" * len(variables))
    params = [*variables, str(fecha_inicio), str(fecha_fin)]
    with db_connection(db_path, read_only=False) as con:
        # DELETE y bitácora en la MISMA transacción (SW-8.2): si el
        # registro falla, el borrado se revierte — no hay destrucción
        # sin rastro. Si algo truena, el cierre descarta el BEGIN.
        con.execute("BEGIN TRANSACTION;")
        conteos = dict(con.execute(
            f"SELECT variable, COUNT(*) FROM readings WHERE variable IN ({ph}) "
            f"AND {DATE_RANGE_SQL} GROUP BY variable", params,
        ).fetchall())
        con.execute(
            f"DELETE FROM readings WHERE variable IN ({ph}) AND {DATE_RANGE_SQL}",
            params,
        )
        conteos = {k: int(v) for k, v in conteos.items()}
        log_event(
            "data-deletion",
            filas=int(sum(conteos.values())),
            fecha_inicio=pd.Timestamp(str(fecha_inicio)),
            fecha_fin=pd.Timestamp(str(fecha_fin)),
            detalle={"variables": variables, "reason": motivo,
                     "counts": conteos},
            con=con,
        )
        con.execute("COMMIT;")
    return conteos


def read_bitacora(db_path: str = db_name, evento: str = None) -> pd.DataFrame:
    """Bitácora completa (reciente primero), con columna ``resumen`` legible.

    El ``detalle`` JSON se devuelve aparte para el panel de detalle de la UI.
    """
    if not Path(db_path).exists():
        return pd.DataFrame()
    q = "SELECT * FROM audit_log"
    params = []
    if evento:
        q += " WHERE event = ?"
        params.append(evento)
    q += " ORDER BY timestamp DESC"
    try:
        with db_connection(db_path) as con:
            df = con.execute(q, params).fetchdf()
    except duckdb.CatalogException:
        return pd.DataFrame()      # base sin tabla bitacora aún
    except duckdb.Error:
        log.exception("read_bitacora: fallo leyendo %s", db_path)
        return pd.DataFrame()
    if df.empty:
        return df
    df["resumen"] = [_resumen(r) for _, r in df.iterrows()]
    return df


def _resumen(row) -> str:
    """Una línea legible por evento, para la tabla de la pestaña Bitácora."""
    d = json.loads(row["detail"]) if row["detail"] else {}
    if row["event"] == "ingest":
        etiquetas = d.get("labels", {})
        no_valid = sum(v for k, v in etiquetas.items() if k != "valid")
        omitidas = d.get("rows_skipped", 0)
        base = t("admin.log.sum_ingest",
                 rows=f"{row['rows']:,}", flagged=f"{no_valid:,}")
        if omitidas:
            base += t("admin.log.sum_skipped", skipped=f"{omitidas:,}")
        return base
    if row["event"] == "manual-labeling":
        return t("admin.log.sum_manual", variable=d.get("variable", "?"),
                 label=d.get("label", "?"), rows=f"{row['rows']:,}")
    if row["event"] == "data-deletion":
        return t("admin.log.sum_deletion", rows=f"{row['rows']:,}",
                 reason=d.get("reason", "—"))
    return ""

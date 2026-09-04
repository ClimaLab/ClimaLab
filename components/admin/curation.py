"""Panel de curación del Admin: etiquetado manual y borrado de datos.

Las anomalías se detectan en la INGESTA (capa de QC), no post-ingesta:
la sección de detección sobre la base completa se eliminó por decisión
del operador (2026-07-14).
"""
import faicons as fa
import logging
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import asyncio
import duckdb
from shiny import render, ui, reactive
from utils.bitacora import delete_data, relabel_readings
from utils.config import db_name, STATUS_COLORS, variables_types, MANUAL_STATUSES
from utils.db import DATE_RANGE_SQL, LABELABLE_SQL
from utils.db_helpers import db_connection
from utils.i18n import t

log = logging.getLogger(__name__)


def panel_admin_database():
    return ui.nav_panel(
        t("admin.nav.admin"),
        ui.card(
            ui.card_header(t("admin.admin.label_header")),
            ui.card_body(
                ui.layout_column_wrap(
                    ui.div(
                        ui.input_select(
                            "status_variable",
                            t("common.table.variable"),
                            choices=list(variables_types.keys()),
                        ),
                        ui.output_ui("status_variable_info"),
                        ui.output_ui("status_date_range_ui"),
                        ui.input_select(
                            "target_status",
                            t("admin.admin.target_status"),
                            # missing no es asignable: solo lo pone el logger
                            choices=list(MANUAL_STATUSES),
                            # etiqueta manual más frecuente: periodos de mantenimiento
                            selected="bad",
                        ),
                        # motivo OBLIGATORIO (F2.3): paridad con el borrado
                        ui.input_text(
                            "status_motivo", t("admin.admin.reason"),
                            placeholder=t("admin.admin.reason_placeholder"),
                            width="100%",
                        ),
                        ui.output_ui("status_change_msg"),
                        class_="flex-grow-1",
                    ),
                    ui.div(
                        ui.input_action_button(
                            "btn_mark_status",
                            t("admin.admin.btn_label"),
                            icon=fa.icon_svg("tag"),
                            class_="btn btn-outline-warning w-100 mb-2",
                        ),
                        ui.output_ui("status_confirm_ui"),
                        class_="d-flex flex-column align-items-end",
                        style="min-width: 200px;",
                    ),
                    class_="d-flex gap-3 align-items-start",
                )
            ),
        ),
        ui.card(
            ui.card_header(t("admin.admin.preview_header")),
            ui.output_plot("status_preview_plot", height="400px"),
            full_screen=True,
        ),
        ui.card(
            ui.card_header(t("admin.admin.danger_header")),
            ui.card_body(
                ui.tags.p(
                    t("admin.admin.danger_help"),
                    class_="text-muted",
                ),
                ui.layout_column_wrap(
                    ui.div(
                        ui.input_selectize(
                            "del_variables", t("admin.admin.variables"),
                            choices=list(variables_types.keys()), multiple=True,
                        ),
                        ui.input_date_range("del_fechas", t("admin.admin.date_range")),
                        ui.input_text(
                            "del_motivo", t("admin.admin.reason"),
                            placeholder=t("admin.admin.reason_placeholder"),
                            width="100%",
                        ),
                        ui.output_ui("del_msg"),
                        class_="flex-grow-1",
                    ),
                    ui.div(
                        ui.input_action_button(
                            "btn_del_datos", t("admin.admin.btn_delete"),
                            icon=fa.icon_svg("trash"),
                            class_="btn btn-outline-danger w-100 mb-2",
                        ),
                        ui.output_ui("del_confirm_ui"),
                        class_="d-flex flex-column align-items-end",
                        style="min-width: 200px;",
                    ),
                    class_="d-flex gap-3 align-items-start",
                )
            ),
            class_="border-danger",
        ),
    )


def curation_server(input, output, session, rv_bitacora_tick, _build_mean_year):
    # ── Status: helpers ──────────────────────────────────────────────
    # STATUS_COLORS se importa de utils/config.py (única fuente de la taxonomía)

    def _status_var_stats(variable):
        """Return (count, date_min, date_max) for *variable*, or None."""
        try:
            with db_connection(db_name) as con:
                return con.execute(
                    """
                    SELECT COUNT(*) AS cnt,
                           MIN(date) AS date_min,
                           MAX(date) AS date_max
                    FROM readings
                    WHERE variable = ?
                    """,
                    [variable],
                ).fetchone()
        except duckdb.Error:
            log.exception("_status_var_stats(%s)", variable)
            return None

    def _status_breakdown(variable):
        """Return list of (status, count) rows for *variable*."""
        try:
            with db_connection(db_name) as con:
                return con.execute(
                    """
                    SELECT COALESCE(status, 'valid') AS status, COUNT(*) AS cnt
                    FROM readings
                    WHERE variable = ?
                    GROUP BY COALESCE(status, 'valid')
                    ORDER BY status
                    """,
                    [variable],
                ).fetchall()
        except duckdb.Error:
            log.exception("_status_breakdown(%s)", variable)
            return []

    # ETQ-03 (BUGS-from-CODEX.md): la confirmación congela EXACTAMENTE lo
    # que el operador revisó — variable, rango, etiqueta y conteo. El
    # paso 2 ejecuta DESDE el snapshot, nunca releyendo inputs; cambiar
    # CUALQUIER input (incluido target_status) lo invalida.
    rv_status_snapshot = reactive.Value(None)

    @reactive.Effect
    @reactive.event(input.status_variable, input.status_dates,
                    input.target_status, input.status_motivo)
    def _reset_status_snapshot():
        rv_status_snapshot.set(None)

    # ── Status: variable info table ───────────────────────────────
    @output
    @render.ui
    def status_variable_info():
        variable = input.status_variable()
        if variable is None:
            return None

        row = _status_var_stats(variable)
        if row is None:
            return None
        total_count, date_min, date_max = row
        if total_count == 0:
            return ui.tags.div(
                t("admin.status.no_records", variable=variable),
                class_="text-warning",
            )

        # per-status breakdown
        breakdown = _status_breakdown(variable)

        try:
            dates = input.status_dates()
        except Exception:
            dates = None

        rows = [
            ui.tags.tr(
                ui.tags.td(t("admin.status.total"), style="font-weight:bold;"),
                ui.tags.td(f"{total_count:,}"),
            ),
            ui.tags.tr(
                ui.tags.td(t("admin.status.date_min"), style="font-weight:bold;"),
                ui.tags.td(str(date_min)),
            ),
            ui.tags.tr(
                ui.tags.td(t("admin.status.date_max"), style="font-weight:bold;"),
                ui.tags.td(str(date_max)),
            ),
        ]

        for status_val, cnt in breakdown:
            rows.append(
                ui.tags.tr(
                    ui.tags.td(f"  {status_val}", style="padding-left:1em;"),
                    ui.tags.td(f"{cnt:,}"),
                )
            )

        if dates is not None:
            start_date = str(dates[0])
            end_date = str(dates[1])
            try:
                with db_connection(db_name) as con:
                    # solo etiquetables: lo mostrado = lo que se etiquetará
                    sel_count = con.execute(
                        f"""
                        SELECT COUNT(*) FROM readings
                        WHERE variable = ?
                          AND {DATE_RANGE_SQL}
                          AND {LABELABLE_SQL}
                        """,
                        [variable, start_date, end_date],
                    ).fetchone()[0]
            except duckdb.Error:
                log.exception("status_variable_info: conteo del rango")
                sel_count = None

            if sel_count is not None:
                rows.append(
                    ui.tags.tr(
                        ui.tags.td(t("admin.status.selected"), style="font-weight:bold;"),
                        ui.tags.td(f"{sel_count:,}", class_="text-warning"),
                    ),
                )

        return ui.tags.table(
            ui.tags.tbody(*rows),
            class_="table table-sm table-borderless w-auto mb-2",
        )

    # ── Status: date range with suggested min/max ─────────────────
    @output
    @render.ui
    def status_date_range_ui():
        variable = input.status_variable()
        if variable is None:
            return None
        row = _status_var_stats(variable)
        if row is None or row[0] == 0:
            return ui.input_date_range("status_dates", t("admin.admin.date_range"))
        _count, date_min, date_max = row
        return ui.input_date_range(
            "status_dates",
            t("admin.admin.date_range"),
            start=date_min.date() if hasattr(date_min, "date") else date_min,
            end=date_max.date() if hasattr(date_max, "date") else date_max,
        )

    # ── Status: preview plot (color-coded by status) ──────────────
    @output
    @render.plot(bbox_inches=None)
    def status_preview_plot():
        variable = input.status_variable()
        try:
            dates = input.status_dates()
        except Exception:
            return None
        if variable is None or dates is None:
            return None

        start_date = str(dates[0])
        end_date = str(dates[1])

        try:
            with db_connection(db_name) as con:
                df = con.execute(
                    f"""
                    SELECT date, value, COALESCE(status, 'valid') AS status
                    FROM readings
                    WHERE variable = ?
                      AND {DATE_RANGE_SQL}
                    ORDER BY date
                    """,
                    [variable, start_date, end_date],
                ).fetchdf()
        except duckdb.Error:
            log.exception("status_plot: lectura del rango")
            return None

        fig, ax = plt.subplots()
        if df.empty:
            ax.text(
                0.5, 0.5,
                t("admin.status.no_data_plot",
                  variable=variable, start=start_date, end=end_date),
                ha="center", va="center", transform=ax.transAxes,
            )
            ax.set_axis_off()
            return fig

        for status_val, grp in df.groupby("status"):
            color = STATUS_COLORS.get(status_val, "gray")
            ax.scatter(
                grp["date"], grp["value"],
                s=4, c=color, label=status_val, alpha=0.7,
            )
        ax.legend(loc="upper right", fontsize=8, markerscale=3)
        ax.set_ylabel(variable)
        ax.set_xlabel(t("common.axis.date"))
        ax.set_title(t("admin.status.plot_title", variable=variable,
                       n=f"{len(df):,}", start=start_date, end=end_date))
        fig.autofmt_xdate()
        return fig

    # ── Status: step 1 – show confirmation ────────────────────────
    @output
    @render.ui
    @reactive.event(input.btn_mark_status)
    async def status_change_msg():
        try:
            dates = input.status_dates()
        except Exception:
            return ui.tags.div(t("admin.status.pick_dates"), class_="text-warning")
        variable = input.status_variable()
        target = input.target_status()
        if variable is None or dates is None:
            return ui.tags.div(t("admin.status.pick_var_dates"), class_="text-warning")
        motivo = (input.status_motivo() or "").strip()
        if not motivo:
            # F2.3: motivo obligatorio, paridad con el borrado
            return ui.tags.div(t("admin.del.reason_required"),
                               class_="text-danger")

        start_date = str(dates[0])
        end_date = str(dates[1])

        try:
            with db_connection(db_name) as con:
                # mismo filtro que el UPDATE (relabel_readings): el conteo
                # confirmado es exactamente lo que se ejecutará
                count = con.execute(
                    f"""
                    SELECT COUNT(*) FROM readings
                    WHERE variable = ?
                      AND {DATE_RANGE_SQL}
                      AND {LABELABLE_SQL}
                    """,
                    [variable, start_date, end_date],
                ).fetchone()[0]
        except duckdb.Error as e:
            return ui.tags.div(t("common.error", error=e), class_="text-danger")

        if count == 0:
            return ui.tags.div(
                t("admin.status.no_records_range",
                  variable=variable, start=start_date, end=end_date),
                class_="text-warning",
            )

        # snapshot inmutable: lo que este mensaje muestra es lo ÚNICO que
        # el paso 2 puede ejecutar
        snap = {"variable": variable, "start": start_date, "end": end_date,
                "target": target, "motivo": motivo, "count": int(count)}
        rv_status_snapshot.set(snap)
        return ui.tags.div(
            t("admin.status.will_label", n=f"{snap['count']:,}",
              variable=snap["variable"], target=snap["target"],
              start=snap["start"], end=snap["end"]),
            class_="text-warning",
        )

    # ── Status: confirm button (appears only after step 1) ────────
    @output
    @render.ui
    def status_confirm_ui():
        if rv_status_snapshot.get() is None:
            return None
        # task button: ocupado mientras corre el UPDATE + mean-year
        return ui.input_task_button(
            "btn_status_confirm",
            t("admin.status.btn_confirm"),
            icon=fa.icon_svg("triangle-exclamation"),
            label_busy=t("admin.status.btn_busy"),
            class_="btn btn-warning w-100",
        )

    # ── Status: step 2 – actually update (FROM the snapshot) ─────
    @reactive.Effect
    @reactive.event(input.btn_status_confirm)
    async def _do_mark_status():
        snap = rv_status_snapshot.get()
        if snap is None:
            return

        try:
            # UPDATE + bitácora en una sola transacción, con missing
            # inmutable y bit manual_override — la lógica vive Shiny-free
            # en utils/bitacora.relabel_readings (F1.1/F1.2). Se ejecuta
            # EXACTAMENTE lo confirmado (ETQ-03), no los inputs actuales.
            count = relabel_readings(snap["variable"], snap["start"],
                                     snap["end"], snap["target"],
                                     snap["motivo"])
        except (duckdb.Error, ValueError) as e:
            rv_status_snapshot.set(None)
            ui.notification_show(t("common.error", error=e), type="error")
            return

        rv_bitacora_tick.set(rv_bitacora_tick.get() + 1)

        # el mean year es un derivado de los datos valid: se regenera para
        # que FV/Statistics no sigan calculando con valores recién
        # re-etiquetados (regla: toda mutación de readings regenera derivados)
        with ui.Progress(min=0, max=1) as p:
            p.set(0, message=t("admin.progress.mean_year"))
            await asyncio.to_thread(_build_mean_year)
            p.set(1)

        rv_status_snapshot.set(None)
        ui.notification_show(
            t("admin.notify.labeled", n=f"{count:,}",
              variable=snap["variable"], target=snap["target"],
              start=snap["start"], end=snap["end"]),
            type="warning",
        )

    # ── Borrar datos (zona de peligro): solo ingestas erróneas ───────
    # mismo patrón de snapshot que el etiquetado (ETQ-03): cambiar
    # variables, fechas o motivo invalida la confirmación visible
    rv_del_snapshot = reactive.Value(None)

    @reactive.Effect
    @reactive.event(input.del_variables, input.del_fechas, input.del_motivo)
    def _reset_del_snapshot():
        rv_del_snapshot.set(None)

    def _del_seleccion():
        variables_sel = list(input.del_variables() or ())
        fechas = input.del_fechas()
        motivo = (input.del_motivo() or "").strip()
        return variables_sel, fechas, motivo

    @output
    @render.ui
    @reactive.event(input.btn_del_datos)
    def del_msg():
        rv_del_snapshot.set(None)
        variables_sel, fechas, motivo = _del_seleccion()
        if not variables_sel or fechas is None:
            return ui.tags.div(t("admin.del.pick"),
                               class_="text-warning")
        if not motivo:
            return ui.tags.div(t("admin.del.reason_required"),
                               class_="text-danger")
        ph = ",".join("?" * len(variables_sel))
        with db_connection(db_name) as con:
            count = con.execute(
                f"SELECT COUNT(*) FROM readings WHERE variable IN ({ph}) "
                f"AND {DATE_RANGE_SQL}",
                [*variables_sel, str(fechas[0]), str(fechas[1])],
            ).fetchone()[0]
        if count == 0:
            return ui.tags.div(t("admin.del.no_rows"), class_="text-warning")
        snap = {"variables": variables_sel, "start": str(fechas[0]),
                "end": str(fechas[1]), "motivo": motivo, "count": int(count)}
        rv_del_snapshot.set(snap)
        return ui.tags.div(
            t("admin.del.warning", n=f"{snap['count']:,}",
              variables=", ".join(snap["variables"]),
              start=snap["start"], end=snap["end"]),
            class_="text-danger fw-bold",
        )

    @output
    @render.ui
    def del_confirm_ui():
        if rv_del_snapshot.get() is None:
            return None
        # task button: ocupado mientras corre el DELETE + mean-year
        return ui.input_task_button(
            "btn_del_confirm", t("admin.del.btn_confirm"),
            icon=fa.icon_svg("triangle-exclamation"),
            label_busy=t("admin.del.btn_busy"),
            class_="btn btn-danger w-100",
        )

    @reactive.Effect
    @reactive.event(input.btn_del_confirm)
    async def _do_del_datos():
        snap = rv_del_snapshot.get()
        if snap is None:
            return
        try:
            # borra y registra en bitácora (utils/bitacora.delete_data),
            # EXACTAMENTE lo confirmado (ETQ-03)
            conteos = delete_data(snap["variables"], snap["start"],
                                  snap["end"], snap["motivo"])
        except Exception as e:
            rv_del_snapshot.set(None)
            ui.notification_show(t("common.error", error=e), type="error")
            return

        total = int(sum(conteos.values()))
        rv_bitacora_tick.set(rv_bitacora_tick.get() + 1)
        await asyncio.to_thread(_build_mean_year)   # derivado: se regenera
        rv_del_snapshot.set(None)
        ui.notification_show(
            t("admin.notify.deleted", n=f"{total:,}"), type="warning",
        )

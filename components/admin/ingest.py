"""Panel de ingesta del Admin: subir archivo → revisar QC → confirmar.

Incluye el botón de borrado total (vive en el paso 3 de la UI; nota:
REDESIGN-PLAN lo ubicaba en audit — se sigue la cohesión del panel).
"""
import faicons as fa
import asyncio
import hashlib
import os
from pathlib import Path
from shiny import render, ui, req, reactive
from utils.data_importing import load_csv, load_parquet
from utils.qc import apply_qc
from utils.templates import template_csv, template_parquet
from utils.bitacora import log_event, qc_snapshot
from utils.plots import plot_missingno, plot_all, plot_qc_series
from utils.config import db_name, mean_year_name, variables_types, show_delete_database, physical_ranges, sentinels, sentinel_tolerance, night_irradiance_max, units, qc_radiation_profile, QC_RADIATION_PROFILES, altitude, station_pressure, min_year
from utils.db_helpers import db_connection, READINGS_DDL, BITACORA_DDL, classify_ingest_batch
from utils.i18n import t


def panel_upload_file():
    return ui.nav_panel(
        t("admin.nav.upload"),
        ui.layout_columns(
            ui.card(
                ui.card_header(t("admin.upload.file_header")),
                ui.output_ui("estado_ingesta"),
                ui.input_file(
                    "file",
                    t("admin.upload.select_file"),
                    button_label=t("admin.upload.browse"),
                    placeholder=t("admin.upload.placeholder"),
                    accept=[".csv", ".dat", ".parquet"],
                ),
                ui.layout_column_wrap(
                    ui.download_button("dl_template_csv", t("admin.upload.template_csv"),
                                       class_="btn-sm btn-outline-secondary"),
                    ui.download_button("dl_template_parquet", t("admin.upload.template_parquet"),
                                       class_="btn-sm btn-outline-secondary"),
                    width=1 / 2,
                ),
                ui.output_ui("upload_status"),
                ui.output_ui("table_tests"),
                ui.accordion(
                    ui.accordion_panel(
                        t("admin.upload.dtypes_header"),
                        ui.output_data_frame("df_types"),
                    ),
                    open=False,
                ),
            ),
            ui.card(
                ui.card_header(t("admin.upload.inspect_header")),
                ui.navset_underline(
                    ui.nav_panel(
                        t("admin.upload.gaps_tab"),
                        # altura FIJA: un porcentaje dentro de la subpestaña
                        # se resuelve a ~0 px (el contenedor no tiene altura
                        # definida) y el savefig truena en PIL con
                        # "tile cannot extend outside image"
                        ui.output_plot("missingno_plot_imported",
                                       height="420px"),
                    ),
                    ui.nav_panel(
                        t("admin.upload.series_tab"),
                        ui.output_ui("column_selector"),
                        ui.output_plot("plot_all_matplotlib"),
                    ),
                ),
                full_screen=True,
            ),
            col_widths=[4, 8],
        ),
    )


def _qc_rules_body():
    """Reglas de QC vigentes, leídas directo de ``config.py`` (única fuente).

    Deja ver contra qué se etiqueta cada variable — rango físico y centinelas —
    para tener conciencia de lo que el QC marca. Varios rangos son provisionales
    hasta cerrar la línea C. Vive en un acordeón: es referencia, no decisión.
    """
    def _fmt_rango(pr):
        lo, hi = pr
        lo = "—" if lo is None else f"{lo:g}"
        hi = "—" if hi is None else f"{hi:g}"
        return f"[{lo}, {hi}]"

    glob_sent = sentinels.get("*", [])
    filas = []
    for var in variables_types:
        propios = sentinels.get(var, [])
        sent = ", ".join(f"{s:g}" for s in (glob_sent + propios)) or "—"
        filas.append(
            ui.tags.tr(
                ui.tags.td(var, style="font-weight:bold;"),
                ui.tags.td(units.get(var, "")),
                ui.tags.td(_fmt_rango(physical_ranges.get(var, (None, None)))),
                ui.tags.td(sent, class_="text-muted"),
            )
        )
    return ui.tags.div(
        ui.tags.p(
            t("admin.qc.rules_help",
              tolerance=f"{sentinel_tolerance:g}",
              sentinels=", ".join(f"{s:g}" for s in glob_sent),
              night_max=f"{night_irradiance_max:g}"),
            class_="text-muted small mb-2",
        ),
        ui.tags.table(
            ui.tags.thead(ui.tags.tr(
                ui.tags.th(t("common.table.variable")), ui.tags.th(t("admin.qc.unit")),
                ui.tags.th(t("admin.qc.range")), ui.tags.th(t("admin.qc.sentinels")),
            )),
            ui.tags.tbody(*filas),
            class_="table table-sm table-striped w-auto",
        ),
    )


def _qc_radiation_body():
    """Perfil de QC de radiación vigente, leído de config.py (referencia)."""
    if qc_radiation_profile == "off":
        return ui.tags.p(t("admin.qc.radiation_off"), class_="text-muted small")
    p = QC_RADIATION_PROFILES[qc_radiation_profile]
    filas = [
        (t("admin.qc.rad_hard"), str(p["limits_hard"])),
        (t("admin.qc.rad_soft"), str(p["limits_soft"])),
        (t("admin.qc.rad_csi"), f"{p['csi_max']:g}"),
        (t("admin.qc.rad_site"), f"{altitude} m · {station_pressure} hPa"),
    ]
    return ui.tags.div(
        ui.tags.p(t("admin.qc.radiation_help"), class_="text-muted small mb-2"),
        ui.tags.table(
            ui.tags.tbody(*[
                ui.tags.tr(ui.tags.td(k, style="font-weight:bold;"),
                           ui.tags.td(v))
                for k, v in filas
            ]),
            class_="table table-sm table-borderless w-auto mb-0",
        ),
    )


def panel_qc_review():
    return ui.nav_panel(
        t("admin.nav.qc"),
        ui.output_ui("ingest_context_qc"),
        ui.layout_columns(
            ui.card(
                ui.card_header(t("admin.qc.series_header")),
                ui.output_ui("qc_var_selector"),
                ui.output_plot("qc_series_plot"),
                full_screen=True,
            ),
            ui.card(
                ui.card_header(t("admin.qc.summary_header")),
                ui.output_data_frame("qc_summary"),
            ),
            col_widths=[7, 5],
        ),
        ui.accordion(
            ui.accordion_panel(t("admin.qc.rules_header"), _qc_rules_body()),
            ui.accordion_panel(
                t("admin.qc.radiation_header", profile=qc_radiation_profile),
                _qc_radiation_body(),
            ),
            open=False,
        ),
    )


def panel_load_database():
    return ui.nav_panel(
        t("admin.nav.confirm"),
        ui.output_ui("ingest_context_load"),
        ui.card(
            ui.card_header(t("admin.load.header")),
            ui.card_body(
                ui.layout_column_wrap(
                    ui.div(
                        ui.output_ui("pre_ingest_summary"),
                        ui.output_ui("load_status"),
                        ui.output_ui("delete_status"),
                        class_="flex-grow-1",
                    ),
                    ui.div(
                        # el botón de importar solo se renderiza con
                        # archivo cargado (ver btn_load_ui en el server)
                        ui.output_ui("btn_load_ui"),
                        *(
                            [
                                ui.tags.div(
                                    t("admin.delete.dev_note"),
                                    class_="text-muted small text-end mb-1",
                                ),
                                ui.input_action_button(
                                    "btn_delete",
                                    t("admin.load.btn_delete_db"),
                                    icon=fa.icon_svg("trash"),
                                    class_="btn btn-outline-danger w-100 mb-2",
                                ),
                                ui.output_ui("delete_confirm_ui"),
                            ]
                            if show_delete_database
                            else []
                        ),
                        class_="d-flex flex-column align-items-end",
                        style="min-width: 200px;",
                    ),
                    class_="d-flex gap-3 align-items-start",
                )
            ),
        ),
    )


def ingest_server(input, output, session, rv_bitacora_tick, _build_mean_year):
    # shared reactive storage
    rv_loaded = reactive.Value(None)
    rv_load_report = reactive.Value(None)  # reporte de mapeo de la carga
    rv_types = reactive.Value(None)
    rv_qc = reactive.Value(None)        # formato largo (date, variable, value, status)
    rv_flagged = reactive.Value(None)   # solo valores con status != valid
    rv_plot_all = reactive.Value(None)

    # full pipeline on file upload
    @output
    @render.ui
    @reactive.event(input.file)
    async def upload_status():
        file = req(input.file())[0]["datapath"]
        total_steps = 5

        # F1.4 (BUGS-from-CODEX.md): estado limpio ANTES de procesar —
        # una carga fallida a medias no debe dejar los pasos 2-3
        # mostrando (ni confirmando) el archivo anterior
        for rv in (rv_loaded, rv_load_report, rv_types, rv_qc,
                   rv_flagged, rv_plot_all):
            rv.set(None)

        with ui.Progress(min=0, max=total_steps) as p:
            p.set(1, message=t("admin.progress.step1"))
            try:
                if Path(file).suffix.lower() == ".parquet":
                    df, load_report = load_parquet(file)
                else:
                    df, load_report = load_csv(file)
            except ValueError as e:
                return ui.tags.div(str(e), class_="text-danger")
            rv_load_report.set(load_report)

            # F1.4: archivo sin variables canónicas o sin filas = error de
            # USUARIO — con la tabla de llegada visible (0 mapeadas /
            # 0 filas en rojo), no un error interno de pandas
            if not len(df.columns) or df.empty:
                clave = ("admin.msg.no_canonical" if not len(df.columns)
                         else "admin.msg.no_rows")
                return ui.tags.div(t(clave), class_="text-danger")

            rv_loaded.set(df)

            p.set(2, message=t("admin.progress.step2"))

            p.set(3, message=t("admin.progress.step3"))
            rv_types.set(df.dtypes.rename_axis("Column").reset_index(name="Type"))

            p.set(4, message=t("admin.progress.step4"))

            # QC no destructivo: etiqueta, nunca modifica valores
            long_qc = apply_qc(df)
            rv_qc.set(long_qc)

            # valores no válidos, para revisión en el paso 2
            rv_flagged.set(long_qc[long_qc["status"] != "valid"])

            p.set(5, message=t("admin.progress.step5"))
            rv_plot_all.set(df)

    # ── Contexto del flujo: archivo en curso (QC.md F) ───────────────
    # Un solo constructor, dos outputs: Shiny exige un id único por slot
    # de UI, así que los pasos 2 y 3 muestran cada uno su render del
    # mismo contenido.
    def _contexto_archivo():
        long_qc = rv_qc.get()
        df = rv_loaded.get()
        if long_qc is None or df is None:
            return ui.tags.div(t("admin.context.none"),
                               class_="alert alert-light py-1 px-3 mb-2 small text-muted")
        file_info = req(input.file())[0]
        pct = 100 * float((long_qc["status"] != "valid").mean())
        return ui.tags.div(
            fa.icon_svg("file-import"), " ",
            t("admin.context.file"), ": ",
            ui.tags.strong(file_info["name"]),
            " · " + t("admin.context.info", rows=f"{len(df):,}", pct=f"{pct:.1f}"),
            class_="alert alert-info py-1 px-3 mb-2 small",
        )

    @output
    @render.ui
    def ingest_context_qc():
        return _contexto_archivo()

    @output
    @render.ui
    def ingest_context_load():
        return _contexto_archivo()

    # ── Paso 3: resumen pre-confirmación y botón guardado (QC.md C) ──
    @output
    @render.ui
    def pre_ingest_summary():
        qc_df = rv_qc.get()
        if qc_df is None:
            return ui.tags.div(t("admin.load.no_file"),
                               class_="alert alert-light py-2 px-3 mb-3 text-muted")
        file_info = req(input.file())[0]
        etiquetas = qc_df["status"].value_counts()
        total = len(qc_df)
        etiquetas_str = " · ".join(
            f"{k}: {v:,} ({100 * v / total:.1f}%)" for k, v in etiquetas.items())
        filas = [
            (t("admin.report.file"), file_info["name"]),
            (t("admin.report.rows_long"), f"{total:,}"),
            (t("admin.report.data_range"),
             f"{qc_df['date'].min():%Y-%m-%d %H:%M} → {qc_df['date'].max():%Y-%m-%d %H:%M}"),
            (t("admin.report.qc_labels"), etiquetas_str),
            (t("admin.report.radiation_profile"), qc_radiation_profile),
        ]
        return ui.tags.div(
            ui.tags.div(t("admin.load.summary_header"),
                        class_="small text-uppercase text-muted fw-bold"),
            ui.tags.table(
                ui.tags.tbody(*[
                    ui.tags.tr(ui.tags.td(k, style="font-weight:bold;"),
                               ui.tags.td(v))
                    for k, v in filas
                ]),
                class_="table table-sm table-borderless w-auto mb-0",
            ),
            class_="mb-3",
        )

    @output
    @render.ui
    def btn_load_ui():
        # sin archivo cargado no hay botón: la confirmación a ciegas se
        # vuelve imposible (reemplaza la guarda a posteriori SW-7)
        if rv_qc.get() is None:
            return None
        # task button: se deshabilita EN EL CLIENTE al primer clic (el
        # server puede tardar minutos en responder durante la ingesta y
        # no alcanzaría a bloquearlo) y se rearma al terminar el flush
        return ui.input_task_button(
            "btn_load",
            t("admin.load.btn_import"),
            icon=fa.icon_svg("file-import"),
            label_busy=t("admin.load.btn_importing"),
            class_="btn btn-outline-success w-100 mb-2",
        )

    # load into DuckDB
    @output
    @render.ui
    @reactive.event(input.btn_load)
    async def load_status():
        file_info = req(input.file())[0]
        # el botón solo existe con archivo cargado (btn_load_ui); esta
        # defensa silenciosa cubre la carrera restante. OJO: req(df)
        # directo truena — un DataFrame no tiene valor de verdad
        qc_df = rv_qc.get()
        req(qc_df is not None)
        # apply_qc ya entrega el formato largo (date, variable, value, status)
        # con solo variables canónicas — sin melt, sin fugas de columnas auxiliares
        df_load = qc_df.copy()
        # las fechas ya vienen a la rejilla de minuto desde la frontera de
        # importación (F2.2): viajan como datetime hasta el INSERT.
        # Rango del ARCHIVO: fallback del evento si no se inserta nada
        fecha_ini_archivo = df_load["date"].min()
        fecha_fin_archivo = df_load["date"].max()

        # F2.3: identidad FUERTE del archivo — el nombre y el tamaño no
        # distinguen un archivo corregido de su original; el hash sí
        with open(file_info["datapath"], "rb") as fh:
            sha256 = hashlib.sha256(fh.read()).hexdigest()

        with ui.Progress(min=1, max=len(df_load)) as p:
            p.set(message=t("admin.progress.start"))
            # el context manager garantiza el cierre si la ingesta truena
            # a media transacción (DuckDB revierte el BEGIN sin COMMIT)
            with db_connection(db_name, read_only=False) as con:
                con.execute(READINGS_DDL)
                con.execute("BEGIN TRANSACTION;")
                # F2.3: ¿este CONTENIDO ya se ingirió antes (con cualquier
                # nombre)? El hash no se deja engañar por el nombre
                con.execute(BITACORA_DDL)   # idempotente (base fresca)
                previo = con.execute(
                    "SELECT timestamp, file_name FROM audit_log "
                    "WHERE event = 'ingest' AND json_extract_string(detail, '$.sha256') = ? "
                    "ORDER BY timestamp DESC LIMIT 1", [sha256],
                ).fetchone()
                antes = con.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
                # clasificación del lote ANTES de insertar (F2.1,
                # BUGS-from-CODEX.md): nuevas / idénticas / conflictos.
                # labels, conteos por variable y rango del evento
                # describen lo INSERTADO; los conflictos de valor se
                # conservan (política idempotente) pero se REPORTAN
                clasif = classify_ingest_batch(con, df_load)
                insertadas_var = clasif["rows_by_variable"]
                chunk = 10000
                for i in range(0, len(df_load), chunk):
                    c = df_load.iloc[i : i + chunk]
                    con.register("tmp", c)
                    con.execute(
                        "INSERT INTO readings (date, variable, value, status, qc_flags) "
                        "SELECT * FROM tmp ON CONFLICT DO NOTHING;"
                    )
                    p.set(
                        i + chunk,
                        message=t("admin.progress.rows",
                                  first=i + 1, last=min(i + chunk, len(df_load))),
                    )
                despues = con.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
                insertadas = int(despues - antes)
                omitidas = int(len(df_load) - insertadas)

                # rango del evento: lo INSERTADO; sin inserciones cae al
                # rango del archivo (el indicador de último ingest lo
                # formatea y no admite None)
                fecha_inicio = clasif["date_min"] or fecha_ini_archivo
                fecha_fin = clasif["date_max"] or fecha_fin_archivo

                # bitácora en la MISMA transacción (SW-8.2): la ingesta
                # y su rastro se confirman juntos
                log_event(
                    "ingest",
                    archivo=file_info["name"],
                    filas=insertadas,              # registros nuevos en readings
                    fecha_inicio=fecha_inicio,
                    fecha_fin=fecha_fin,
                    detalle={
                        "size_bytes": os.path.getsize(file_info["datapath"]),
                        "sha256": sha256,
                        # mismo contenido ingerido antes (cualquier nombre)
                        "previous_ingest": (
                            {"timestamp": str(previo[0]),
                             "file_name": previo[1]}
                            if previo else None),
                        "rows_skipped": omitidas,  # ya existían (ON CONFLICT)
                        "rows_by_variable": insertadas_var,   # solo las > 0
                        # llave existente con value/status distinto: se
                        # conservó lo existente, pero queda a la vista
                        "conflicts_by_variable": clasif["conflicts_by_variable"],
                        "load_report": rv_load_report.get(),
                        "labels": clasif["labels"],  # SOLO lo insertado
                        "qc_parameters": qc_snapshot(),
                    },
                    con=con,
                )
                con.execute("COMMIT;")

            rv_bitacora_tick.set(rv_bitacora_tick.get() + 1)

            p.set(len(df_load), message=t("admin.progress.mean_year"))
            await asyncio.to_thread(_build_mean_year)

        etiquetas_str = " · ".join(
            f"{k}: {v:,}" for k, v in clasif["labels"].items()) or "—"
        conflictos_str = " · ".join(
            f"{v}: {n:,}"
            for v, n in clasif["conflicts_by_variable"].items()) or "—"
        filas_reporte = [
            (t("admin.report.inserted"), f"{insertadas:,}"),
            (t("admin.report.by_variable"),
             " · ".join(f"{v}: {n:,}" for v, n in insertadas_var.items())
             or "—"),
            (t("admin.report.skipped"), f"{omitidas:,}"),
            (t("admin.report.conflicts"), conflictos_str),
            (t("admin.report.data_range"),
             f"{fecha_inicio:%Y-%m-%d %H:%M} → {fecha_fin:%Y-%m-%d %H:%M}"),
            (t("admin.report.qc_labels"), etiquetas_str),
        ]
        if previo:
            filas_reporte.append(
                (t("admin.report.already_ingested"),
                 f"{previo[0]:%Y-%m-%d %H:%M} · {previo[1]}"))
        return ui.tags.div(
            ui.tags.div(t("admin.report.done"),
                        class_="text-success fw-bold mb-2"),
            ui.tags.table(
                ui.tags.tbody(*[
                    ui.tags.tr(ui.tags.td(k, style="font-weight:bold;"),
                               ui.tags.td(v))
                    for k, v in filas_reporte
                ]),
                class_="table table-sm table-borderless w-auto mb-0",
            ),
        )

    # ── Delete database: two-step confirmation ──────────────────
    rv_delete_pending = reactive.Value(False)
    rv_delete_message = reactive.Value(None)

    @reactive.Effect
    @reactive.event(input.btn_delete)
    def _on_btn_delete():
        db_path = db_name
        if not os.path.exists(db_path):
            rv_delete_message.set(
                ui.tags.div(t("admin.notify.db_not_found"), class_="text-warning")
            )
            rv_delete_pending.set(False)
            return
        rv_delete_pending.set(True)
        rv_delete_message.set(
            ui.tags.div(
                t("admin.delete.warning"),
                class_="text-danger",
            )
        )

    @output
    @render.ui
    def delete_status():
        return rv_delete_message.get()

    @output
    @render.ui
    def delete_confirm_ui():
        if not rv_delete_pending.get():
            return None
        # task button: se bloquea en el cliente al primer clic y muestra
        # el estado ocupado — sin doble borrado por doble clic
        return ui.input_task_button(
            "btn_delete_confirm",
            t("admin.delete.btn_confirm"),
            icon=fa.icon_svg("triangle-exclamation"),
            label_busy=t("admin.delete.btn_busy"),
            class_="btn btn-danger w-100",
        )

    @reactive.Effect
    @reactive.event(input.btn_delete_confirm)
    def _do_delete_database():
        db_path = db_name
        if not os.path.exists(db_path):
            rv_delete_pending.set(False)
            rv_delete_message.set(None)
            ui.notification_show(t("admin.notify.db_not_found"), type="warning")
            return
        try:
            os.remove(db_path)
        except PermissionError:
            rv_delete_pending.set(False)
            rv_delete_message.set(None)
            ui.notification_show(
                t("admin.notify.db_locked"),
                type="error",
            )
            return
        except Exception as e:
            rv_delete_pending.set(False)
            rv_delete_message.set(None)
            ui.notification_show(t("admin.notify.db_delete_error", error=e), type="error")
            return

        # el derivado muere con la base (SW-8.3): si sobreviviera, las
        # pestañas FV/Statistics seguirían mostrando datos de una base
        # que ya no existe
        try:
            os.remove(mean_year_name)
        except FileNotFoundError:
            pass

        rv_delete_pending.set(False)
        rv_delete_message.set(None)
        ui.notification_show(t("admin.notify.db_deleted"), type="warning")

    # render outputs
    # @render_plotly
    # def plot_plotly():

    @output
    @render.plot(bbox_inches=None)
    def missingno_plot_imported():
        df = rv_loaded.get()  # DataFrame cargado reactivo
        if df is None:
            return None
        return plot_missingno(df)

    # ── Paso 2: serie temporal etiquetada (QC.md E) ──────────────────
    @output
    @render.ui
    def qc_var_selector():
        long_qc = rv_qc.get()
        if long_qc is None:
            return None
        vars_ = sorted(long_qc["variable"].unique())
        # default: la variable con más etiquetas — ahí vive la decisión
        flagged = rv_flagged.get()
        default = (flagged["variable"].value_counts().idxmax()
                   if flagged is not None and len(flagged) else vars_[0])
        return ui.input_select("qc_plot_var", None,
                               choices=vars_, selected=default, width="12rem")

    @output
    @render.plot(bbox_inches=None)
    def qc_series_plot():
        long_qc = rv_qc.get()
        if long_qc is None:
            return None
        return plot_qc_series(long_qc, req(input.qc_plot_var()))

    @render.data_frame
    def qc_summary():
        long_qc = rv_qc.get()
        if long_qc is None:
            return None
        return (
            long_qc.groupby(["variable", "status"])
            .size()
            .unstack(fill_value=0)
            .reset_index()
        )

    @output
    @render.ui
    def column_selector():
        df = rv_plot_all.get()
        if df is None:
            return None
        cols = list(df.columns)
        return ui.input_radio_buttons(
            id="plot_columns",
            label=t("admin.upload.columns"),
            choices=cols,
            selected=cols[0] if cols else None,
            inline = True
        )

    @output
    @render.plot(bbox_inches=None)
    def plot_all_matplotlib():
        df = rv_plot_all.get()  # DataFrame cargado reactivo
        if df is None:
            return None
        col = input.plot_columns()
        cols = [col] if col else list(df.columns)
        return plot_all(df, cols)

    @render.data_frame
    def df_types():
        return rv_types.get()

    # ── Plantillas de datos y reporte de mapeo (Step 1) ──────────────
    @render.download(filename="plantilla-climalab.csv", media_type="text/csv")
    def dl_template_csv():
        yield template_csv()

    @render.download(filename="plantilla-climalab.parquet",
                     media_type="application/x-parquet")
    def dl_template_parquet():
        yield template_parquet()

    @render.ui
    def table_tests():
        # Tabla única de llegada (QC.md, Parte D): semáforo + reporte de
        # mapeo fusionados. Mide si el archivo honró la plantilla, a partir
        # de las señales del archivo crudo que load_csv/load_parquet
        # reportan (no del df ya normalizado, que las volvería tautológicas).
        rep = rv_load_report.get()
        if rep is None:
            return None

        # Verde = limpio · gris = informativo (comportamiento normal del cargador
        # tolerante) · rojo = falla real. Las etiquetas nombran la métrica; el
        # detalle da el número.
        def _fila(label, ok, detail, error=False):
            if ok:
                icon, color = "circle-check", "text-success"
            elif error:
                icon, color = "circle-exclamation", "text-danger"
            else:
                icon, color = "circle-info", "text-secondary"
            return ui.tags.tr(
                ui.tags.td(label, style="text-align:left;"),
                ui.tags.td(fa.icon_svg(icon).add_class(color),
                           style="text-align:center;"),
                ui.tags.td(detail, class_="text-muted small"),
            )

        bad_ts = rep.get("bad_timestamps", 0)
        coerced = rep.get("coerced", {})
        dups = rep.get("dropped_duplicates", 0)
        n_rows = rep.get("n_rows", 0)
        rows = [
            _fila(t("admin.report.loaded"), n_rows > 0,
                  t("admin.check.rows", n=f"{n_rows:,}"), error=True),
            _fila(t("admin.report.mapped"), len(rep["mapped"]) > 0,
                  str(len(rep["mapped"])), error=True),
            _fila(t("admin.report.missing"), not rep["missing"],
                  ", ".join(rep["missing"]) or "—"),
            _fila(t("admin.report.ignored"), not rep["ignored"],
                  ", ".join(rep["ignored"]) or "—"),
            _fila(t("admin.check.bad_ts"), bad_ts == 0,
                  t("admin.check.discarded", n=f"{bad_ts:,}")),
            # guarda anti-basura: descarte esperado, nunca mudo (gris si hay)
            _fila(t("admin.check.pre_min_year", year=min_year),
                  rep.get("dropped_pre_min_year", 0) == 0,
                  t("admin.check.discarded",
                    n=f"{rep.get('dropped_pre_min_year', 0):,}")),
            _fila(t("admin.check.coerced"), not coerced,
                  (", ".join(f"{k}: {v}" for k, v in coerced.items()) + " → NaN")
                  if coerced else "0 → NaN"),
            _fila(t("admin.check.dups"), dups == 0,
                  t("admin.check.removed", n=f"{dups:,}")),
        ]
        if "wrong_dtype" in rep:   # solo Parquet
            wd = rep["wrong_dtype"]
            rows.append(_fila(t("admin.check.dtypes"), not wd,
                              ", ".join(wd) if wd else t("admin.check.all_numeric"),
                              error=True))
        return ui.tags.table(
            ui.tags.thead(
                ui.tags.tr(
                    ui.tags.th(t("admin.check.header"), style="text-align:left;"),
                    ui.tags.th("", style="text-align:center;"),
                    ui.tags.th(t("common.table.detail")),
                )
            ),
            ui.tags.tbody(*rows),
            class_="table table-sm table-striped w-auto",
        )

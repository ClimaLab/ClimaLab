"""Panel de auditoría del Admin: bitácora (audit_log) y exports.
"""
import pandas as pd
import faicons as fa
import logging
import json
import io
import pyarrow as pa
import pyarrow.parquet as pq
from shiny import render, ui, reactive
from utils.data_importing import load_parquet
from utils.bitacora import last_ingest, read_bitacora
from utils.config import db_name, QC_TESTS
from utils.db_helpers import db_connection
from utils.i18n import t

log = logging.getLogger(__name__)


def panel_bitacora():
    return ui.nav_panel(
        t("admin.nav.log"),
        ui.layout_columns(
            ui.card(
                ui.card_header(t("admin.log.header")),
                ui.input_select(
                    "bitacora_filtro", t("admin.log.event"),
                    # valores = eventos tal como se guardan en la bitácora
                    choices={
                        "all": t("admin.event.all"),
                        "ingest": t("admin.event.ingest"),
                        "manual-labeling": t("admin.event.manual_label"),
                        "data-deletion": t("admin.event.delete"),
                    },
                    selected="all", width="220px",
                ),
                ui.output_data_frame("bitacora_tabla"),
                full_screen=True,
            ),
            ui.card(
                ui.card_header(t("admin.log.detail_header")),
                ui.output_ui("bitacora_detalle"),
            ),
            col_widths=[7, 5],
        ),
    )


def panel_export():
    return ui.nav_panel(
        t("admin.nav.export"),
        ui.card(
            ui.card_header(t("admin.export.header")),
            ui.card_body(
                ui.layout_column_wrap(
                    ui.div(
                        ui.tags.p(
                            t("admin.export.help"),
                            class_="text-muted",
                        ),
                        class_="flex-grow-1",
                    ),
                    ui.div(
                        ui.download_button(
                            "export_database_raw",
                            t("admin.export.btn_raw"),
                            icon=fa.icon_svg("file-export"),
                            class_="btn btn-outline-success w-100 mb-2",
                        ),
                        ui.download_button(
                            "export_database_full",
                            t("admin.export.btn_full"),
                            icon=fa.icon_svg("file-export"),
                            class_="btn btn-outline-secondary w-100 mb-2",
                        ),
                        class_="d-flex flex-column align-items-end",
                        style="min-width: 200px;",
                    ),
                    class_="d-flex gap-3 align-items-start",
                )
            ),
        ),
    )


def audit_server(input, output, session, rv_bitacora_tick):
    # ── Bitácora: indicador de estado y pestaña ──────────────────────
    @output
    @render.ui
    def estado_ingesta():
        _ = rv_bitacora_tick.get()
        li = last_ingest()
        if li is None:
            return ui.tags.div(
                t("admin.ingest.none"),
                class_="alert alert-light py-2 px-3 mb-3 text-muted",
            )
        return ui.tags.div(
            ui.tags.div(t("admin.ingest.last"), class_="small text-uppercase text-muted fw-bold"),
            ui.tags.div(fa.icon_svg("file-import"), " ", ui.tags.strong(li["file_name"])),
            ui.tags.div(
                t("admin.ingest.meta",
                  ts=f"{li['timestamp']:%d %b %Y, %H:%M}",
                  end=f"{li['end_date']:%Y-%m-%d %H:%M}"),
                class_="small text-muted",
            ),
            class_="alert alert-info py-2 px-3 mb-3",
        )

    rv_bitacora_df = reactive.Value(None)  # df alineado con la vista, para el detalle

    @render.data_frame
    def bitacora_tabla():
        _ = rv_bitacora_tick.get()
        filtro = input.bitacora_filtro()
        df = read_bitacora(evento=None if filtro == "all" else filtro)
        rv_bitacora_df.set(df)
        if df.empty:
            return render.DataGrid(pd.DataFrame({"info": [t("admin.log.empty")]}))
        vista = df[["timestamp", "event", "file_name", "rows",
                    "start_date", "end_date", "resumen"]].copy()
        for c in ("timestamp", "start_date", "end_date"):
            vista[c] = pd.to_datetime(vista[c]).dt.strftime("%Y-%m-%d %H:%M")
        return render.DataGrid(vista, selection_mode="row")

    @output
    @render.ui
    def bitacora_detalle():
        df = rv_bitacora_df.get()
        try:
            rows = bitacora_tabla.cell_selection()["rows"]
        except Exception:
            rows = ()
        if df is None or df.empty or not rows:
            return ui.tags.p(t("admin.log.pick_row"),
                             class_="text-muted")
        detalle = json.loads(df.iloc[rows[0]]["detail"] or "{}")
        # llaves simples como tabla; estructuras anidadas (mapeo, parámetros
        # de QC) como JSON legible colapsable
        simples, anidados = {}, {}
        for k, v in detalle.items():
            (anidados if isinstance(v, (dict, list)) else simples)[k] = v
        elems = [ui.tags.table(ui.tags.tbody(*[
            ui.tags.tr(ui.tags.td(k, style="font-weight:bold;"), ui.tags.td(str(v)))
            for k, v in simples.items()
        ]), class_="table table-sm table-borderless w-auto mb-2")]
        for k, v in anidados.items():
            elems.append(ui.tags.details(
                ui.tags.summary(k),
                ui.tags.pre(json.dumps(v, indent=2, ensure_ascii=False),
                            style="font-size:0.8em;"),
            ))
        return ui.tags.div(*elems)

    @output
    @render.download(
        filename="ClimaLab_raw.parquet", media_type="application/x-parquet"
    )
    def export_database_raw():
        # Export crudo re-ingestable: formato ancho (contrato de load_parquet),
        # todos los valores sin filtrar por status y sin noche⇒0; al re-subirlo
        # el QC se vuelve a aplicar y reconstruye la tabla readings
        with db_connection(db_name) as con:
            df = (
                con.execute(
                    "SELECT date, variable, value FROM readings ORDER BY date"
                )
                .fetchdf()
                .pivot(index="date", columns="variable", values="value")
            )

        with io.BytesIO() as buf:
            df.to_parquet(buf, index=True, engine="pyarrow")
            buf.seek(0)
            yield buf.getvalue()

    @output
    @render.download(
        filename="ClimaLab_full.parquet", media_type="application/x-parquet"
    )
    def export_database_full():
        # Export de auditoría: largo con veredicto (status) y procedencia
        # (qc_flags). El diccionario de bits viaja DENTRO del archivo como
        # metadatos CF (flag_masks/flag_meanings) sobre la columna
        # qc_flags: quien descargue puede decodificar sin leer el código.
        with db_connection(db_name) as con:
            df = con.execute(
                "SELECT date, variable, value, "
                "COALESCE(status, 'valid') AS status, "
                "COALESCE(qc_flags, 0) AS qc_flags "
                "FROM readings ORDER BY date"
            ).fetchdf()

        table = pa.Table.from_pandas(df, preserve_index=False)
        i = table.schema.get_field_index("qc_flags")
        campo = table.schema.field(i).with_metadata({
            # CF Conventions: masks y meanings alineados por posición
            # (el orden del dict QC_TESTS ES el orden de bits)
            "flag_masks": " ".join(str(b) for b in QC_TESTS.values()),
            "flag_meanings": " ".join(QC_TESTS),
        })
        table = table.cast(table.schema.set(i, campo))

        with io.BytesIO() as buf:
            pq.write_table(table, buf)
            buf.seek(0)
            yield buf.getvalue()

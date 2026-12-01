from shiny import ui
import pandas as pd
from utils import config
from utils.config import mean_year_name
from utils.db import date_range_safe
from utils.i18n import t
from shinywidgets import output_widget


def panel_explorer():
    # defaults seguros (sin cargar datos); el server los refresca por sesión
    min_date_dt, max_date_dt = date_range_safe()
    start_last_year_dt = max(
        max_date_dt - pd.DateOffset(days=120) + pd.Timedelta(days=1),
        min_date_dt,
    )

    return ui.nav_panel(
        t("explorer.nav.explore"),
        ui.input_date_range(
            "fechas",
            t("explorer.input.dates"),
            start=str(start_last_year_dt.date()),
            end=str(max_date_dt.date()),
            min=str(min_date_dt.date()),
            max=str(max_date_dt.date()),
            language=config.language,
            separator=t("common.dates.separator"),
        ),
        ui.hr(),
        # leyenda reactiva: se renderiza por sesión en explorer_server
        ui.output_ui("info_rango_explorer"),
        ui.hr(),
        ui.output_plot("plot_explorer"),
    )


def panel_download():
    # defaults seguros (sin cargar datos); el server los refresca por sesión
    min_date_dt, max_date_dt = date_range_safe()
    start_last_year_dt = max(
        max_date_dt - pd.DateOffset(days=120) + pd.Timedelta(days=1),
        min_date_dt,
    )

    return ui.nav_panel(
        t("explorer.nav.download"),
        ui.input_date_range(
            "fechas_descarga",
            t("explorer.input.dates"),
            start=str(start_last_year_dt.date()),
            end=str(max_date_dt.date()),
            min=str(min_date_dt.date()),
            max=str(max_date_dt.date()),
            language=config.language,
            separator=t("common.dates.separator"),
        ),
        ui.hr(),
        # leyenda reactiva: se renderiza por sesión en explorer_server
        ui.output_ui("info_rango_descarga"),
        ui.hr(),
        ui.div(
            ui.download_button(
                "dl_parquet",
                t("explorer.btn.dl_parquet"),
            ),
            ui.download_button(
                "dl_csv",
                t("explorer.btn.dl_csv"),
            ),
            ui.tooltip(
                ui.download_button(
                    "dl_parquet_status",
                    t("explorer.btn.dl_status"),
                    class_="btn-warning",
                ),
                t("explorer.tooltip.dl_status"),
                placement="bottom",
            ),
            class_="d-flex justify-content-center gap-1",
        ),
        # cobertura útil del rango elegido (SW-6c), reactiva a
        # fechas_descarga — "¿qué va a traer mi descarga?": el resumen de
        # texto SIEMPRE; el heatmap solo si config.show_coverage_heatmap
        ui.hr(),
        ui.output_ui("coverage_resumen_descarga"),
        *([output_widget("coverage_explorer")]
          if config.show_coverage_heatmap else []),
        ui.div(
            ui.popover(
                ui.input_action_button("btn_info_cobertura",
                                       t("common.btn.info"), size="sm"),
                ui.HTML(t("explorer.coverage.info_html")),
                title=t("explorer.coverage.info_title"),
                id="popover_info_cobertura",
                placement="top",
                # trigger "focus": se cierra al hacer clic en cualquier
                # otro lado (popover "dismissible" de Bootstrap)
                options={"trigger": "focus"},
            ),
            class_="text-center mt-1",
        ),
    )


def panel_statistics():
    return ui.nav_panel(
        t("explorer.nav.statistics"),
        ui.p(t("common.note.mean_year"), class_="text-muted mt-2"),
        ui.output_ui("note_mean_year_years"),
        # el año promedio completo, con los años de registro de cada celda
        ui.div(
            ui.tooltip(
                ui.download_button(
                    "dl_mean_year",
                    t("explorer.btn.dl_mean_year"),
                ),
                t("explorer.tooltip.dl_mean_year"),
                placement="bottom",
            ),
            class_="d-flex justify-content-center mb-2",
        ),
        output_widget("plot_mean_year"),
    )

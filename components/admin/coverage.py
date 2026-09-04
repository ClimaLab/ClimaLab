"""Panel de cobertura del Admin: heatmap de la base completa.
"""
import plotly.graph_objects as go
from shiny import ui, reactive
from shinywidgets import render_widget, output_widget
from utils.coverage import daily_coverage, coverage_heatmap, aggregate_coverage
from utils.i18n import t


def panel_coverage():
    return ui.nav_panel(
        t("admin.nav.coverage"),
        ui.card(
            ui.card_header(t("admin.coverage.header")),
            ui.tags.p(
                t("admin.coverage.help"),
                class_="text-muted",
            ),
            ui.input_radio_buttons(
                "cobertura_gran", None,
                choices={"dia": t("common.time.day"),
                         "semana": t("common.time.week"),
                         "mes": t("common.time.month")},
                selected="dia", inline=True,
            ),
            output_widget("cobertura_heatmap"),
            full_screen=True,
        ),
    )


def coverage_server(input, output, session, rv_bitacora_tick):
    # ── Cobertura: heatmap de la base completa ───────────────────────
    @reactive.calc
    def _matriz_cobertura():
        _ = rv_bitacora_tick.get()   # se refresca tras ingestas/borrados
        # métrica única: ÚTIL (mediciones usables contra la cadencia
        # propia de cada variable; decisión del operador 2026-07-15)
        return daily_coverage()

    @render_widget
    def cobertura_heatmap():
        matriz = _matriz_cobertura()
        if matriz.empty:
            return go.Figure().update_layout(
                title=t("admin.coverage.empty"))
        return coverage_heatmap(
            aggregate_coverage(matriz, input.cobertura_gran()))

from shiny import App, ui, render, reactive
from shinywidgets import output_widget
from utils.config import latitude, longitude, gmt
from utils.i18n import t
gmt_default = gmt



sun_path_ui = ui.page_fluid(
    ui.h2(t("sunpath.title")),
    ui.layout_sidebar(
        ui.sidebar(
            ui.div(
            ui.input_numeric("lat", t("sunpath.input.lat"), value=latitude, update_on='blur'),
            ui.tags.small(t("sunpath.hint.lat"), style='color:gray;')),
            ui.div(
            ui.input_numeric("lon", t("sunpath.input.lon"), value=longitude, update_on='blur'),
            ui.tags.small(t("sunpath.hint.lon"), style='color: gray;')),
            ui.input_radio_buttons("horario", t("sunpath.input.time_mode"), {
                "civil": t("sunpath.option.civil"),
                "solar": t("sunpath.option.solar")
            }, selected="civil"),
            ui.panel_conditional(
                "input.horario == 'civil'",
                ui.tags.small(
                    f'{t("sunpath.input.gmt_offset")} {gmt_default:+g}',
                    style='color: gray;',
                ),
            ),
            ui.input_radio_buttons(
                "tipo_graf",
                t("sunpath.input.plot_type"),
                choices={
                    "cartesian": t("sunpath.option.cartesian"),
                    "polar": t("sunpath.option.polar"),
                },
                selected="cartesian",
            ),
            # ui.input_checkbox("ver_tabla_check", "Mostrar tabla de datos", False),
            # ui.download_button("descargar_datos", "📥 Descargar datos")
        ),
        ui.card(
            output_widget("grafico_activo"),
            full_screen=True,
        )
    ),
    # ui.div(
    # )
)

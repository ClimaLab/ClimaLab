from shiny import ui
from shinywidgets import output_widget
from utils.i18n import t

# Los selectores de año arrancan vacíos y el server los llena por sesión
# con los años que tienen datos — nada se carga a import-time.

_comfort_tabs = ui.navset_tab(
    ui.nav_panel(
        t("comfort.nav.temperature"),
        ui.layout_sidebar(
            ui.sidebar(
                # choices por sesión con los años que tienen datos (server)
                ui.input_select("anio_confort", t("common.input.year"), choices=[]),
                # sin selector de líneas: se calculan todas las series y la
                # leyenda de plotly activa/desactiva cada banda
                ui.input_task_button("btn_calcular_confort", t("common.btn.calculate"), label_busy=t("common.btn.calculating"), class_="btn-primary"),
                # abre un modal (ver thermal_comfort_server)
                ui.input_action_button("btn_info_confort_1", t("common.btn.info")),
                open="open"
            ),
            ui.card(
                output_widget("plotly_plot"),
                full_screen=True,
            )
        )
    ),
    ui.nav_panel(
        t("comfort.nav.ddh"),
        ui.layout_sidebar(
            ui.sidebar(
                # choices por sesión con los años que tienen datos (server)
                ui.input_select("anio_ddh", t("common.input.year"), choices=[]),
                ui.input_radio_buttons("modelo_ddh", t("comfort.input.model"), {"Morillon": "Morillón", "ASHRAE_55": "ASHRAE 55"}),
                ui.input_task_button("btn_calcular_ddh", t("common.btn.calculate"), label_busy=t("common.btn.calculating"), class_="btn-primary"),
                # abre un modal (ver thermal_comfort_server)
                ui.input_action_button("btn_info_confort_2", t("common.btn.info")),
                open="open"
            ),
            ui.card(
                ui.output_plot("ddh_plot"),
                full_screen=True,
            )
        )
    ),
    ui.nav_panel(
        t("comfort.nav.heatmap"),
        ui.layout_sidebar(
            ui.sidebar(
                # choices por sesión con los años que tienen datos (server)
                ui.input_select("anio_heatmap", t("common.input.year"), choices=[]),
                ui.input_task_button("btn_calcular_heatmap", t("common.btn.calculate"), label_busy=t("common.btn.calculating"), class_="btn-primary"),
                # abre un modal (ver thermal_comfort_server)
                ui.input_action_button("btn_info_confort_3", t("common.btn.info")),
                open="open"
            ),
            ui.card(
                output_widget("heatmap_plot"),
                full_screen=True,
            )
        )
    ),
    ui.nav_panel(
        t("comfort.nav.utci"),
        ui.layout_sidebar(
            ui.sidebar(
                # choices por sesión con los años que tienen datos (server)
                ui.input_select("anio_utci", t("common.input.year"), choices=[]),
                ui.input_radio_buttons(
                    "utci_exposicion", None,
                    choices={"sombra": t("comfort.utci.shade"), "sol": t("comfort.utci.sun")},
                    selected="sombra", inline=True,
                ),
                ui.input_task_button("btn_calcular_utci", t("common.btn.calculate"), label_busy=t("common.btn.calculating"), class_="btn-primary"),
                # abre un modal (ver thermal_comfort_server): el contenido es
                # largo para un popover y el modal se cierra con clic fuera
                ui.input_action_button("btn_info_confort_4", t("common.btn.info")),
                open="open"
            ),
            ui.card(
                ui.output_plot("utci_plot"),
                full_screen=True,
            )
        )
    ),
)

# etiqueta de procedencia: confort calcula sobre AÑOS OBSERVADOS de la
# estación, no sobre el año climatológico promedio (a diferencia de
# FV/Statistics — ver common.note.mean_year)
thermal_comfort_ui = ui.page_fluid(
    ui.p(t("common.note.observed_years"), class_="text-muted mt-2"),
    _comfort_tabs,
)

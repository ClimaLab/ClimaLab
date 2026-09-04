from shiny import App, ui
import shinyswatch

from utils.config import name, enabled_tools
from utils.i18n import t

from components.explorer.ui import panel_download, panel_explorer, panel_statistics
from components.tools_registry import resolve_tools
from components.explorer.server import explorer_server


def build_app_ui(tool_names):
    """UI del Explorer con las herramientas indicadas (registro SW-1)."""
    tools = resolve_tools(tool_names)
    panels = [
        ui.nav_panel(
            name,
            ui.navset_card_tab(
                panel_download(),
                panel_explorer(),
                panel_statistics(),
                id="climalab_subtabs",
            ),
        ),
    ]
    if tools:
        panels.append(
            ui.nav_panel(
                t("app.nav.tools"),
                ui.navset_card_tab(
                    *[panel() for _, panel, _ in tools],
                    id="herramientas",
                ),
            )
        )
    return ui.page_fillable(
        ui.navset_card_tab(*panels),
        theme=shinyswatch.theme.spacelab,
    )


def server(input, output, session):
    # el Explorer es SOLO lector: ningún DDL ni conexión de escritura
    # (SW-13 — antes cada sesión abría escritura para una migración)
    explorer_server(input, output, session)
    for _, _, server_loader in resolve_tools(enabled_tools):
        server_loader()(input, output, session)


app = App(build_app_ui(enabled_tools), server, debug=False)

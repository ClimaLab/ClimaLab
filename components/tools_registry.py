"""Nav panels para app_explorer.py (herramientas).

Los imports de UI son diferidos para que app_admin.py pueda cargar sin tocar
estos módulos.
"""
from shiny import ui

from utils.i18n import t


def panel_sunpath():
    from components.tools.sun_path_ui import sun_path_ui
    return ui.nav_panel(t("tools.nav.sunpath"), sun_path_ui, value="sunpath")


def panel_pv():
    from components.tools.pv_calc_ui import pv_calc_ui
    return ui.nav_panel(t("tools.nav.pv"), pv_calc_ui, value="pv")


def panel_comfort():
    from components.tools.thermal_comfort_ui import thermal_comfort_ui
    return ui.nav_panel(t("tools.nav.comfort"), thermal_comfort_ui, value="comfort")


def server_sunpath():
    from components.tools.sun_path_server import sun_path_server
    return sun_path_server


def server_pv():
    from components.tools.pv_calc_server import pv_calc_server
    return pv_calc_server


def server_comfort():
    from components.tools.thermal_comfort_server import thermal_comfort_server
    return thermal_comfort_server


# Registro declarativo: nombre lógico -> (constructor del nav panel, loader
# del server).  Agregar una herramienta = crear la tripleta
# components/<tool>_ui.py + components/<tool>_server.py + utils/<tool>.py
# y una línea aquí; activarla/desactivarla se decide en config.enabled_tools.
TOOLS = {
    "sunpath": (panel_sunpath, server_sunpath),
    "pv":      (panel_pv,      server_pv),
    "comfort": (panel_comfort, server_comfort),
}


def resolve_tools(names):
    """Valida `names` contra TOOLS; regresa [(nombre, panel_fn, server_loader)]."""
    unknown = [n for n in names if n not in TOOLS]
    if unknown:
        raise ValueError(
            f"Unknown tools {unknown} in enabled_tools/CLIMALAB_TOOLS; "
            f"available: {sorted(TOOLS)}"
        )
    return [(n, *TOOLS[n]) for n in names]

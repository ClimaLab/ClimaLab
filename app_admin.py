from shiny import App, ui
import faicons as fa

from utils.config import db_name, name
from utils.db_helpers import ensure_bitacora_table
from utils.i18n import t
from components.admin.audit import panel_bitacora, panel_export
from components.admin.coverage import panel_coverage
from components.admin.curation import panel_admin_database
from components.admin.ingest import (
    panel_upload_file,
    panel_qc_review,
    panel_load_database,
)
from components.admin.server import admin_server


# DDL al arrancar el PROCESO Admin (único rol de escritura): una vez, no
# por sesión (SW-13). Si falla (base bloqueada/corrupta) el arranque debe
# abortar — un Admin sin bitácora no debe servir ingestas. La tabla
# readings la crea la primera ingesta; no hay migraciones: pre-v1.0 los
# cambios de esquema se resuelven reconstruyendo desde los crudos.
ensure_bitacora_table(db_name)


# ui definition
app_ui = ui.page_fluid(
    ui.page_navbar(
        ui.nav_spacer(),
        ui.nav_panel(
            t("admin.nav.ingest"),
            ui.navset_card_tab(
                panel_upload_file(),
                panel_qc_review(),
                panel_load_database(),
                id="ingesta_subtabs",
            ),
        ),
        ui.nav_panel(
            t("admin.nav.database"),
            ui.navset_card_tab(
                panel_bitacora(),
                panel_admin_database(),
                panel_coverage(),
                panel_export(),
                id="base_subtabs",
            ),
        ),
        ui.nav_control(
            ui.input_action_button(
                id="info_icon",
                label=None,
                icon=fa.icon_svg("circle-info"),
                class_=("btn " "d-flex align-items-center " "border-0 p-3 "),
                title=t("admin.nav.docs"),
            )
        ),
        title=name + " Admin",
    )
)


def server(input, output, session):
    admin_server(input, output, session)


# instantiate app
app = App(app_ui, server, debug=False)

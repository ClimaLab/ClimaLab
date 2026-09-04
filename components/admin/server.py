"""Server del Admin: estado compartido + composición de paneles (SW-24 T4).

Cada panel vive en su módulo (ingest / curation / audit / coverage) con
su UI y su reactividad; aquí solo se crea el estado que COMPARTEN y se
compone la app. Regla: si dos paneles necesitan el mismo objeto, se crea
aquí y se pasa explícito — nunca importándose entre sí.
"""
from shiny import Inputs, Outputs, Session, reactive

from components.admin.audit import audit_server
from components.admin.coverage import coverage_server
from components.admin.curation import curation_server
from components.admin.docs import info_modal
from components.admin.ingest import ingest_server
from utils.mean_year import build_mean_year


def admin_server(input: Inputs, output: Outputs, session: Session):
    # tick reactivo compartido: se incrementa tras cada evento de
    # bitácora (ingesta, etiquetado, borrado) para refrescar el
    # indicador y la pestaña de bitácora sin reiniciar la app
    rv_bitacora_tick = reactive.Value(0)

    def _build_mean_year():
        """Compute and save the mean year parquet. Returns the output path.

        Regla: TODA mutación de `readings` (ingesta, etiquetado manual,
        borrado) debe terminar llamando esta
        función — el parquet es un derivado y no puede quedar desfasado
        de la base. El constructor vive en utils/mean_year.py (lo
        comparte scripts/build_demo_db.py).
        """
        return build_mean_year()

    @reactive.Effect
    @reactive.event(input.info_icon)
    def _():
        info_modal()

    ingest_server(input, output, session, rv_bitacora_tick, _build_mean_year)
    curation_server(input, output, session, rv_bitacora_tick, _build_mean_year)
    audit_server(input, output, session, rv_bitacora_tick)
    coverage_server(input, output, session, rv_bitacora_tick)

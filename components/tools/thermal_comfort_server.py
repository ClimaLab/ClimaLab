from shiny import reactive, render, req, ui
from shinywidgets import render_plotly
from utils.db import query_valid, years_coverage
from utils.i18n import t
from utils.thermal_comfort import (
    plot_utci,
    plot_heatmap_zona_confort_Morillon,
    plot_confort_adaptativo,
    graficar_DDH,
)



def thermal_comfort_server(input, output, session):
    @reactive.effect
    def _refrescar_selectores_anio():
        # una vez por sesión: solo años con datos, ⚠ si la cobertura es
        # < 80%; por defecto el año completo más reciente
        coberturas = years_coverage()
        if not coberturas:
            return
        choices = {
            str(anio): (f"{anio} ⚠ ({cob:.0%})" if cob < 0.8 else str(anio))
            for anio, cob in sorted(coberturas.items(), reverse=True)
        }
        completos = [a for a, cob in coberturas.items() if cob >= 0.8]
        seleccion = str(max(completos) if completos else max(coberturas))
        for selector in ("anio_confort", "anio_ddh", "anio_heatmap",
                         "anio_utci"):
            ui.update_select(selector, choices=choices, selected=seleccion)

    # cache por año y por sesión: la historia completa tardaba ~11 s en
    # cargar (5.6 M filas) para usar solo el año graficado; un año < 1 s.
    # Tope de años retenidos para no acumular memoria si se pasean por
    # la historia (cada año pesa ~30 MB en memoria).
    _datos_por_anio = {}
    _MAX_ANIOS_CACHE = 3

    def _datos_anio(anio):
        """Variables de confort del año (dni/dhi/ghi: UTCI al sol), más
        diciembre previo como calentamiento de la media móvil ASHRAE."""
        if anio not in _datos_por_anio:
            if len(_datos_por_anio) >= _MAX_ANIOS_CACHE:
                _datos_por_anio.pop(next(iter(_datos_por_anio)))
            _datos_por_anio[anio] = query_valid(
                variables=["tdb", "ws", "rh", "dni", "dhi", "ghi"],
                fechas=(f"{anio - 1}-12-01", f"{anio}-12-31"))
        return _datos_por_anio[anio]

    def _anio_o_aviso(valor):
        # selector de año vacío = base sin datos: avisar en vez de callar
        # (SW-7 — antes el req() silencioso dejaba el panel en blanco)
        if not valor:
            ui.notification_show(t("common.msg.no_data_db"), type="warning")
            req(False)
        return int(valor)

    @output
    @render_plotly
    @reactive.event(input.btn_calcular_confort)
    def plotly_plot():
        # todas las series se calculan; la leyenda de plotly es el
        # selector (sustituyó a los checkboxes). render_plotly manda solo
        # el JSON de la figura (antes: ui.HTML(fig.to_html()) ≈ 3 MB)
        anio = _anio_o_aviso(input.anio_confort())
        return plot_confort_adaptativo(_datos_anio(anio),
                                       inicio=f"{anio}-01-01",
                                       fin=f"{anio}-12-31")

    @output
    @render.plot
    @reactive.event(input.btn_calcular_ddh)
    def ddh_plot():
        anio = _anio_o_aviso(input.anio_ddh())
        return graficar_DDH(f"{anio}-01-01", f"{anio}-12-31",
                            input.modelo_ddh(), _datos_anio(anio))

    @output
    @render_plotly
    @reactive.event(input.btn_calcular_heatmap)
    def heatmap_plot():
        anio = _anio_o_aviso(input.anio_heatmap())
        return plot_heatmap_zona_confort_Morillon([anio], _datos_anio(anio))

    @reactive.effect
    @reactive.event(input.btn_info_confort_1)
    def _info_confort():
        ui.modal_show(ui.modal(
            ui.markdown(t("comfort.modal.adaptive_md")),
            title=t("comfort.modal.adaptive_title"),
            size="l",
            easy_close=True,
            footer=ui.modal_button(t("common.btn.close")),
        ))

    @reactive.effect
    @reactive.event(input.btn_info_confort_2)
    def _info_ddh():
        ui.modal_show(ui.modal(
            ui.markdown(t("comfort.modal.ddh_md")),
            title=t("comfort.modal.ddh_title"),
            size="l",
            easy_close=True,
            footer=ui.modal_button(t("common.btn.close")),
        ))

    @reactive.effect
    @reactive.event(input.btn_info_confort_3)
    def _info_heatmap():
        ui.modal_show(ui.modal(
            ui.markdown(t("comfort.modal.heatmap_md")),
            title=t("comfort.modal.heatmap_title"),
            size="l",
            easy_close=True,
            footer=ui.modal_button(t("common.btn.close")),
        ))

    @reactive.effect
    @reactive.event(input.btn_info_confort_4)
    def _info_utci():
        ui.modal_show(ui.modal(
            ui.markdown(t("comfort.modal.utci_md")),
            title=t("comfort.modal.utci_title"),
            size="l",
            easy_close=True,
            footer=ui.modal_button(t("common.btn.close")),
        ))

    @output
    @render.plot
    @reactive.event(input.btn_calcular_utci)
    def utci_plot():
        anio = _anio_o_aviso(input.anio_utci())
        return plot_utci(f"{anio}-01-01", f"{anio}-12-31", _datos_anio(anio),
                         exposicion=input.utci_exposicion())
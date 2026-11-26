from shiny import ui, render, reactive, req
from shinywidgets import output_widget, render_widget
from utils.pv_calc import (
    irradiance_poa,
    hsp_calc,
    hsp_visual,
    power_calc,
    pvgen_poaglobal_year,
)
from components.tools.pv_calc_ui import modules_pv, inverters
import pandas as pd
from pytz import FixedOffset
from utils.config import latitude, longitude, gmt
from utils.mean_year import load_mean_year, mean_year_years_note
from utils.i18n import t


lat, lon = latitude, longitude
STATION_TZ = FixedOffset(int(round(gmt * 60)))  # station clock is naive local time at fixed UTC offset
NEEDED_COLUMNS = ["dni", "ghi", "dhi", "tdb", "ws"]


def pv_calc_server(input, output, session):
    dataset_cache = reactive.Value(None)

    def load_dataset():
        cached = dataset_cache.get()
        if cached is None:
            df = load_mean_year(columns=NEEDED_COLUMNS)
            if df is None:
                return None   # aún no hay año promedio (SW-7)
            if df.index.tz is None:
                df.index = df.index.tz_localize(STATION_TZ)  # type: ignore[arg-type]
            else:
                df = df.tz_convert(STATION_TZ)
            dataset_cache.set(df)
            return df
        return cached

    @render.ui
    def pv_note_mean_year_years():
        # cobertura de las variables que usa el cálculo; None (parquet
        # ausente o de una versión anterior) no muestra nada
        nota = mean_year_years_note(NEEDED_COLUMNS)
        if nota is None:
            return None
        return ui.p(nota, class_="text-muted")

    def current_inputs():
        return {
            "surface_tilt": input.tilt(),
            "surface_azimuth": input.azimuth(),
            "selected_mod": input.model_pv(),
            "selected_asse": input.assembly(),
            "selected_inv": input.inverter_model(),
            "losses": input.losses()
        }

    def run_calcs(inputs):
        df = load_dataset()
        surface_tilt = inputs["surface_tilt"]
        surface_azimuth = inputs["surface_azimuth"]
        pdc0 = modules_pv[inputs["selected_mod"]]["pdc0"]
        gamma_pdc = modules_pv[inputs["selected_mod"]]["gamma_pdc"]
        area_mod = modules_pv[inputs["selected_mod"]]["area_mod"]
        assembly = inputs["selected_asse"]
        inv_eff = inverters[inputs["selected_inv"]]
        losses = inputs["losses"]/100

        irradiance = irradiance_poa(df, surface_tilt, surface_azimuth)
        ac_power, df_poa_power = power_calc(df, irradiance, assembly, pdc0, gamma_pdc, inv_eff, losses)

        return {
            "dataset": df,
            "irradiance": irradiance,
            "ac_power": ac_power,
            "df_poa_power": df_poa_power,
            "surface_tilt": surface_tilt,
            "surface_azimuth": surface_azimuth,
            "area_mod": area_mod
        }

    @reactive.calc
    @reactive.event(input.run_pv_sim)
    def calcs():
        req(input.herramientas() == "pv")
        # siempre los inputs del usuario: al abrir la pestaña los widgets ya
        # traen los defaults de la UI (única fuente, sin dict duplicado)
        inputs = current_inputs()
        # candado del lado servidor: min/max de input_numeric es solo ayuda
        # del navegador (se puede teclear fuera de rango o dejar vacío=None)
        req(inputs["losses"] is not None and 0 <= inputs["losses"] <= 99,
            inputs["surface_tilt"] is not None and 0 <= inputs["surface_tilt"] <= 90,
            inputs["surface_azimuth"] is not None and 0 <= inputs["surface_azimuth"] <= 360)
        if load_dataset() is None:
            # instalación fresca: sin mean-year.parquet no hay qué calcular
            ui.notification_show(t("common.msg.no_mean_year"), type="warning")
            req(False)
        return run_calcs(inputs)
    
    @output
    @render_widget # type: ignore
    def graph_energy_month():
        ac_power = calcs()["ac_power"]
        irradiance = calcs()["irradiance"]
        area_mod = calcs()["area_mod"]        
        return pvgen_poaglobal_year(ac_power, irradiance,area_mod)
    
    # @output
    # @render_widget  # type: ignore
    # def graph_irradiances():
    #     irradiance = calcs()["irradiance"]
    #     return poa_visual_extrdays(irradiance)
    
    # @output
    # @render_widget  # type: ignore
    # def graph_ac_power():
    #     ac_power = calcs()["ac_power"]
    #     return power_visual_extrdays(ac_power)

    @reactive.calc
    def _hsp():
        # hsp_calc corría 3 veces idéntico (gráfica, tabla y descarga);
        # un solo cálculo compartido por los tres consumidores (SW-19.1)
        c = calcs()
        return hsp_calc(c["dataset"], c["surface_tilt"], c["surface_azimuth"])

    @output
    @render_widget # type: ignore
    def graph_hsp():
        c = calcs()
        return hsp_visual(_hsp(), c["irradiance"], c["surface_tilt"])

    @output
    @render.table
    def table_hsp():
        return _hsp()
    
    # Botón de descarga para datos POA
    @output
    @render.download(filename="poa_power.csv", media_type="text/csv")
    def download_data_poa():
        df_poa_power = calcs()["df_poa_power"] 
        yield df_poa_power.to_csv(index=True)
        

    # Botón de descarga para tabla HSP
    @output
    @render.download(filename="hsp_table.csv", media_type="text/csv")
    def download_table_hsp():
        yield _hsp().to_csv(index=True)
    

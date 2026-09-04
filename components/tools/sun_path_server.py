from shiny import reactive, render, ui
from shinywidgets import render_widget
from pytz import FixedOffset
from utils.config import gmt
from utils.sun_path import preparar_datos_sun_path, figura_cartesiana, figura_polar

# Station clock offset (hours) as a pytz FixedOffset (minutes east of UTC)
STATION_TZ = FixedOffset(int(round(gmt * 60)))


def sun_path_server(input, output, session):
    DAYS = [
        '2025-01-21', '2025-02-21', '2025-03-21',
        '2025-04-21', '2025-05-21', '2025-06-21', '2025-12-21'
    ]

    @reactive.calc
    def datos():
        usar_hora_solar = input.horario() == "solar"
        return preparar_datos_sun_path(
            input.lat(),
            input.lon(),
            tz=STATION_TZ,
            usar_hora_solar=usar_hora_solar,
            fechas=DAYS,
        )

    @output
    @render_widget
    def grafico_activo():
        if input.tipo_graf() == "cartesian":
            return figura_cartesiana(datos())
        else:
            return figura_polar(datos())

    # @output
    # @render.download(
    #     filename="trayectoria_solar.csv", media_type="text/csv"
    # )
    # def descargar_datos():
    #     yield datos().to_csv(index=True)
    

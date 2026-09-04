import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from datetime import timedelta
# Librerias de Pvlib
from pvlib.pvsystem import pvwatts_dc # Modelo PVWatts
from pvlib.temperature import TEMPERATURE_MODEL_PARAMETERS, sapm_cell #Modelo para temperatura de celda
from pvlib.irradiance import get_total_irradiance # Modelo para calcular plane-of-array irradiance POA

from utils.solar_geometry import solar_position, zero_night_irradiance  # helper único del sitio
from utils.i18n import t


# Calculo de irradiancia sobre plano inclinado
def irradiance_poa(df, surface_tilt, surface_azimuth):
    '''
    Calcula la irradiancia sobre un plano inclinado (plane of array -POA-) con pvlib

    Parámetros:
    - df: DataFrame con índice datetime que incluye variables como ghi, dni y dhi
    - surface_tilt: ángulo de inclinación del módulo FV [°]
    - surface_azimuth: ángulo de azimuth del módulo FV [°]

    La posición solar del sitio viene del helper único utils/solar_geometry.

    Return: Devuelve la irradiancia global, directa y difusa sobre un plano inclinado
    (poa_global, poa_direct, poa_diffuse) [W/m^2]
    '''
    df = zero_night_irradiance(df)   # consumo: noche⇒0, negativos⇒0 (en memoria)
    solpos = solar_position(df.index)
    irradiance = get_total_irradiance(
        surface_tilt = surface_tilt,
        surface_azimuth= surface_azimuth,
        dni = df.dni,
        ghi = df.ghi,
        dhi = df.dhi,
        solar_zenith = solpos['zenith'],
        solar_azimuth = solpos['azimuth']
        )
    return irradiance

# Cálculo de HSP
def hsp_calc(df, surface_tilt, surface_azimuth):
    '''
    Calcula la hora solar pico (HSP) de varios ángulos de inclinación del módulo FV

    Parámetros:
    - df: DataFrame con índice datetime que incluye variables como ghi, dni y dhi
    - surface_tilt: ángulo de inclinación del módulo FV [°]
    - surface_azimuth: ángulo de azimuth del módulo FV [°]

    La posición solar del sitio viene del helper único utils/solar_geometry.

    Return: Devuelve las HSP promedio mensuales y promedio anual de los siguientes ángulos de inclinación
    (0°,lat°,lat-15°,lat+15°,90°)
    '''
    df = zero_night_irradiance(df)   # consumo: noche⇒0, negativos⇒0 (en memoria)
    solpos = solar_position(df.index)
    # tilt±15 recortado a [0, 90] (un tilt "negativo" mira al suelo y pvlib
    # devuelve números sin sentido físico); set: sin filas duplicadas (tilt=0)
    tilts = sorted({round(t_, 2) for t_ in
                    (0, surface_tilt,
                     max(surface_tilt - 15, 0),
                     min(surface_tilt + 15, 90),
                     90)})
    hsp_dict = {}
    month_labels = []
    for tilt in tilts:
        irradiance = get_total_irradiance(
            surface_tilt = tilt,
            surface_azimuth= surface_azimuth,
            dni = df.dni,
            ghi = df.ghi,
            dhi = df.dhi,
            solar_zenith = solpos['zenith'],
            solar_azimuth = solpos['azimuth'])

        ghi_hour = irradiance.poa_global.resample("h").mean() # type: ignore
        hsp_d = ghi_hour.resample("D").sum()/1000  
        hsp_avg_m = hsp_d.resample("ME").mean()

        # Guardar los nombres de meses desde el índice real
        if not month_labels:
            month_labels = [t("pv.hsp.month_col",
                              month=t(f"common.month_abbr.{dt.month}"))
                            for dt in hsp_avg_m.index]

        hsp_dict[tilt] = [round(val, 1) for val in hsp_avg_m.values]

    df_hsp = pd.DataFrame.from_dict(hsp_dict, orient='index')
    df_hsp.columns = month_labels  # usa nombres de meses abreviados con unidad
    df_hsp = df_hsp.round(1)
    df_hsp[t("pv.hsp.avg_col")] = df_hsp.mean(axis=1).round(1)
    df_hsp.reset_index(inplace=True)
    df_hsp.rename(columns={"index": t("pv.hsp.tilt_col")}, inplace=True)
    df_hsp[t("pv.hsp.tilt_col")] = df_hsp[t("pv.hsp.tilt_col")].astype(float).round(2)
    df_hsp = df_hsp.sort_values(t("pv.hsp.tilt_col")).reset_index(drop=True)

    return df_hsp

# Visualización la definición de HSP 
def hsp_visual(df_hsp, irradiance, surface_tilt):
    '''
    Grafica la HSP promedio anual en una curva de irradiancia global (G) sobre un plano inclinado
    de una fecha específica

    Parámetros:
    - df_hsp: DataFrame de las HSP promedio mensuales y anual de diferentes inclinaciones
    - irradiance : irradiancia global sobre un plano inclinado [W/m^2]
    - surface_tilt: inclinación del usuario [°] — selecciona su fila en df_hsp

    Return: Gráfico de la definición de HSP sobre una curva G de un día específico
    '''
    poa_global_hour = irradiance.poa_global.resample("h").mean()
    avg_irradiance_by_hour = poa_global_hour.groupby(poa_global_hour.index.hour).mean().round(2)
    hours_label = [f"{h:02d}:00" for h in range(24)]

    # fila por VALOR de la inclinación del usuario (df_hsp viene ordenado por
    # tilt ascendente: una posición fija tomaría la de otra inclinación)
    fila = df_hsp[df_hsp[t("pv.hsp.tilt_col")] == round(surface_tilt, 2)]
    hsp_year = fila[t("pv.hsp.avg_col")].iloc[0]
    center_hour = avg_irradiance_by_hour.idxmax() #Tomé el max de irradiancia como valor central 
    start_hour = center_hour - hsp_year / 2
    end_hour = center_hour + hsp_year / 2
    
    # start_time = center_time - pd.Timedelta(hours=hsp_year / 2)
    # end_time = center_time + pd.Timedelta(hours=hsp_year / 2)

    fig = go.Figure()

    fig.add_trace(go.Scatter(x=hours_label, y=avg_irradiance_by_hour.values, mode='lines', name=t("pv.plot.avg_day"), line=dict(color='black')))

    fig.add_shape(type="line", x0=start_hour, x1=start_hour, y0=0, y1=1000,line=dict(color="red", dash="dash"), name="Inicio HSP") # type: ignore #Vertical
    fig.add_shape(type="line", x0=end_hour, x1=end_hour, y0=0, y1=1000,line=dict(color="red", dash="dash"), name="Fin HSP") # type: ignore #Vertical
    fig.add_shape(
        type="line",
        x0=start_hour,
        x1=end_hour,
        y0=1000,
        y1=1000,
        line=dict(color="rgba(255,0,0,0.8)", dash="dot"),
        name="Línea de 1000 W/m²"
    ) # type: ignore # Horizontal
    fig.add_shape(type="rect",x0=start_hour, x1=end_hour,y0=0, y1=1000,fillcolor="rgba(255,0,0,0.1)",line=dict(width=0),layer='below') # type: ignore # Sombreado

    tick_hours = range(0, 24, 4)
    tick_labels = [f"{h:02d}:00" for h in tick_hours]

    fig.update_layout(
        title=t("pv.plot.hsp_title"),
        xaxis_title=t("common.axis.hour_of_day"),
        yaxis_title=t("pv.axis.irradiance"),
        legend=dict(x=1.02, y=1, xanchor='left'),
        margin=dict(r=100),
        template='plotly_white'
    )
    fig.update_xaxes(tickvals=tick_labels, ticktext=tick_labels)
    return fig

# Cálculos para potencia AC
def power_calc(df,irradiance,assembly,pdc0,gamma_pdc,inv_eff,losses):
    '''
    Calcula la potencia AC generada por un módulo FV específico [W]

    Parámetros:
    - df: DataFrame con índice datetime que incluye variables como ghi, dni, dhi, tdb, ws
    - lat, lon : latitud y longitud de la estación meteorológica para obtener la posición solar
    - irradiance : irradiancia global sobre un plano inclinado [W/m^2]
    - assembly: tipo de montaje de los módulos de acuerdo según el modelo SAPM
    - pdc0: potencia nominal del módulo FV [W]
    - gamma_pdc: coeficiente de temperatura en potencia máxima 
    - inv_eff: eficiencia del inversor [0-1]

    -Se utiliza el modelo SAPM únicamente para calcular la temperatura de la celda
    -Se utiliza el modelo PVWatts para calcular la potencia DC

    Return: La potencia AC [W] en un DataFrame y un Dataframe de irradiancia POA junto con la potencia AC
    '''
    # Calcular temperatura del módulo
    temp_params = TEMPERATURE_MODEL_PARAMETERS['sapm'][assembly]
    poa_global = irradiance['poa_global'] # Irradiancia sobre el plano con ángulos incluidos
    module_temp = sapm_cell(
        poa_global=poa_global,
        temp_air=df['tdb'],
        wind_speed=df['ws'],
        **temp_params
    )# modelo SAPM para obtener temperatura de la celda únicamente
    dc_power = pvwatts_dc(poa_global, module_temp, pdc0=pdc0, gamma_pdc=gamma_pdc) # Potencia DC
    ac_power = dc_power * inv_eff*(1-losses) # Potencia AC brinda la potencia en W en intervalos de 10min de un único módulo 
    df_poa_power = irradiance[["poa_global", "poa_direct", "poa_diffuse"]].copy()
    df_poa_power.rename(columns={"poa_global":"POA_global (W/m^2)","poa_direct":"POA_direct (W/m^2)","poa_diffuse":"POA_diffuse (W/m^2)"},inplace=True)
    df_poa_power["ac_power (W)"] = ac_power

    return ac_power, df_poa_power

# PV gen vs Irradiancia global sobre plano
def pvgen_poaglobal_year(ac_power, irradiance,area_mod):
    '''
    Grafica la generación FV de un módulo y la irradiancia global sobre un plano de un módulo

    Parámetros:
    - ac_power: DataFrame con índice datetime de la potencia AC [W]
    - irradiance : irradiancia global sobre un plano inclinado [W/m^2]
    - area_mod:  Área del módulo [m^2]

    Return: Gráfico generación FV vs irradiancia sobre un plano por mes
    '''
    ac_power_hour = ac_power.resample("h").mean()/1000 # Energía de potencia AC en kWh
    energy_ac_monthly = ac_power_hour.resample("ME").sum()

    poa_global_hour = irradiance.poa_global.resample("h").mean()/1000 # Energía de irradiancia sobre módulo en kWh
    energy_poa_monthly = poa_global_hour.resample("ME").sum()*area_mod

    energy_monthly_array = pd.DataFrame({"Generación FV": (energy_ac_monthly).round(2),
        "Irradiancia_POA":  (energy_poa_monthly).round(2)})
    month_numbers = energy_monthly_array.index.month
    months = [t(f"common.month_abbr.{m}") for m in month_numbers]

    fig = go.Figure([
        go.Bar(name=t("pv.plot.gen_bar"), x=months, y=energy_monthly_array["Generación FV"],
            marker_color='rgb(26, 118, 255)'),
        go.Bar(name=t("pv.plot.poa_bar"), x=months, y=energy_monthly_array["Irradiancia_POA"],
            marker_color='rgb(55, 83, 109)')
    ])

    fig.update_layout(
        title=t("pv.plot.monthly_title"),
        xaxis_title=t("common.axis.month"),
        yaxis_title=t("common.axis.energy"),
        barmode='group',
        bargap=0.15,
        bargroupgap=0.1,
        legend=dict(
        #     x=1.1,  # Dentro del área de trazado
        #     y=1,
            xanchor='right',
            yanchor='top',
            bgcolor='rgba(0,0,0,0)',  # Fondo transparente
            bordercolor='rgba(0,0,0,0)'  # Sin borde
        ),
        margin=dict(r=30)
    )
    return fig


# 8. Visualización de ghi, dni, dhi contra ghi2, dni2, dhi2 del modelo POA
def poa_visual_extrdays(irradiance):
    '''
    Grafica las irradiancias sobre un plano inclinado (POA) del día máximo y mínimo anual de energía

    Parámetros:
    - irradiance : DataFrame con columna poa_global [W/m²]

    Return: Figura de Plotly con ambas curvas sobre el mismo eje horario
    '''
    # Energía diaria por poa_global
    poa_hourly = irradiance.poa_global.resample("h").mean()
    energy_daily = poa_hourly.resample("D").sum()

    # Fechas clave
    max_day = energy_daily.idxmax()
    min_day = energy_daily.idxmin()

    # Rango estándar de horas: 00:00 a 23:00
    hours = pd.date_range("00:00", "23:00", freq="h").time
    x_labels = [t.strftime('%H:%M') for t in hours]

    # Función para extraer y alinear los datos de un día
    def get_day_values(day):
        day_data = poa_hourly.loc[day:day + timedelta(hours=23)]
        # Reindexar por hora
        day_data = day_data.groupby(day_data.index.time).mean()
        aligned = pd.Series(day_data, index=hours)  
        return aligned

    poa_max = get_day_values(max_day)
    poa_min = get_day_values(min_day)

    # Hover info
    hover_max = [f"{max_day.date()} {t} - {v:.2f} W/m²" for t, v in zip(x_labels, poa_max)]
    hover_min = [f"{min_day.date()} {t} - {v:.2f} W/m²" for t, v in zip(x_labels, poa_min)]

    # Gráfico
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x_labels, y=poa_max, name=t("pv.plot.max_day", date=max_day.date()),
                             line=dict(color="red"), mode="lines", hovertext=hover_max, hoverinfo="text"))
    fig.add_trace(go.Scatter(x=x_labels, y=poa_min, name=t("pv.plot.min_day", date=min_day.date()),
                             line=dict(color="blue"), mode="lines", hovertext=hover_min, hoverinfo="text"))

    fig.update_layout(
        title=t("pv.plot.poa_compare_title"),
        xaxis_title=t("common.axis.hour_of_day"),
        yaxis_title=t("pv.axis.irradiance_sup"),
        template="plotly_white",
        legend=dict(x=1.02, y=1, xanchor="left"),
        margin=dict(r=100)
    )

    return fig

# 9. Visualizacion de potencia en un día
def power_visual_extrdays(ac_power):
    '''
    Grafica la potencia AC del día con máxima y mínima energía anual

    Parámetros:
    - ac_power: Serie o DataFrame con índice datetime y valores de potencia AC [W]

    Return: Gráfico de Plotly con curvas comparativas del día con mayor y menor energía
    '''
    # Promedio horario y energía diaria
    ac_power_hour = ac_power.resample("h").mean()
    ac_power_day = ac_power_hour.resample("D").sum()

    # Días clave
    max_day = ac_power_day.idxmax()
    min_day = ac_power_day.idxmin()

    # Rango horario unificado
    hours = pd.date_range("00:00", "23:00", freq="h").time
    x_labels = [t.strftime('%H:%M') for t in hours]

    # Función para alinear un día a las 24 horas
    def get_day_power(day):
        day_data = ac_power_hour.loc[day:day + timedelta(hours=23)]
        grouped = day_data.groupby(day_data.index.time).mean()
        aligned = pd.Series(grouped, index=hours)
        return aligned

    power_max = get_day_power(max_day)
    power_min = get_day_power(min_day)

    # Hover info
    hover_max = [f"{max_day.date()} {t} - {v:.2f} W" for t, v in zip(x_labels, power_max)]
    hover_min = [f"{min_day.date()} {t} - {v:.2f} W" for t, v in zip(x_labels, power_min)]

    # Gráfico
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x_labels, y=power_max, name=t("pv.plot.max_day", date=max_day.date()),
                             line=dict(color="red"), mode="lines", hovertext=hover_max, hoverinfo="text"))
    fig.add_trace(go.Scatter(x=x_labels, y=power_min, name=t("pv.plot.min_day", date=min_day.date()),
                             line=dict(color="blue"), mode="lines", hovertext=hover_min, hoverinfo="text"))

    fig.update_layout(
        title=t("pv.plot.ac_compare_title"),
        xaxis_title=t("common.axis.hour_of_day"),
        yaxis_title=t("pv.axis.ac_power"),
        template='plotly_white',
        legend=dict(x=1.02, y=1, xanchor='left'),
        margin=dict(r=100)
    )

    return fig

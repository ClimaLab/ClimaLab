from dataclasses import dataclass
from typing import Dict, List, Tuple

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from pvlib import solarposition
import pytz
from datetime import datetime
from utils.config import gmt as config_gmt
from utils.i18n import t


def _formatear_fecha(dt: pd.Timestamp, usar_hora_solar: bool) -> str:
    fecha = t("common.format.date", day=dt.day, month=t(f"common.month.{dt.month}"))
    modo = t("sunpath.mode.solar") if usar_hora_solar else t("sunpath.mode.civil")
    return f"{fecha} {dt.strftime('%H:%M')} ({modo})"


def _default_timezone():
    return pytz.FixedOffset(int(round(config_gmt * 60)))


@dataclass
class SunPathData:
    solpos: pd.DataFrame
    indice: pd.DatetimeIndex
    curvas_por_fecha: List[Tuple[str, pd.DataFrame]]
    analemmas: Dict[int, pd.DataFrame]
    lat: float
    lon: float
    tz: object
    usar_hora_solar: bool


def preparar_datos_sun_path(
    lat,
    lon,
    tz=None,
    usar_hora_solar=False,
    fechas=None,
    paso_analemma='7D',
    resolucion_curva='5min',
) -> SunPathData:
    if tz is None:
        tz = _default_timezone()
    solpos = calcular_posicion_solar(
        lat,
        lon,
        tz=tz,
        usar_hora_solar=usar_hora_solar,
        fechas=fechas,
    )
    if usar_hora_solar:
        indice = pd.DatetimeIndex(solpos['datetime_solar'])
    else:
        indice = solpos.index

    fechas_unicas = sorted(pd.to_datetime(indice.date).unique())
    curvas_por_fecha: List[Tuple[str, pd.DataFrame]] = []
    for fecha in fechas_unicas:
        rango = pd.date_range(
            fecha,
            fecha + pd.Timedelta('24h'),
            freq=resolucion_curva,
            tz=tz,
        )
        sol_curve = solarposition.get_solarposition(rango, lat, lon)
        sol_curve = sol_curve[sol_curve['apparent_elevation'] > 0]
        etiqueta = t("common.format.date", day=fecha.day,
                     month=t(f"common.month.{fecha.month}"))
        curvas_por_fecha.append((etiqueta, sol_curve))

    analemmas = calcular_analemmas(lat, lon, tz=tz, paso=paso_analemma)

    return SunPathData(
        solpos=solpos,
        indice=indice,
        curvas_por_fecha=curvas_por_fecha,
        analemmas=analemmas,
        lat=lat,
        lon=lon,
        tz=tz,
        usar_hora_solar=usar_hora_solar,
    )

def equation_of_time(times):
    # Aproximación empírica
    b = 2 * np.pi * (times.dayofyear - 81) / 364
    eot = 9.87 * np.sin(2 * b) - 7.53 * np.cos(b) - 1.5 * np.sin(b)
    return pd.Series(eot, index=times, name="equation_of_time")


def calcular_posicion_solar(lat, lon, tz=None, usar_hora_solar=False, fechas=None):
    if tz is None:
        tz = _default_timezone()
    if fechas is None:
        times = pd.date_range('2025-01-01 00:00:00', '2026-01-01', freq='h', tz=tz)
    else:
        # se unen los rangos de una sola vez: partir de un DatetimeIndex
        # vacío y anexar en bucle dispara el FutureWarning de pandas sobre
        # concatenación con entradas vacías
        rangos = []
        for fecha in fechas:
            fecha = pd.to_datetime(fecha)
            rangos.append(pd.date_range(fecha, fecha + pd.Timedelta('24h'), freq='h', tz=tz))
        times = rangos[0].append(rangos[1:]) if rangos else pd.DatetimeIndex([], tz=tz)
    solpos = solarposition.get_solarposition(times, lat, lon)
    solpos = solpos.loc[solpos['apparent_elevation'] > 0, :]

    if usar_hora_solar:
        eot = equation_of_time(times)
        long_std = round(lon / 15) * 15  # Meridiano del huso horario
        correccion_long = 4 * (long_std - lon)
        hora_civil = times.hour + times.minute / 60 + times.second / 3600
        hora_solar = hora_civil + (eot + correccion_long) / 60
        datetime_solar = times + pd.to_timedelta((eot + correccion_long), unit='m')
        solpos['hora_solar_verdadera'] = hora_solar
        solpos['datetime_solar'] = datetime_solar
    return solpos.round(2)


def calcular_analemmas(lat, lon, tz=None, paso='7D'):
    if tz is None:
        tz = _default_timezone()
    fechas = pd.date_range('2025-01-01', '2026-01-01', freq=paso, tz=tz)
    analemmas = {}
    for hora in range(24):
        tiempos = fechas + pd.Timedelta(hours=hora)
        sp = solarposition.get_solarposition(tiempos, lat, lon)
        sp = sp[sp['apparent_elevation'] > 0]
        analemmas[hora] = sp
    return analemmas

# Gráfica cartesiana (elevación vs azimut)
def figura_cartesiana(datos: SunPathData):
    solpos = datos.solpos
    indice = datos.indice
    horas = indice.hour

    fig = go.Figure(data=go.Scatter(
        x=solpos['azimuth'],
        y=solpos['apparent_elevation'],
        mode='markers',
        marker=dict(
            size=2,
            color=indice.dayofyear,
            colorscale='Viridis',
            showscale=False
        ),
        text=[_formatear_fecha(ts, datos.usar_hora_solar) for ts in indice],
        hovertemplate=t("sunpath.hover.cartesian") + "<extra></extra>",
        showlegend=False
        # name='Posición solar'
    ))

    for hour in np.unique(horas):
        subset = solpos[horas == hour]
        if not subset.empty:
            pos = subset.loc[subset['apparent_elevation'].idxmax()]
            fig.add_trace(go.Scatter(
                x=[pos['azimuth']],
                y=[pos['apparent_elevation']],
                text=[str(hour)],
                mode='text',
                showlegend=False,
                hoverinfo='skip'
            ))

    for etiqueta, sol_curve in datos.curvas_por_fecha:
        fig.add_trace(go.Scatter(
            x=sol_curve['azimuth'],
            y=sol_curve['apparent_elevation'],
            mode='markers',
            name=etiqueta,
            hoverinfo='skip',
            showlegend=False
        ))

    for curva in datos.analemmas.values():
        fig.add_trace(go.Scatter(
            x=curva['azimuth'],
            y=curva['apparent_elevation'],
            mode='lines',
            line=dict(color='lightgray', dash='dot'),
            showlegend=False,
            hoverinfo='skip'
        ))

    fig.update_layout(
        # width=1000,
        # height=700,
        # title='Posición Solar (Elevación vs Azimut)',
        xaxis_title=t("sunpath.axis.azimuth"),
        yaxis_title=t("sunpath.axis.elevation"),
        # legend=dict(
        #     title='Curvas por fecha',
        #     orientation='h',
        #     yanchor='bottom',
        #     y=-0.3,
        #     xanchor='center',
        #     x=0.5
        # ),
        template='plotly_white'
    )
    fig.update_xaxes(tick0=0, dtick=45)
    fig.update_yaxes(tick0=0, dtick=15)

    return fig

# Gráfica polar equidistante (zenit lineal en r vs azimut)
def figura_polar(datos: SunPathData):
    solpos = datos.solpos
    indice = datos.indice

    azimuth_rad = np.radians(solpos.azimuth)
    zenith = solpos.apparent_zenith

    scatter = go.Scatterpolar(
        r=zenith,
        theta=np.degrees(azimuth_rad),
        mode='markers',
        marker=dict(
            size=3,
            color=indice.dayofyear,
            colorscale='Viridis',
            showscale=False
        ),
        text=[
            t("sunpath.hover.polar",
              date=_formatear_fecha(ts, datos.usar_hora_solar),
              az=f"{az:.1f}", zen=f"{ze:.1f}")
            for ts, az, ze in zip(indice, solpos.azimuth, solpos.apparent_zenith)
        ],
        hovertemplate="%{text}<extra></extra>",
        name=t("sunpath.legend.hourly")
    )

    lines = []
    for etiqueta, solpos_day in datos.curvas_por_fecha:
        lines.append(go.Scatterpolar(
            r=solpos_day.apparent_zenith,
            theta=solpos_day.azimuth,
            mode='lines',
            name=etiqueta,
            hoverinfo='skip'
        ))

    for curva in datos.analemmas.values():
        lines.append(go.Scatterpolar(
            r=curva.apparent_zenith,
            theta=curva.azimuth,
            mode='lines',
            line=dict(color='lightgray', dash='dot'),
            showlegend=False,
            hoverinfo='skip'
        ))

    fig = go.Figure(data=[scatter] + lines)


    horas = indice.hour
    for hour in np.unique(horas):
        subset = solpos[horas == hour]
        if not subset.empty:
            pos = subset.loc[subset['apparent_elevation'].idxmax()]
            fig.add_trace(go.Scatterpolar(
                r=[pos['apparent_zenith']-5],
                theta=[pos['azimuth']],
                text=[str(hour)],
                mode='text',
                textfont=dict(size=12,
                              family='Arial Black'),
                showlegend=False,
                hoverinfo='skip'
            ))



    angular_ticks = list(range(0, 360, 15))
    angular_labels = []
    for value in angular_ticks:
        if value == 0:
            angular_labels.append(t("common.compass.n"))
        elif value == 90:
            angular_labels.append(t("common.compass.e"))
        elif value == 180:
            angular_labels.append(t("common.compass.s"))
        elif value == 270:
            angular_labels.append(t("common.compass.w"))
        else:
            angular_labels.append(f"{value}°")

    radial_ticks = list(range(0, 91, 10))
    radial_labels = []
    for value in radial_ticks:
        if value == 0:
            radial_labels.append(t("sunpath.axis.zenith"))
        elif value == 90:
            radial_labels.append(t("sunpath.axis.horizon"))
        else:
            radial_labels.append(f"{value}°")

    fig.update_layout(
        # width=1000,
        # height=700,
        # title='Posición solar en coordenadas polares',
        polar=dict(
            angularaxis=dict(
                direction="clockwise",
                rotation=90,
                tickmode='array',
                tickvals=angular_ticks,
                ticktext=angular_labels
            ),
            radialaxis=dict(
                angle=90,
                range=[0, 90],
                tickmode='array',
                tickvals=radial_ticks,
                ticktext=radial_labels
            )
        ),
        showlegend=False
    )

    return fig

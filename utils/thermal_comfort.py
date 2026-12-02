import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from pythermalcomfort.models import solar_gain, utci

from .solar_geometry import solar_position
from utils.config import terrain_alpha, wind_speed_height
from utils.i18n import t
# from .confort import get_ASHRAE_55_temperatures, temp_neutralidad_Morillon

# Los datos llegan como parámetro desde el server (utils/db.query_valid):
# este módulo ya no lee la base al importar — las funciones reciben el
# DataFrame ancho (índice datetime) de quien las llama.


# ── Confort adaptativo ASHRAE 55 (ecuaciones hardcodeadas con cita) ──
# Modelo adaptativo (de Dear & Brager 1998; ASHRAE 55 §5.4):
#   t_cmf = 0.31 · t_rm + 17.8      (válido para 10 ≤ t_rm ≤ 33.5 °C)
#   banda 80% = ±3.5 °C · banda 90% = ±2.5 °C
#   crédito por velocidad de aire (sube SOLO los límites superiores,
#   cuando la temperatura media del día ≥ 25 °C):
#     0.6 ≤ v < 0.9 → +1.2 · 0.9 ≤ v < 1.2 → +1.8 · v ≥ 1.2 → +2.2
# Media móvil exterior: exponencial α = 0.8 sobre los 30 DÍAS previos
# (decisión del operador 2026-07-11). Sin dependencia de librería: las
# fórmulas son del estándar y tests/test_thermal_comfort.py (golden
# values) las custodia.

_ALPHA_RM = 0.8
_VENTANA_RM_DIAS = 30
_RM_VALIDO = (10.0, 33.5)
_MIN_DIAS_RM = 7          # mínimo de días con dato dentro de la ventana

# alturas destino del perfil de viento (viento_a_altura)
_Z_OCUPANTE = 1.5   # m: velocidad de aire del modelo adaptativo ASHRAE 55
_Z_UTCI = 10.0      # m: altura de referencia del polinomio UTCI


def viento_a_altura(v, z):
    """Viento de la estación llevado a la altura *z* (m) con el perfil
    de capa límite de EnergyPlus (ley de potencia; Engineering
    Reference, §Local Wind Speed Calculations). La estación está en el
    propio sitio (mismo terreno, config.terrain_alpha), así que el doble
    perfil de la ecuación completa se reduce a (z/z_met)^α con
    z_met = config.wind_speed_height."""
    return v * (z / wind_speed_height) ** terrain_alpha


def running_mean_30d(serie_diaria):
    """Media móvil exterior exponencial sobre los 30 días CALENDARIO previos.

    Los pesos α^i son por día calendario, no por posición: un hueco no
    corre los pesos (antes, con huecos, un día de hace 3 semanas podía
    recibir el peso de "ayer"). Los días sin dato aportan peso cero
    (media ponderada de los presentes); con menos de _MIN_DIAS_RM días
    con dato en la ventana → NaN.
    """
    vals = np.column_stack([serie_diaria.shift(i + 1).to_numpy()
                            for i in range(_VENTANA_RM_DIAS)])
    pesos = _ALPHA_RM ** np.arange(_VENTANA_RM_DIAS)
    presentes = ~np.isnan(vals)
    num = np.nansum(vals * pesos, axis=1)
    den = (presentes * pesos).sum(axis=1)
    suficientes = presentes.sum(axis=1) >= _MIN_DIAS_RM
    with np.errstate(invalid="ignore", divide="ignore"):
        media = num / den   # el where de abajo enmascara los den == 0
    return pd.Series(np.where(suficientes & (den > 0), media, np.nan),
                     index=serie_diaria.index)


def get_ASHRAE_55_temperatures(df_ancho, t_column='tdb', w_column='ws'):
    """Bandas diarias de confort adaptativo ASHRAE 55 (vectorizado).

    Supuestos (declarados también en el info de la herramienta):
    - tr = tdb: temperatura radiante media = temperatura del aire
      (condición exterior/sombra de caseta meteorológica).
    - v = viento medio diario de la estación llevado a nivel de persona
      (1.5 m) con el perfil de capa límite (viento_a_altura), usado como
      velocidad de aire del modelo para el crédito de los límites
      superiores.
    - Todas las series son MEDIAS DIARIAS (resample 'd').
    - Fuera del rango de validez (t_rm ∉ [10, 33.5] °C) las bandas quedan
      NaN; el llamador cuenta y reporta esos días.
    """
    d = df_ancho[[t_column, w_column]].resample('d').mean()
    d['t_running_mean'] = running_mean_30d(d[t_column])

    t_rm = d['t_running_mean']
    valido = t_rm.between(*_RM_VALIDO)
    t_cmf = (0.31 * t_rm + 17.8).where(valido)

    v = viento_a_altura(d[w_column].to_numpy(dtype=float), _Z_OCUPANTE)
    credito = np.select([v >= 1.2, v >= 0.9, v >= 0.6], [2.2, 1.8, 1.2], 0.0)
    credito = np.where(d[t_column].to_numpy(dtype=float) >= 25.0, credito, 0.0)

    d['tmp_cmf'] = t_cmf
    d['tmp_cmf_80_low'] = t_cmf - 3.5
    d['tmp_cmf_80_up'] = t_cmf + 3.5 + credito
    d['tmp_cmf_90_low'] = t_cmf - 2.5
    d['tmp_cmf_90_up'] = t_cmf + 2.5 + credito
    return d

# Esta funcion no grafica nada, pero es muy util para conseguir datos para otras funciones que si grafican

def amplitud_zona_confort_Morillon(oscilacion_media_anual):
        delta = oscilacion_media_anual
        if delta < 13:
            amplitud = 2.5
        elif 13 <= delta < 16:
            amplitud = 3.0
        elif 16 <= delta < 19:
            amplitud = 3.5
        elif 19 <= delta < 24:
            amplitud = 4.0
        elif 24 <= delta < 28:
            amplitud = 4.5
        elif 28 <= delta < 33:
            amplitud = 5.0
        elif 33 <= delta < 38:
            amplitud = 5.5
        elif 38 <= delta < 45:
            amplitud = 6.0
        elif 45 <= delta < 52:
            amplitud = 6.5
        else:
            amplitud = 7.0

        return amplitud

# Esta funcion no grafica nada, pero es muy util para conseguir datos para otras funciones que si grafican

def temp_neutralidad_Morillon(data, t_column):
    """Tn y amplitud de la zona de confort, POR MES.

    Tn = 17.6 + 0.31·Tma  (Auliciems y Szokolay, "Thermal comfort", PLEA
    Notes 3, 2.ª ed., 2007, ec. 3.3, p. 45, que la atribuyen a Auliciems
    1981; ese artículo, Int. J. Biometeorol. 25:109-122, no la imprime)
    con Tma = temperatura media del MES: interpretación mensual tomada de
    Ortiz Luque & Morillón, Congreso CiTec UNAM 2016, ec. 1 ("Tn: temperatura
    neutral del mes; Tma: temperatura media del mes correspondiente").
    La amplitud sale de la oscilación media mensual (media de máximos
    diarios − media de mínimos diarios del mes) con la tabla de
    Morillón-Gálvez et al. 2004 (Solar Energy 76:781-792) — la zona de
    confort es distinta cada mes.

    Devuelve {(año, mes): {"temp_neutralidad", "amplitud_zona_confort"}}.
    """
    resultados = {}

    # Asegura que el índice sea datetime y esté ordenado
    data = data.sort_index()
    if not isinstance(data.index, pd.DatetimeIndex):
        raise ValueError("El índice del DataFrame debe ser un DatetimeIndex")

    for (year, month), group in data.groupby(
            [data.index.year, data.index.month]):

        # Oscilación media del mes: media de los máximos diarios menos
        # media de los mínimos diarios
        temp_max_media = group[t_column].resample('D').max().mean()
        temp_min_media = group[t_column].resample('D').min().mean()
        oscilacion_media_mensual = temp_max_media - temp_min_media

        temp_media_mensual = group[t_column].mean()
        if pd.isna(temp_media_mensual):
            # mes sin ninguna medición válida: no tiene zona de confort
            # (una Tn NaN contaminaría promedios y subtítulos)
            continue
        temp_neutralidad = 17.6 + 0.31 * temp_media_mensual

        resultados[(year, month)] = {
            "temp_neutralidad": round(temp_neutralidad, 2),
            "amplitud_zona_confort":
                amplitud_zona_confort_Morillon(oscilacion_media_mensual),
        }

    return resultados

def plot_confort_adaptativo(df, inicio=None, fin=None):
    """Temperatura media diaria sobre BANDAS sombreadas de confort.

    Se calculan todas las series de una vez; la leyenda de plotly
    activa/desactiva cada banda (sustituye al selector de líneas de la
    UI). Default visible: temperatura + banda ASHRAE 80%; el resto
    arranca en 'legendonly'.

    *df* puede traer días previos a *inicio* como calentamiento de la media
    móvil de ASHRAE 55; la gráfica solo muestra [inicio, fin].
    """
    t_column = 'tdb'
    w_column = 'ws'

    df_comfort = get_ASHRAE_55_temperatures(df, t_column, w_column)
    resultados_mensuales = temp_neutralidad_Morillon(df, t_column=t_column)

    # zona de Morillón del MES de cada día (línea y banda escalonadas)
    for (year, month), valores in resultados_mensuales.items():
        mask = ((df_comfort.index.year == year)
                & (df_comfort.index.month == month))
        tn = valores['temp_neutralidad']
        medio = valores['amplitud_zona_confort'] / 2
        df_comfort.loc[mask, 'temp_neutralidad_Morillon'] = tn
        df_comfort.loc[mask, 'Lim_inf_Morillon'] = tn - medio
        df_comfort.loc[mask, 'Lim_sup_Morillon'] = tn + medio

    titulo = t("comfort.plot.adaptive_title")
    if inicio is not None:
        df_comfort = df_comfort.loc[inicio:fin]
        cobertura = _cobertura_horaria(df, inicio, fin, t_column)
        titulo += f" — {_etiqueta_periodo(inicio, fin, cobertura)}"
        # días fuera del rango de validez del modelo adaptativo: se
        # cuentan y reportan (las bandas de esos días quedan NaN)
        trm = df_comfort['t_running_mean']
        fuera = int(((trm < _RM_VALIDO[0]) | (trm > _RM_VALIDO[1])).sum())
        if fuera:
            titulo += ("<br><sup>"
                       + t("comfort.warn.rm_out_of_range", n=fuera)
                       + "</sup>")

    # fechas como texto ISO (igual que coverage_heatmap): shinywidgets
    # serializa los Timestamp naive con DeprecationWarning y les pega la
    # zona horaria local del servidor; el índice es diario, sin hora
    x = df_comfort.index.strftime('%Y-%m-%d').tolist()

    def _y(col):
        # NaN → None: shinywidgets serializa JSON estricto (ver _sin_nan)
        return _sin_nan(df_comfort[col].to_numpy(dtype=float))

    fig = go.Figure()

    def _banda(col_low, col_up, nombre, color, visible):
        # par de trazas consecutivas: la superior rellena hasta la
        # inferior; legendgroup las enciende/apaga juntas con un clic
        fig.add_trace(go.Scatter(
            x=x, y=_y(col_low), mode='lines', line=dict(width=0),
            hoverinfo='skip', showlegend=False, legendgroup=nombre,
            visible=visible))
        fig.add_trace(go.Scatter(
            x=x, y=_y(col_up), mode='lines', line=dict(width=0),
            fill='tonexty', fillcolor=color, name=nombre,
            legendgroup=nombre, visible=visible))

    _banda('tmp_cmf_80_low', 'tmp_cmf_80_up', t("comfort.line.ashrae80"),
           'rgba(251, 140, 0, 0.20)', True)
    _banda('tmp_cmf_90_low', 'tmp_cmf_90_up', t("comfort.line.ashrae90"),
           'rgba(102, 187, 106, 0.30)', 'legendonly')
    _banda('Lim_inf_Morillon', 'Lim_sup_Morillon',
           t("comfort.line.morillon_zone"), 'rgba(156, 39, 176, 0.18)',
           'legendonly')

    fig.add_trace(go.Scatter(
        x=x, y=_y('tmp_cmf'), mode='lines',
        name=t("comfort.line.ashrae_cmf"),
        line=dict(color='#66bb6a', dash='dot'), visible='legendonly'))
    fig.add_trace(go.Scatter(
        x=x, y=_y('temp_neutralidad_Morillon'), mode='lines',
        name=t("comfort.line.auliciems_tn"),
        line=dict(color='purple', dash='dot'), visible='legendonly'))
    fig.add_trace(go.Scatter(
        x=x, y=_y(t_column), mode='lines', name=t("comfort.line.tdb"),
        line=dict(color='#1565c0')))

    fig.update_layout(
        title=titulo,
        xaxis_title=t("common.axis.date"),
        yaxis_title=t("common.axis.temperature"),
        # leyenda DEBAJO de la gráfica: arriba chocaba con el título (y su
        # posible línea de advertencia de días fuera de validez)
        legend=dict(orientation='h', yanchor='top', y=-0.18,
                    xanchor='center', x=0.5),
        template='plotly_white',
        height=540,
        margin=dict(t=80, b=120),
    )

    return fig
# constantes compartidas por los heatmaps de confort
_MESES = {f"{m:02d}": t(f"common.month_abbr.{m}") + "." for m in range(1, 13)}
_COLORES_CONFORT = ['#1565c0', '#66bb6a', '#e53935']   # frío, confort, calor
# colorscale discreta anclada a las 3 categorías (z fijo en [-0.5, 2.5]):
# la clasificación no depende del rango de los datos
_COLORSCALE_CONFORT = [
    [0.0, _COLORES_CONFORT[0]], [1 / 3, _COLORES_CONFORT[0]],
    [1 / 3, _COLORES_CONFORT[1]], [2 / 3, _COLORES_CONFORT[1]],
    [2 / 3, _COLORES_CONFORT[2]], [1.0, _COLORES_CONFORT[2]],
]


def _zona_confort_ponderada(seleccion, resultados_mensuales, data, col_temp):
    """Zona de confort POR MES calendario entre los años seleccionados.

    Para cada mes, la Tn y la amplitud se promedian entre los años
    ponderando por horas de datos de cada (año, mes): un mes con pocos
    datos no debe pesar igual que uno completo. Devuelve
    ({mes: Tn}, {mes: amplitud}, [años con cobertura anual < 80%]).
    """
    horas_validas = data[col_temp].notna().groupby(
        [data.index.year, data.index.month]).sum()

    tn_mes, amp_mes = {}, {}
    for mes in range(1, 13):
        claves = [(a, mes) for a in seleccion
                  if (a, mes) in resultados_mensuales]
        if not claves:
            continue
        pesos = np.array([horas_validas.get(c, 0) for c in claves],
                         dtype=float)
        if pesos.sum() == 0:
            pesos = np.ones(len(claves))
        tn_mes[mes] = np.average(
            [resultados_mensuales[c]["temp_neutralidad"] for c in claves],
            weights=pesos)
        amp_mes[mes] = np.average(
            [resultados_mensuales[c]["amplitud_zona_confort"] for c in claves],
            weights=pesos)

    horas_validas_anio = horas_validas.groupby(level=0).sum()
    horas_anio = {a: 8784 if pd.Timestamp(a, 12, 31).is_leap_year else 8760
                  for a in seleccion}
    incompletos = [a for a in seleccion
                   if horas_validas_anio.get(a, 0) / horas_anio[a] < 0.8]
    return tn_mes, amp_mes, incompletos


def _sin_nan(arr):
    """NaN → None (JSON null): el comm de shinywidgets serializa con JSON
    estricto y truena con NaN; Plotly trata null igual que NaN (hueco)."""
    return np.where(np.isnan(arr), None, arr).tolist()


def _clasificar_confort(vals, lim_inferior, lim_superior):
    """Matriz de categorías (0=frío, 1=confort, 2=calor; NaN=sin datos)."""
    cat = np.select([vals < lim_inferior, vals > lim_superior],
                    [0.0, 2.0], default=1.0)
    cat[np.isnan(vals)] = np.nan
    nombres = np.select([vals < lim_inferior, vals > lim_superior],
                        [t("comfort.cat.cold"), t("comfort.cat.heat")],
                        default=t("comfort.cat.comfort"))
    return cat, nombres


def plot_heatmap_zona_confort_Morillon(years, data, modo="mes", resultados_mensuales=None, col_temp='tdb'):
    if resultados_mensuales is None:
        resultados_mensuales = temp_neutralidad_Morillon(data=data, t_column=col_temp)
    
    data = data.copy()
    data.index = pd.to_datetime(data.index)
    # promedio horario real: el reindex puntual anterior tomaba solo la
    # lectura de cada en-punto y descartaba el resto de las mediciones
    data = data.resample('h').mean()

    # Validaciones
    if not isinstance(data.index, pd.DatetimeIndex):
        raise TypeError("El índice del DataFrame debe ser un DateTimeIndex.")
    if col_temp not in data.columns:
        raise ValueError(f"La columna '{col_temp}' no existe en el DataFrame.")
    if data.empty:
        raise ValueError("El DataFrame de entrada está vacío.")

    if isinstance(years, int):
        years = [years]
    if not all(isinstance(a, int) for a in years):
        raise ValueError("Los valores del parámetro 'years' deben ser enteros (años).")
    
    disponibles = {a for a, _ in resultados_mensuales}
    seleccion = [a for a in years if a in disponibles]
    no_encontrados = [a for a in years if a not in disponibles]
    if not seleccion:
        raise ValueError(f"Ninguno de los años especificados en 'years' se encuentra en los resultados: {no_encontrados}")

    tn_mes, amp_mes, incompletos = \
        _zona_confort_ponderada(seleccion, resultados_mensuales, data, col_temp)

    # Configuración del gráfico
    meses_dict = _MESES

    if modo == "mes":
        data = data[data.index.year.isin(seleccion)]
        horas = data.index.floor("h").strftime("%H:%M")
        meses = data.index.strftime("%m")
        matriz = data[col_temp].groupby([meses, horas]).mean().unstack().T
        col_etiquetas = matriz.columns.tolist()
        etiquetas_x = [meses_dict.get(m, m) for m in col_etiquetas]
        meses_col = [int(m) for m in col_etiquetas]
    elif modo == "semana":
        data = data[data.index.year.isin(seleccion)]
        semanas = data.index.to_series().dt.to_period("W")
        horas = data.index.floor("h").strftime("%H:%M")
        etiquetas = semanas.astype(str)  # ahora incluye año + número de semana, ej: '2023-W01'
        matriz = data[col_temp].groupby(by=[etiquetas, horas]).mean().unstack().T
        col_etiquetas = matriz.columns.tolist()
        
        inicio_semana = semanas.dt.start_time
        meses_semana = inicio_semana.dt.month.astype(str).str.zfill(2)
        semana_a_mes = meses_semana.map(meses_dict)
        semana_a_mes.index = etiquetas
        semana_a_mes = semana_a_mes[~semana_a_mes.index.duplicated()]

        # mes (número) de cada columna-semana, para la zona mensual
        mes_num_semana = inicio_semana.dt.month
        mes_num_semana.index = etiquetas
        mes_num_semana = mes_num_semana[~mes_num_semana.index.duplicated()]
        meses_col = [int(mes_num_semana.get(sem, 0)) for sem in col_etiquetas]
        
        meses_ordenados = [semana_a_mes.get(sem, '') for sem in col_etiquetas]
        etiquetas_x = []
        ultimo = None
        for mes in meses_ordenados:
            if mes != ultimo:
                etiquetas_x.append(mes)
                ultimo = mes
            else:
                etiquetas_x.append("")

    else:
        raise ValueError("El modo debe ser 'mes' o 'semana'")

    if matriz.isna().all().all():
        raise ValueError("La matriz de datos está vacía o llena de NaNs.")

    # límites de la zona de confort POR COLUMNA (la zona de Morillón es
    # mensual); si a una columna no le corresponde zona (p. ej. semana
    # que arranca en un mes sin datos), usa el promedio de las demás
    tn_def = float(np.mean(list(tn_mes.values())))
    amp_def = float(np.mean(list(amp_mes.values())))
    lim_inferior = np.array([tn_mes.get(m, tn_def) - amp_mes.get(m, amp_def) / 2
                             for m in meses_col])
    lim_superior = np.array([tn_mes.get(m, tn_def) + amp_mes.get(m, amp_def) / 2
                             for m in meses_col])

    # porcentajes por categoría: celdas mes-hora ponderadas por días del mes
    # (en modo semana todas las columnas pesan igual)
    vals = matriz.values
    if modo == "mes":
        dias_mes = {'01': 31, '02': 28, '03': 31, '04': 30, '05': 31,
                    '06': 30, '07': 31, '08': 31, '09': 30, '10': 31,
                    '11': 30, '12': 31}
        pesos_col = np.array([dias_mes.get(m, 30) for m in col_etiquetas],
                             dtype=float)
    else:
        pesos_col = np.ones(len(col_etiquetas))
    pesos = np.tile(pesos_col, (vals.shape[0], 1))
    total = pesos.sum()
    validos = ~np.isnan(vals)
    pct_frio = pesos[validos & (vals < lim_inferior)].sum() / total * 100
    pct_calor = pesos[validos & (vals > lim_superior)].sum() / total * 100
    pct_sin = pesos[~validos].sum() / total * 100
    pct_confort = 100 - pct_frio - pct_calor - pct_sin

    # clasificación por celda: 0 = frío, 1 = confort, 2 = calor
    cat, nombres = _clasificar_confort(vals, lim_inferior, lim_superior)

    x_vals = etiquetas_x if modo == "mes" else col_etiquetas
    horas = matriz.index.tolist()

    fig = go.Figure(go.Heatmap(
        z=_sin_nan(cat),
        x=x_vals,
        y=horas,
        zmin=-0.5, zmax=2.5,
        colorscale=_COLORSCALE_CONFORT,
        customdata=_sin_nan(vals),
        text=nombres,
        hovertemplate=t("comfort.hover.heatmap"),
        hoverongaps=False,
        colorbar=dict(
            tickvals=[0, 1, 2],
            ticktext=[f'{t("comfort.cat.cold")} ({pct_frio:.0f}%)',
                      f'{t("comfort.cat.comfort")} ({pct_confort:.0f}%)',
                      f'{t("comfort.cat.heat")} ({pct_calor:.0f}%)'],
        ),
    ))

    # subtítulo: rango de la Tn mensual y envolvente de las zonas
    tn_min, tn_max = min(tn_mes.values()), max(tn_mes.values())
    tn_txt = (f"{tn_min:.1f}" if f"{tn_min:.1f}" == f"{tn_max:.1f}"
              else f"{tn_min:.1f}–{tn_max:.1f}")
    low_txt = f"{lim_inferior.min():.1f}"
    high_txt = f"{lim_superior.max():.1f}"

    n = len(seleccion)
    if n == 1:
        encabezado = t("comfort.plot.zone_year", year=seleccion[0])
        subtitulo = t("comfort.plot.zone_sub", tn=tn_txt,
                      low=low_txt, high=high_txt)
        if incompletos:
            subtitulo += t("comfort.warn.low_coverage")
    else:
        anios = f"{min(seleccion)}–{max(seleccion)}"
        encabezado = t("comfort.plot.zone_years", years=anios)
        subtitulo = (t("comfort.plot.zone_sub", tn=tn_txt,
                       low=low_txt, high=high_txt)
                     + t("comfort.plot.zone_sub_navg", n=n))
        if incompletos:
            subtitulo += t("comfort.warn.low_coverage_years",
                           years=", ".join(map(str, incompletos)))
    if pct_sin >= 0.5:
        subtitulo += t("comfort.warn.no_data_pct", pct=f"{pct_sin:.0f}")

    fig.update_layout(
        title=dict(text=f"{encabezado}<br><sup>{subtitulo}</sup>"),
        xaxis=dict(title=t("comfort.axis.month_of_year") if modo == "mes"
                   else t("comfort.axis.week_of_year")),
        yaxis=dict(title=t("common.axis.hour_of_day"), autorange="reversed",
                   tickmode="array", tickvals=horas[::3]),
        plot_bgcolor="black",   # los NaN quedan negros = sin datos
        template="plotly_white",
        height=580,
        # margen para el título de hasta 3 líneas (subtítulo + ⚠ cobertura)
        margin=dict(t=120, b=60),
    )
    if modo == "semana":
        # una etiqueta por mes; el resto de las semanas van en blanco
        fig.update_xaxes(tickmode="array", tickvals=col_etiquetas,
                         ticktext=etiquetas_x)
    return fig


# Esta funcion no grafica nada pero ayuda a otras a hacerlo
# Funciones DDH
def DDH_calc(start_time, end_time, modelo, weather_df_1, t_column='tdb', w_column='ws'):
    """Calcula los grados-día de enfriamiento y calefacción"""

    weather_df = weather_df_1[[t_column, w_column]].copy()
    weather_df = weather_df.loc[start_time:end_time]
    weather_df = weather_df.resample('h').mean()

    # el disconfort se mide desde el BORDE de la zona de confort de cada
    # modelo (no desde su centro): dentro de la zona el DDH es cero y la
    # hora cuenta como confort
    if modelo == 'Morillon':
        # zona de confort del MES de cada hora (Tn y amplitud mensuales)
        resultados_mensuales = temp_neutralidad_Morillon(weather_df_1, t_column)
        tn = pd.Series({k: v["temp_neutralidad"]
                        for k, v in resultados_mensuales.items()})
        amp = pd.Series({k: v["amplitud_zona_confort"]
                         for k, v in resultados_mensuales.items()})

        claves = pd.MultiIndex.from_arrays([weather_df.index.year,
                                            weather_df.index.month])
        tn_h = tn.reindex(claves).to_numpy()
        if np.isnan(tn_h).all():
            raise ValueError("Ningún mes del periodo tiene resultados de Morillón")
        medio = amp.reindex(claves).to_numpy() / 2
        weather_df["DDH_heat"] = (weather_df[t_column] - (tn_h + medio)).clip(lower=0)
        weather_df["DDH_cold"] = ((tn_h - medio) - weather_df[t_column]).clip(lower=0)

    elif modelo == 'ASHRAE_55':
        # zona = banda de aceptabilidad del 80% (T꜀ ± 3.5 °C), por día
        df = get_ASHRAE_55_temperatures(weather_df, t_column, w_column)
        df.index = pd.to_datetime(df.index)
        weather_df.index = pd.to_datetime(weather_df.index)
        df['fecha_sin_hora'] = df.index.date
        weather_df['fecha_sin_hora'] = weather_df.index.date
        up_dict = df.set_index('fecha_sin_hora')['tmp_cmf_80_up'].to_dict()
        low_dict = df.set_index('fecha_sin_hora')['tmp_cmf_80_low'].to_dict()
        weather_df['DDH_heat'] = (weather_df[t_column] - weather_df['fecha_sin_hora'].map(up_dict)).clip(lower=0)
        weather_df['DDH_cold'] = (weather_df['fecha_sin_hora'].map(low_dict) - weather_df[t_column]).clip(lower=0)
        weather_df = weather_df.drop([w_column, 'fecha_sin_hora'], axis=1)

    else:
        # fallar aquí, donde se sabe qué valores son válidos — sin esto
        # un modelo mal escrito revienta después con KeyError: 'DDH_heat'
        raise ValueError(
            f"Modelo desconocido: {modelo!r}; use 'Morillon' o 'ASHRAE_55'")

    # confort: horas medidas con DDH cero hacia ambos lados
    weather_df['horas_confort'] = (
        weather_df[t_column].notna()
        & (weather_df['DDH_heat'] == 0) & (weather_df['DDH_cold'] == 0)
    ).astype(int)

    # Agrupación diaria
    weather_df = weather_df.groupby(weather_df.index.date)[["DDH_heat", "DDH_cold", "horas_confort"]].sum()
    weather_df.index = pd.to_datetime(weather_df.index)
    full_index = pd.date_range(start=weather_df.index.min(), end=weather_df.index.max(), freq='D')
    weather_df = weather_df.reindex(full_index)

    return weather_df

def _cobertura_horaria(data, inicio, fin, t_column='tdb'):
    """Fracción de horas del periodo con medición de *t_column* (0–1)."""
    horas = data[t_column].loc[inicio:fin].resample('h').mean().notna().sum()
    esperadas = pd.date_range(inicio, pd.Timestamp(fin) + pd.Timedelta(days=1),
                              freq='h', inclusive='left')
    return horas / len(esperadas)


def _etiqueta_periodo(inicio, fin, cobertura):
    """"año YYYY"/"ini a fin" + cobertura, con ⚠ si es menor a 80%."""
    periodo = (t("comfort.label.year", year=inicio[:4])
               if inicio[:4] == fin[:4]
               else t("comfort.label.range", start=inicio, end=fin))
    aviso = " ⚠" if cobertura < 0.8 else ""
    return t("comfort.label.coverage", period=periodo,
             coverage=f"{cobertura:.0%}", warn=aviso)


def graficar_DDH(inicio, fin, modelo, weather_df_1, t_column='tdb', w_column='ws'):
    """Genera gráfico de barras horizontales de DDH para un periodo"""
    DDH = DDH_calc(weather_df_1=weather_df_1, t_column=t_column, w_column=w_column,
                  start_time=inicio, end_time=fin, modelo=modelo)

    df_periodo = DDH.loc[inicio:fin]
    suma = df_periodo.sum()

    # frío/calor en °C·h; confort en horas dentro de la zona (unidad propia)
    labels = [t("comfort.cat.cold"), t("comfort.cat.comfort"), t("comfort.cat.heat")]
    values = [suma['DDH_cold'], suma['horas_confort'], suma['DDH_heat']]
    unidades = ['°C·h', 'h', '°C·h']
    colors = ['#1565c0', '#66bb6a', '#e53935']

    fig, ax = plt.subplots(figsize=(10, 4))
    y = np.arange(len(labels))
    ax.barh(y, values, color=colors, edgecolor='white', linewidth=0.5)
    for yi, v, u in zip(y, values, unidades):
        ax.text(v, yi, f' {v:,.0f} {u}', va='center', fontsize=9)
    ax.set_xlim(right=max(values) * 1.15)   # aire para las etiquetas

    cobertura = _cobertura_horaria(weather_df_1, inicio, fin, t_column)
    ax.set_title(t("comfort.plot.ddh_title", model=modelo) + "\n"
                 + _etiqueta_periodo(inicio, fin, cobertura))
    ax.set_xlabel(t("comfort.axis.ddh"))
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    # motor 'tight' persistente: Shiny (render.plot) redimensiona la figura al
    # contenedor antes de dibujar y solo re-ajusta márgenes si la figura no
    # tiene motor de layout; plt.tight_layout() dejaba uno 'placeholder' con
    # los márgenes fijos del figsize original y el título se cortaba.
    fig.set_layout_engine("tight")
    return fig


# ---------- UTCI ----------
# límites de las categorías de estrés térmico (°C, bordes [a, b))
_UTCI_BINS = [-np.inf, -40, -27, -13, 0, 9, 26, 32, 38, 46, np.inf]


def utci_horario(data, tr_col=None, t_col='tdb', ws_col='ws', rh_col='rh'):
    """UTCI vectorizado (una llamada por periodo) + horas excluidas.

    Sin ``try/except``: un error real de pythermalcomfort debe verse,
    no volverse NaN silencioso. El viento de la estación se lleva a su
    equivalente a 10 m (viento_a_altura), la altura de REFERENCIA del
    polinomio UTCI — el polinomio ya baja internamente a nivel de
    peatón; pasarle viento a 1.5 m lo corregiría dos veces.
    ``limit_inputs`` de la librería devuelve NaN donde la medición sale
    del rango de validez (el caso común aquí: viento a 10 m < 0.5 m/s
    en noches en calma); esas horas se cuentan para reportarse en la
    figura — no se acotan al mínimo del polinomio.

    Sin *tr_col*: Tmrt = temperatura del aire (condición "a la sombra").

    Returns
    -------
    (valores, n_fuera, n_calma) : UTCI por fila (NaN = sin medición o
        fuera de validez), horas CON medición fuera de validez, y
        cuántas de ellas son por viento en calma.
    """
    tdb = data[t_col].to_numpy(dtype=float)
    tr = data[tr_col].to_numpy(dtype=float) if tr_col else tdb
    v = viento_a_altura(data[ws_col].to_numpy(dtype=float), _Z_UTCI)
    rh = data[rh_col].to_numpy(dtype=float)

    vals = np.asarray(utci(tdb=tdb, tr=tr, v=v, rh=rh).utci, dtype=float)

    con_medicion = ~(np.isnan(tdb) | np.isnan(tr)
                     | np.isnan(v) | np.isnan(rh))
    fuera = con_medicion & np.isnan(vals)
    calma = fuera & (v < 0.5)
    return vals, int(fuera.sum()), int(calma.sum())



def plot_utci(inicio, fin, data, exposicion="sombra"):
    """Horas por categoría de estrés UTCI en el periodo.

    exposicion="sombra": Tmrt = temperatura del aire (sin carga solar).
    exposicion="sol": Tmrt = Taire + ΔTmrt con las ecuaciones de SolarCal
    (ASHRAE 55): la componente directa con el DNI medido y la altura solar
    (proyección fp de persona de pie, vía pythermalcomfort.solar_gain con
    f_svv=0 para aislarla), y las componentes difusa y reflejada con DHI y
    GHI MEDIDAS en lugar de la estimación interna 0.2·DNI del modelo —
    en esos dos términos no interviene fp y f_eff se cancela:
    ΔTmrt_dif+refl = 0.5·(DHI + albedo·GHI)·(asw/0.95)/hr.
    Supuestos: cuerpo totalmente expuesto (f_bes=1), cielo completo a la
    vista (f_svv=1), absortividad piel/ropa asw=0.7, sol de costado
    (sharp=90°), albedo del suelo 0.2, hr=6 W/m²K. Horas diurnas sin
    medición de radiación quedan NaN (no se inventa) y no se cuentan.
    """
    data = data.loc[inicio:fin].copy()
    data = data.resample('h').mean()

    tr_col = None
    if exposicion == "sol":
        faltantes = [c for c in ("dni", "dhi", "ghi") if c not in data.columns]
        if faltantes:
            raise ValueError(f"La exposición 'sol' requiere: {faltantes}")
        alt = solar_position(data.index)["elevation"]
        delta_mrt = pd.Series(0.0, index=data.index)
        dia = alt > 0

        # componente directa (usa la proyección fp de SolarCal)
        con_dni = dia & (data['dni'] > 0)   # False donde dni es NaN
        if con_dni.any():
            sg = solar_gain(
                sol_altitude=alt[con_dni].tolist(),
                sharp=[90.0] * int(con_dni.sum()),
                sol_radiation_dir=data.loc[con_dni, 'dni'].tolist(),
                sol_transmittance=1, f_svv=0, f_bes=1,   # f_svv=0: solo directa
                asw=0.7, posture='standing', floor_reflectance=0.0,
            )
            delta_mrt.loc[con_dni] += np.asarray(sg.delta_mrt, dtype=float)

        # componentes difusa y reflejada con DHI/GHI medidas (mismas
        # ecuaciones de SolarCal, sin fp; asw=0.7, lw=0.95, hr=6, albedo=0.2)
        delta_mrt.loc[dia] += (
            0.5 * (data.loc[dia, 'dhi'] + 0.2 * data.loc[dia, 'ghi'])
            * (0.7 / 0.95) / 6
        )

        # de día sin medición completa de radiación: NaN honesto
        sin_rad = dia & (data['dni'].isna() | data['dhi'].isna()
                         | data['ghi'].isna())
        delta_mrt[sin_rad] = np.nan
        data['tr'] = data['tdb'] + delta_mrt
        tr_col = 'tr'

    utci_vals, n_fuera, n_calma = utci_horario(data, tr_col=tr_col)

    categorias = [t("comfort.utci.extreme_cold"), t("comfort.utci.very_strong_cold"),
                  t("comfort.utci.strong_cold"), t("comfort.utci.moderate_cold"),
                  t("comfort.utci.slight_cold"), t("comfort.utci.no_stress"),
                  t("comfort.utci.moderate_heat"), t("comfort.utci.strong_heat"),
                  t("comfort.utci.very_strong_heat"), t("comfort.utci.extreme_heat")]
    colores_cat = ['#1a237e', '#1565c0', '#42a5f5', '#80deea', '#b2ebf2',
                   '#66bb6a', '#fdd835', '#fb8c00', '#e53935', '#b71c1c']

    conteo = (pd.cut(utci_vals, bins=_UTCI_BINS, labels=categorias,
                     right=False)
              .value_counts().reindex(categorias, fill_value=0))

    fig, ax = plt.subplots(figsize=(10, 6))
    y = np.arange(len(categorias))
    ax.barh(y, conteo.values, color=colores_cat, edgecolor='white', linewidth=0.5)

    etiqueta_exp = (t("comfort.utci.in_sun") if exposicion == "sol"
                    else t("comfort.utci.in_shade"))
    cobertura = _cobertura_horaria(data, inicio, fin)
    titulo = (t("comfort.plot.utci_title", exposure=etiqueta_exp) + "\n"
              + _etiqueta_periodo(inicio, fin, cobertura))
    if n_fuera:
        titulo += "\n" + t("comfort.warn.utci_out_of_range",
                           n=n_fuera, calm=n_calma)
    ax.set_title(titulo, fontsize=10)
    ax.set_xlabel(t("comfort.axis.time_h"))
    ax.set_yticks(y)
    ax.set_yticklabels(categorias)
    # motor 'tight' persistente: Shiny (render.plot) redimensiona la figura al
    # contenedor antes de dibujar y solo re-ajusta márgenes si la figura no
    # tiene motor de layout; plt.tight_layout() dejaba uno 'placeholder' con
    # los márgenes fijos del figsize original y el título se cortaba.
    fig.set_layout_engine("tight")
    return fig
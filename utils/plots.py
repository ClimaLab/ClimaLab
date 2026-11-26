import pandas as pd
import plotly.graph_objects as go
from windrose import WindroseAxes
from matplotlib.gridspec import GridSpec   

from plotly.subplots import make_subplots

from utils.config import STATUS_VALUES, STATUS_COLORS
from utils.db import query_valid
from utils.mean_year import load_mean_year, mean_year_mtime
from utils.i18n import t

import missingno as msno
import matplotlib


matplotlib.use("Agg")
import matplotlib.pyplot as plt




# Enable dynamic resampling when working in widget based environments
# register_plotly_resampler(mode="widget")


# variables del año promedio que dibuja la figura de Statistics; la nota
# de años de registro del Explorer reporta la cobertura de estas mismas
MEAN_YEAR_PLOT_COLUMNS = ["tdb", "ghi"]

_mean_year_daily = None        # (temp_daily, ghi_daily)
_mean_year_fig = None
_mean_year_mtime = None


def _get_mean_year_daily():
    """Load and cache daily aggregates (temperatura e insolación GHI).

    Devuelve ``(temp, ghi)`` o ``None`` si aún no existe mean-year.parquet
    (instalación fresca — SW-7). El caché se invalida si el parquet cambió
    en disco (la app de administración lo regenera tras cada
    ingesta/etiquetado/borrado).
    """
    global _mean_year_daily, _mean_year_fig, _mean_year_mtime
    mtime = mean_year_mtime()
    if mtime is None:
        return None
    if _mean_year_daily is None or mtime != _mean_year_mtime:
        df = load_mean_year(columns=MEAN_YEAR_PLOT_COLUMNS)
        if df is None:
            return None
        temp = df["tdb"].resample("D").agg(["min", "max", "mean"])
        # insolación diaria (kWh/m²·día): promedio del día × 24 h / 1000 —
        # independiente de la resolución de muestreo
        ghi = df["ghi"].resample("D").mean() * 24 / 1000
        _mean_year_daily = (temp, ghi)
        _mean_year_fig = None          # la figura deriva del daily: rehacer
        _mean_year_mtime = mtime
    return _mean_year_daily


# Tope de puntos DIBUJADOS por traza: con archivos grandes (el consolidado
# trae 5.65M de filas) rasterizar millones de puntos tarda minutos y tira
# la sesión. Decimar solo afecta la visualización — el QC, los conteos de
# las leyendas y la base usan siempre los datos completos.
_PLOT_MAX_POINTS = 100_000


def _decimar(obj, max_puntos: int = _PLOT_MAX_POINTS):
    """Rebana *obj* (df o serie) a lo más ``max_puntos`` filas equiespaciadas."""
    if len(obj) <= max_puntos:
        return obj
    paso = -(-len(obj) // max_puntos)   # ceil
    return obj.iloc[::paso]


def plot_missingno(df: pd.DataFrame):
    """Matriz de huecos (decimada por filas para archivos grandes)."""
    fig, ax = plt.subplots()
    fig = msno.matrix(_decimar(df), ax=ax, fontsize=7, sparkline=False)
    return fig


def plot_all(df: pd.DataFrame, columns: list[str] | None = None):
    """Plot selected columns of *df* using Matplotlib."""

    if columns is None:
        columns = list(df.columns)

    fig, ax = plt.subplots()

    for column in columns:
        serie = _decimar(df[column])
        ax.plot(serie, label=column)

    if columns:
        ax.legend()

    return fig


def plot_qc_series(long_qc: pd.DataFrame, variable: str):
    """Serie de una variable con los valores etiquetados encima (QC.md E).

    Línea gris = todos los valores (contexto temporal); encima, un scatter
    por status ≠ valid con los colores de config.STATUS_COLORS y el conteo
    en la leyenda. Responde la pregunta del paso 2: ¿las marcas son rachas
    o puntos sueltos?
    """
    sub = long_qc[long_qc["variable"] == variable]
    fig, ax = plt.subplots()
    linea = _decimar(sub)
    # la línea de contexto lleva el color de valid (STATUS_COLORS, única
    # fuente): el grueso de la serie es válido y los etiquetados van
    # encima con su propio color — gris implicaría un status que no existe
    n_valid = int((sub["status"] == "valid").sum())
    ax.plot(linea["date"], linea["value"], lw=0.6,
            color=STATUS_COLORS["valid"], alpha=0.8, zorder=1,
            label=f"valid ({n_valid:,})")
    for status in STATUS_VALUES:
        if status in ("valid", "missing"):   # missing = NaN: nada que dibujar
            continue
        pts = sub[sub["status"] == status]
        if len(pts):
            # la leyenda lleva el conteo REAL; el scatter va decimado.
            # alpha: con archivos largos el scatter opaco taparía la línea
            dib = _decimar(pts, _PLOT_MAX_POINTS // 2)
            ax.scatter(dib["date"], dib["value"], s=5, alpha=0.5,
                       color=STATUS_COLORS[status], zorder=2,
                       label=f"{status} ({len(pts):,})")
    ax.set_ylabel(variable)
    ax.legend(loc="upper left", fontsize=8)
    fig.autofmt_xdate()
    return fig


def plot_explorer_matplotlib(fechas, alias_dict=None):

    # carga vía el acceso único (solo valid, noche⇒0)
    df = query_valid(fechas=fechas)

    # guarda SW-7: rango sin datos o variables faltantes → figura-mensaje
    # (antes: TypeError/KeyError y panel roto)
    needed = ("tdb", "rh", "p_atm", "dni", "ghi", "dhi", "ws", "wd")
    faltan = [c for c in needed if c not in df.columns]
    if df.empty or faltan:
        fig, ax = plt.subplots()
        msg = t("common.msg.no_data_range")
        if not df.empty and faltan:
            msg += f"\n({', '.join(faltan)})"
        ax.text(0.5, 0.5, msg, ha="center", va="center",
                transform=ax.transAxes)
        ax.set_axis_off()
        return fig

    fecha_min = df.index.min()
    fecha_max = df.index.max()
    delta_dias = fecha_max - fecha_min
    if delta_dias <= pd.Timedelta('90D'):


        # 3) Figure + GridSpec
        fig = plt.figure()
        # fig.set_constrained_layout(True)

        gs = GridSpec(
            nrows=4,
            ncols=2,
            width_ratios=[4, 1],
            height_ratios=[1, 1, 1, 1],
            #    wspace=0.1, hspace=0.1,
            figure=fig,
        )

        ax_tdb = fig.add_subplot(gs[0, 0])
        ax_rh = fig.add_subplot(gs[1, 0], sharex=ax_tdb)
        ax_p = fig.add_subplot(gs[2, 0], sharex=ax_tdb)
        ax_i = fig.add_subplot(gs[3, 0], sharex=ax_tdb)
        ax_wind = fig.add_subplot(gs[:, 1], projection="windrose")


        # Graficar temperatura
        ax_tdb.plot(df.index, df.tdb, label="tdb", c="k", alpha=0.8)
        ax_tdb.set_ylabel(t("plots.axis.temperature"))
        ax_tdb.legend(loc="upper left")

        # Graficar presión
        ax_p.plot(df.p_atm, label="p_atm", alpha=0.8)
        ax_p.set_ylabel(t("plots.axis.pressure"))
        ax_p.legend(loc="upper left")

        # Graficar Is
        ax_i.plot(df.index, df.ghi, label="ghi")
        ax_i.plot(df.index, df.dni, label="dni")
        ax_i.plot(df.index, df.dhi, label="dhi")
        ax_i.set_ylabel(t("plots.axis.irradiance"))
        ax_i.legend(loc="upper left")

        # Graficar humedad relativa hr
        ax_rh.plot(df.rh, label="rh")
        ax_rh.set_ylim(0, 100)
        ax_rh.set_ylabel(t("plots.axis.rh"))
        ax_rh.legend()

        # 5) Rosa de vientos
        ax_wind.bar(df.wd, df.ws, normed=True, opening=0.8, edgecolor="white")
        ax_wind.set_title(t("plots.windrose.title"))

        # 6) Formato de fecha en eje X
        fig.autofmt_xdate()
    else:
        
        tdb = df.resample('D').tdb.agg(['max','min','mean'])
        rh = df.resample('D').rh.agg(['max','min','mean'])
        p = df.resample('D').p_atm.agg(['max','min','mean'])


        fig = plt.figure()
        # fig.set_constrained_layout(True)

        gs = GridSpec(
        nrows=4,
        ncols=2,
        width_ratios=[4, 1],
        height_ratios=[1, 1, 1, 1],
        #    wspace=0.1, hspace=0.1,
        figure=fig,
        )

        ax_tdb = fig.add_subplot(gs[0, 0])
        ax_rh = fig.add_subplot(gs[1, 0], sharex=ax_tdb)
        ax_p = fig.add_subplot(gs[2, 0], sharex=ax_tdb)
        ax_i = fig.add_subplot(gs[3, 0], sharex=ax_tdb)
        ax_wind = fig.add_subplot(gs[:, 1], projection="windrose")


        # Graficar temperatura
        ax_tdb.fill_between(
            tdb.index,
            tdb['min'],    # columna “min”
            tdb['max'],    # columna “max”
            alpha=0.3,
            color='k',
            label='tdb'
        )
        ax_tdb.plot(
            tdb.index,
            tdb['mean'],   # columna “mean”
            color='k',
            lw=1.5
        )
        

        ax_tdb.set_ylabel(t("plots.axis.temperature"))
        ax_tdb.legend(loc="upper left")

        # Graficar hr
        ax_rh.fill_between(
            rh.index,
            rh['min'],    # columna “min”
            rh['max'],    # columna “max”
            alpha=0.3,
        )
        ax_rh.plot(
            rh.index,
            rh['mean'],   # columna “mean”
            color='k',
            lw=1.5,
        )
        ax_rh.set_ylabel(t("plots.axis.rh"))

        
        # Graficar P
        ax_p.fill_between(
            p.index,
            p['min'],    # columna “min”
            p['max'],    # columna “max”
            alpha=0.3,
        )
        ax_p.plot(
            p.index,
            p['mean'],   # columna “mean”
            color='k',
            lw=1.5,
        )
        ax_p.set_ylabel(t("plots.axis.pressure"))

        # Graficar Is
        ax_i.plot(df.index, df.ghi, label="ghi")
        ax_i.plot(df.index, df.dni, label="dni")
        ax_i.plot(df.index, df.dhi, label="dhi")
        ax_i.set_ylabel(t("plots.axis.irradiance"))
        ax_i.legend(loc="upper left")


        # 5) Rosa de vientos
        ax_wind.bar(df.wd, df.ws, normed=True, opening=0.8, edgecolor="white")
        ax_wind.set_title(t("plots.windrose.title"))

        # 6) Formato de fecha en eje X
        fig.autofmt_xdate()


    return fig


def plot_mean_year_plotly():
    """Año promedio: temperatura (arriba) e insolación GHI diaria (abajo)."""
    global _mean_year_fig
    # _get_mean_year_daily corre primero: invalida _mean_year_fig si el
    # parquet cambió en disco
    daily = _get_mean_year_daily()
    if daily is None:
        # instalación fresca: figura-mensaje en vez de FileNotFoundError
        fig = go.Figure()
        fig.add_annotation(xref="paper", yref="paper", x=0.5, y=0.5,
                           text=t("common.msg.no_mean_year"), showarrow=False)
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        return fig
    temp, ghi = daily
    if _mean_year_fig is not None:
        return _mean_year_fig

    daily = temp.copy()
    daily["range"] = daily["max"] - daily["min"]
    daily = daily.reset_index().rename(columns={"index": "date"})
    # fechas como texto ISO: datetime64 se serializa como entero de época
    # en el widget y rompe el eje; el año no se muestra (tickformat abajo)
    daily["date"] = daily["date"].dt.strftime("%Y-%m-%d")
    ghi_x = ghi.index.strftime("%Y-%m-%d")

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        vertical_spacing=0.05)

    # fila 1: barra "range" (min→max) + línea de promedio diario
    fig.add_trace(go.Bar(
        x=daily['date'],
        y=daily['range'],
        base=daily['min'],
        customdata=daily['max'],
        marker=dict(color='rgba(255,0,0,0.2)'),
        showlegend=False,
        hovertemplate='Min: %{base:.2f}°C<br>Max: %{customdata:.2f}°C<extra></extra>'
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=daily['date'],
        y=daily['mean'],
        mode='lines',
        line=dict(color='red', width=1),
        showlegend=False,
        hovertemplate=t("plots.hover.avg")
    ), row=1, col=1)

    # fila 2: insolación GHI diaria, una barra por día
    fig.add_trace(go.Bar(
        x=ghi_x,
        y=ghi,
        marker=dict(color='rgba(255,165,0,0.35)'),
        showlegend=False,
        hovertemplate=t("plots.hover.ghi")
    ), row=2, col=1)
    # promedio anual de la insolación diaria: punteada, mismo color
    fig.add_hline(
        y=float(ghi.mean()), row=2, col=1,
        line=dict(color='orange', width=2, dash='dash'),
        annotation_text=t("plots.annot.avg_ghi", value=f"{ghi.mean():.2f}"),
        annotation_position='top left',
    )

    # layout: hover unificado y range slider en el eje inferior (compartido);
    # sin año en ticks ni hover — el año promedio no es de un año real
    eje_sin_anio = dict(type='date', tickformat='%d %b', hoverformat='%d %b')
    fig.update_layout(
        title=t("plots.mean_year.title"),
        yaxis=dict(title=t("common.axis.temperature")),
        yaxis2=dict(title=t("plots.axis.ghi_insolation")),
        xaxis=eje_sin_anio,
        xaxis2=dict(
            title=t("common.axis.date"),
            rangeslider=dict(visible=True),
            **eje_sin_anio,
        ),
        margin=dict(t=60, b=100),
        hovermode='x unified'
    )

    _mean_year_fig = fig
    return fig
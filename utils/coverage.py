"""Cobertura temporal de la base: % de mediciones ÚTILES por día × variable.

Útil = medición usable (``value IS NOT NULL`` y status en
``config.USABLE_STATUSES`` — valid y suspect) contra
la cadencia inferida **de cada variable** — la ingesta guarda los huecos
del logger como filas NULL con status valid, así que contar filas
sobreestima; y cada sensor tiene su propio ritmo (verificado 2026-07-11,
D13: irradiancias a 1 min, viento a 5 min, tdb/rh/p_atm a 10 min, lluvia a
60 min hasta ~2020), así que medir a todos contra la malla más rápida
castigaría injustamente a los lentos. La cadencia se infiere por día con la
MODA de los deltas (robusta hasta que la cadencia real deja de ser
pluralidad; la mediana se auto-perdona con >50 % de pérdida dispersa), sin
configuración. (La métrica "adquisición" —filas recibidas— se eliminó el
2026-07-15 por decisión del operador; vivió aquí hasta el commit anterior
por si se necesita recuperar.) La agregación corre en DuckDB; a pandas solo
llega la tabla día × variable.
"""

import logging
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go

from .config import db_name, USABLE_STATUSES
from .db_helpers import db_connection
from .i18n import t

log = logging.getLogger(__name__)

_USABLE_SQL = ", ".join(f"'{s}'" for s in USABLE_STATUSES)

_SQL = """
WITH presentes AS (
    -- esqueleto día × variable con filas en la base: un día todo-NULL
    -- debe aparecer con 0, no desaparecer de la matriz
    SELECT date_trunc('day', date) AS dia, variable
    FROM readings GROUP BY 1, 2
),
utiles AS (
    SELECT date, variable FROM readings
    WHERE value IS NOT NULL AND COALESCE(status, 'valid') IN ({usable})
),
-- cadencia POR VARIABLE: MODA de deltas entre muestras útiles
-- consecutivas DENTRO del día — cada sensor contra su propio ritmo
-- (irradiancias a 1 min, tdb a 10 min, lluvia a 60 min: D13). Moda y no
-- mediana: con >50% de pérdida dispersa la mediana salta al delta del
-- hueco y se auto-perdona; la moda identifica la cadencia mientras sea
-- pluralidad (los timestamps van truncados a minuto: sin jitter).
deltas_var AS (
    SELECT variable, date_trunc('day', date) AS dia,
           epoch(date - lag(date) OVER (
               PARTITION BY variable, date_trunc('day', date)
               ORDER BY date)) AS s
    FROM utiles
),
res_var AS (
    SELECT variable, dia, mode(s) AS med
    FROM deltas_var WHERE s IS NOT NULL GROUP BY 1, 2
),
conteos_util AS (
    SELECT date_trunc('day', date) AS dia, variable, COUNT(*) AS n
    FROM utiles GROUP BY 1, 2
)
SELECT p.dia, p.variable,
       -- día con 0 útiles o con 1 sola muestra (sin cadencia inferible): 0
       LEAST(1.0, COALESCE(u.n / (86400.0 / rv.med), 0.0)) AS util
FROM presentes p
LEFT JOIN conteos_util u ON u.dia = p.dia AND u.variable = p.variable
LEFT JOIN res_var rv ON rv.dia = p.dia AND rv.variable = p.variable
ORDER BY p.dia
"""


def daily_coverage(db_path: str = db_name) -> pd.DataFrame:
    """Matriz día × variable con % de cobertura ÚTIL (0–1).

    Única fuente de la métrica de cobertura: el heatmap del Admin, el del
    Explorer y ``db.years_coverage`` (selector de años de confort)
    consumen esta matriz.

    Los días totalmente ausentes entre el primero y el último de la base
    aparecen con 0 — son justo los conjuntos olvidados.
    """
    if not Path(db_path).exists():
        return pd.DataFrame()
    try:
        with db_connection(db_path) as con:
            df = con.execute(_SQL.format(usable=_USABLE_SQL)).fetchdf()
    except duckdb.CatalogException:
        return pd.DataFrame()      # base sin tabla aún (pre-primera ingesta)
    except duckdb.Error:
        log.exception("daily_coverage: fallo leyendo %s", db_path)
        return pd.DataFrame()
    if df.empty:
        return df

    matriz = df.pivot(index="dia", columns="variable", values="util")
    # reindex al calendario completo de días: los ausentes se vuelven 0
    calendario = pd.date_range(matriz.index.min(), matriz.index.max(), freq="D")
    return matriz.reindex(calendario).fillna(0.0)


def aggregate_coverage(matriz: pd.DataFrame, granularidad: str = "dia") -> pd.DataFrame:
    """Agrega la matriz diaria a semana/mes usando el MÍNIMO, no el promedio.

    Anti-dilución: el promedio esconde un día malo entre 29 buenos (97 % →
    verde); con el mínimo, el peor día manda y su semana/mes entero pinta
    rojo — al alejarse, los huecos se exageran en vez de esconderse.
    """
    if granularidad == "semana":
        return matriz.resample("W").min()
    if granularidad == "mes":
        return matriz.resample("ME").min()
    return matriz


def coverage_heatmap(matriz: pd.DataFrame) -> go.Figure:
    """Heatmap interactivo de cobertura (X = días, Y = variables).

    La misma figura sirve al Admin y al Explorer (SW-6c); textos vía i18n.
    Sin título propio: el contexto lo pone quien la aloja (card header en
    Admin; resumen + botón de info en el Explorer).
    """
    fig = go.Figure(go.Heatmap(
        # fechas como strings ISO: los datetime64 a veces se serializan al
        # navegador como enteros epoch (1.7e18) y rompen eje y hover
        x=matriz.index.strftime("%Y-%m-%d").tolist(),
        y=matriz.columns.tolist(),
        z=(matriz.T.to_numpy() * 100).round(1),
        zmin=0, zmax=100,
        colorscale=[(0.0, "#d73027"), (0.5, "#fee08b"), (1.0, "#1a9850")],
        colorbar=dict(title="%"),
        hovertemplate=t("coverage.hover.pct"),
    ))
    fig.update_layout(
        xaxis_title=t("common.axis.date"),
        yaxis_title=t("common.table.variable"),
        xaxis_type="date",
        height=420, margin=dict(l=60, r=20, t=20, b=40),
    )
    return fig

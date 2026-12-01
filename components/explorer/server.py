
from shiny import App, ui, render, reactive, req
import shinyswatch
import io
import pandas as pd
import plotly.graph_objects as go
from utils.plots import (plot_explorer_matplotlib, plot_mean_year_plotly,
                         MEAN_YEAR_PLOT_COLUMNS)
from utils.mean_year import mean_year_bytes, mean_year_years_note
from utils.db import date_range, query_valid, query_with_status
from utils.coverage import daily_coverage, aggregate_coverage, coverage_heatmap
from utils.i18n import t
from shinywidgets import render_plotly
from shinywidgets import output_widget, render_widget



def explorer_server(input, output, session):
    @reactive.effect
    def _refrescar_rango_fechas():
        # una vez por sesión: los selectores llegan al rango vigente de la
        # base (recargar la página basta para ver datos recién ingestados)
        rango = date_range()
        if rango is None:
            return
        lo, hi = pd.to_datetime(rango[0]), pd.to_datetime(rango[1])
        inicio = max(hi - pd.DateOffset(days=120) + pd.Timedelta(days=1), lo)
        for selector in ("fechas", "fechas_descarga"):
            ui.update_date_range(
                selector, start=str(inicio.date()), end=str(hi.date()),
                min=str(lo.date()), max=str(hi.date()),
            )

    def _info_rango():
        # se renderiza por sesión: recargar la página muestra el rango vigente
        rango = date_range()
        if rango is None:
            texto = t("explorer.info.no_data")
        else:
            lo, hi = pd.to_datetime(rango[0]), pd.to_datetime(rango[1])
            texto = t("explorer.info.date_range", start=lo.date(), end=hi.date())
        return ui.h6(texto, class_="text-muted mb-2 text-center")

    @render.ui
    def info_rango_explorer():
        return _info_rango()

    @render.ui
    def info_rango_descarga():
        return _info_rango()

    @output
    @render.plot
    def plot_explorer():
        # fechas es argumento obligatorio: la rama sin argumento era
        # codigo muerto que tronaria; req() cubre el None transitorio
        return plot_explorer_matplotlib(req(input.fechas()))

    def _query_df(fechas):
        # producto de consumo (solo valid, noche⇒0) vía el acceso único
        return query_valid(fechas=fechas)

    def _rango_vacio(df):
        # SW-6b: descarga sin datos → aviso, no un archivo vacío mudo
        if df.empty:
            ui.notification_show(t("common.msg.no_data_range"), type="warning")
            return True
        return False

    # ── Cobertura del rango elegido (SW-6c) ──────────────────────────
    @reactive.calc
    def _matriz_cobertura():
        # 1× por sesión (≈0.3 s sobre la base completa); los renders solo
        # rebanan al rango elegido
        return daily_coverage()

    def _matriz_del_rango():
        m = _matriz_cobertura()
        fechas = input.fechas_descarga()
        if not m.empty and fechas is not None:
            m = m.loc[str(fechas[0]):str(fechas[1])]
        return m

    @render_widget
    def coverage_explorer():
        m = _matriz_del_rango()
        if m.empty:
            fig = go.Figure()
            fig.add_annotation(xref="paper", yref="paper", x=0.5, y=0.5,
                               text=t("common.msg.no_data_range"),
                               showarrow=False)
            fig.update_xaxes(visible=False)
            fig.update_yaxes(visible=False)
            return fig
        # granularidad automática según el tamaño del rango; la agregación
        # usa el MÍNIMO (el peor día manda: los huecos no se diluyen)
        gran = "dia" if len(m) <= 120 else ("semana" if len(m) <= 750 else "mes")
        return coverage_heatmap(aggregate_coverage(m, gran))

    @render.ui
    def coverage_resumen_descarga():
        m = _matriz_del_rango()
        if m.empty:
            return None
        piezas = [ui.tags.span(t("explorer.coverage.range_label"),
                               class_="fw-bold me-2")]
        for var in sorted(m.columns):
            pct = float(m[var].mean())
            clase = "text-danger fw-bold" if pct < 0.8 else "text-muted"
            piezas.append(ui.tags.span(f"{var} {pct:.0%}", class_=clase + " me-2"))
        return ui.tags.div(*piezas, class_="text-center small")

    @output
    @render.download(
        filename=lambda: f"ClimaLab_{input.fechas_descarga()[0]}_{input.fechas_descarga()[1]}.parquet",
        media_type="application/x-parquet",
    )
    def dl_parquet():
        fechas = input.fechas_descarga()
        if fechas is None:
            return
        df = _query_df(fechas)
        if _rango_vacio(df):
            return
        with io.BytesIO() as buf:
            df.to_parquet(buf, index=True, engine="pyarrow")
            buf.seek(0)
            yield buf.getvalue()

    @output
    @render.download(
        filename=lambda: f"ClimaLab_{input.fechas_descarga()[0]}_{input.fechas_descarga()[1]}.csv",
        media_type="text/csv",
    )
    def dl_csv():
        fechas = input.fechas_descarga()
        if fechas is None:
            return
        df = _query_df(fechas)
        if _rango_vacio(df):
            return
        with io.StringIO() as buf:
            df.to_csv(buf, index=True)
            buf.seek(0)
            yield buf.getvalue()

    def _query_df_with_status(fechas):
        """Return wide DataFrame with value + status columns per variable.

        Devuelve None (con aviso ya mostrado) si el rango no tiene datos.
        """
        # producto de auditoría (todas las etiquetas, crudo) vía el acceso único
        df = query_with_status(fechas=fechas)
        if _rango_vacio(df):
            return None

        # Pivot values and status separately, then merge
        df_values = df.pivot(index="date", columns="variable", values="value")
        df_status = df.pivot(index="date", columns="variable", values="status")
        df_status = df_status.rename(columns=lambda c: f"{c}_status")

        # Interleave: tdb, tdb_status, ghi, ghi_status, ...
        cols = []
        for col in df_values.columns:
            cols.append(col)
            status_col = f"{col}_status"
            if status_col in df_status.columns:
                cols.append(status_col)
        result = pd.concat([df_values, df_status], axis=1)[cols]
        return result

    @output
    @render.download(
        filename=lambda: f"ClimaLab_status_{input.fechas_descarga()[0]}_{input.fechas_descarga()[1]}.parquet",
        media_type="application/x-parquet",
    )
    def dl_parquet_status():
        fechas = input.fechas_descarga()
        if fechas is None:
            return
        df = _query_df_with_status(fechas)
        if df is None:
            return
        with io.BytesIO() as buf:
            df.to_parquet(buf, index=True, engine="pyarrow")
            buf.seek(0)
            yield buf.getvalue()

    @render.ui
    def note_mean_year_years():
        # cobertura de las variables que dibuja la figura; None (parquet
        # ausente o de una versión anterior) no muestra nada
        nota = mean_year_years_note(MEAN_YEAR_PLOT_COLUMNS)
        if nota is None:
            return None
        return ui.p(nota, class_="text-muted")

    @output
    @render.download(
        filename="ClimaLab_mean-year.parquet",
        media_type="application/x-parquet",
    )
    def dl_mean_year():
        # el producto completo, tal como está en disco: el promedio y los
        # años de registro por celda (<variable>_years) de todas las
        # variables, no solo el rango que resume la nota
        contenido = mean_year_bytes()
        if contenido is None:
            ui.notification_show(t("common.msg.no_mean_year"), type="warning")
            return
        yield contenido

    @output
    @render_plotly
    def plot_mean_year():
        return plot_mean_year_plotly()


"""Panel de curación del Admin: etiquetado manual y borrado de datos.

Las anomalías se detectan en la INGESTA (capa de QC), no post-ingesta:
la sección de detección sobre la base completa se eliminó por decisión
del operador (2026-07-14).
"""
import faicons as fa
import logging
import asyncio
import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from matplotlib.colors import to_hex
from shiny import render, ui, reactive
from shinywidgets import render_widget, output_widget
from utils.bitacora import delete_data, relabel_ranges, relabel_point_sets
from utils.config import (db_name, STATUS_COLORS, STATUS_VALUES,
                          variables_types, MANUAL_STATUSES)
from utils.db import DATE_RANGE_SQL, LABELABLE_SQL
from utils.db_helpers import db_connection
from utils.i18n import t

log = logging.getLogger(__name__)

# Puente de eventos de la vista previa. shinywidgets manda todos los
# mensajes de un widget por UNA entrada de Shiny, y Shiny solo conserva
# el último valor de cada entrada por ciclo: en un zoom plotly emite
# varios mensajes seguidos y el relayout se pierde. Por eso los eventos
# que importan viajan aquí, cada uno por su propia entrada:
#   status_plot_zoom      {x0, x1} | {reset: true}
#   status_plot_selected  {curve: [...], point: [...]}  (vacíos = sin selección)
#   status_plot_hidden    nombres de las trazas ocultas en la leyenda
#   status_plot_dragmode  herramienta activa (zoom / select / lasso / pan)
_PREVIEW_EVENTS_JS = """
(function () {
  const OUT = "status_preview_plot";
  const send = (name, value) =>
    Shiny.setInputValue(name, value, {priority: "event"});

  function hook(gd) {
    gd._climalabHooked = true;
    gd.on("plotly_relayout", (ev) => {
      if (!ev) return;
      if (ev.dragmode) {
        send("status_plot_dragmode", ev.dragmode);
        // una selección activa captura el arrastre dentro de su área y el
        // zoom no arranca; como el zoom recarga la gráfica y la anula de
        // todos modos, se quita al pasar a zoom o pan
        const activa = (gd.layout.selections || []).length > 0;
        if (activa && window.Plotly &&
            (ev.dragmode === "zoom" || ev.dragmode === "pan")) {
          send("status_plot_selected", {curve: [], point: []});
          window.Plotly.relayout(gd, {selections: []})
            .then(() => window.Plotly.restyle(gd, {selectedpoints: null}));
        }
      }
      // una fila por variable: el eje del zoom puede ser xaxis, xaxis2, …
      let x0, x1, reset = false;
      for (const [key, val] of Object.entries(ev)) {
        const m = /^xaxis\\d*\\.(range|range\\[0\\]|range\\[1\\]|autorange)$/.exec(key);
        if (!m) continue;
        if (m[1] === "range" && val) { x0 = val[0]; x1 = val[1]; }
        else if (m[1] === "range[0]") x0 = val;
        else if (m[1] === "range[1]") x1 = val;
        else if (val) reset = true;
      }
      if (x0 !== undefined && x1 !== undefined) {
        send("status_plot_zoom", {x0: String(x0), x1: String(x1)});
      } else if (reset) {
        send("status_plot_zoom", {reset: true});
      }
    });
    gd.on("plotly_restyle", () => {
      send("status_plot_hidden", gd.data
        .filter((tr) => tr.visible === "legendonly")
        .map((tr) => tr.name));
    });
    gd.on("plotly_selected", (ev) => {
      const pts = (ev && ev.points) || [];
      send("status_plot_selected", {
        curve: pts.map((p) => p.curveNumber),
        point: pts.map((p) => p.pointNumber),
      });
    });
    gd.on("plotly_deselect", () => {
      send("status_plot_selected", {curve: [], point: []});
    });
  }

  // cada render del servidor crea una gráfica nueva: se engancha al aparecer
  function tryHook() {
    const gd = document.querySelector("#" + OUT + " .js-plotly-plot");
    if (!gd || gd._climalabHooked) return;
    if (typeof gd.on !== "function") { setTimeout(tryHook, 100); return; }
    hook(gd);
  }

  function start() {
    const out = document.getElementById(OUT);
    if (!out) return;
    new MutationObserver(tryHook).observe(out, {childList: true, subtree: true});
    tryHook();
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
"""


def panel_admin_database():
    return ui.nav_panel(
        t("admin.nav.admin"),
        ui.card(
            ui.card_header(t("admin.admin.label_header")),
            ui.card_body(
                ui.layout_column_wrap(
                    ui.div(
                        # varias a la vez: una fila de la gráfica por variable
                        ui.input_selectize(
                            "status_variable",
                            t("admin.admin.variables"),
                            choices=list(variables_types.keys()),
                            selected=next(iter(variables_types)),
                            multiple=True,
                        ),
                        ui.output_ui("status_variable_info"),
                        ui.output_ui("status_date_range_ui"),
                        ui.input_select(
                            "target_status",
                            t("admin.admin.target_status"),
                            # missing no es asignable: solo lo pone el logger
                            choices=list(MANUAL_STATUSES),
                            # etiqueta manual más frecuente: periodos de mantenimiento
                            selected="bad",
                        ),
                        # motivo OBLIGATORIO (F2.3): paridad con el borrado
                        ui.input_text(
                            "status_motivo", t("admin.admin.reason"),
                            placeholder=t("admin.admin.reason_placeholder"),
                            width="100%",
                        ),
                        ui.output_ui("status_change_msg"),
                        class_="flex-grow-1",
                    ),
                    ui.div(
                        ui.input_action_button(
                            "btn_mark_status",
                            t("admin.admin.btn_label"),
                            icon=fa.icon_svg("tag"),
                            class_="btn btn-outline-warning w-100 mb-2",
                        ),
                        ui.output_ui("status_confirm_ui"),
                        class_="d-flex flex-column align-items-end",
                        style="min-width: 200px;",
                    ),
                    class_="d-flex gap-3 align-items-start",
                )
            ),
        ),
        ui.card(
            ui.card_header(t("admin.admin.preview_header")),
            output_widget("status_preview_plot"),
            ui.tags.script(_PREVIEW_EVENTS_JS),
            full_screen=True,
        ),
        ui.card(
            ui.card_header(t("admin.admin.danger_header")),
            ui.card_body(
                ui.tags.p(
                    t("admin.admin.danger_help"),
                    class_="text-muted",
                ),
                ui.layout_column_wrap(
                    ui.div(
                        ui.input_selectize(
                            "del_variables", t("admin.admin.variables"),
                            choices=list(variables_types.keys()), multiple=True,
                        ),
                        ui.input_date_range("del_fechas", t("admin.admin.date_range")),
                        ui.input_text(
                            "del_motivo", t("admin.admin.reason"),
                            placeholder=t("admin.admin.reason_placeholder"),
                            width="100%",
                        ),
                        ui.output_ui("del_msg"),
                        class_="flex-grow-1",
                    ),
                    ui.div(
                        ui.input_action_button(
                            "btn_del_datos", t("admin.admin.btn_delete"),
                            icon=fa.icon_svg("trash"),
                            class_="btn btn-outline-danger w-100 mb-2",
                        ),
                        ui.output_ui("del_confirm_ui"),
                        class_="d-flex flex-column align-items-end",
                        style="min-width: 200px;",
                    ),
                    class_="d-flex gap-3 align-items-start",
                )
            ),
            class_="border-danger",
        ),
    )


def curation_server(input, output, session, rv_bitacora_tick, _build_mean_year):
    # ── Status: helpers ──────────────────────────────────────────────
    # STATUS_COLORS se importa de utils/config.py (única fuente de la taxonomía)

    def _variables():
        """Variables elegidas, en el orden en que se eligieron."""
        return [v for v in (input.status_variable() or ())
                if v in variables_types]

    def _in(variables):
        return ",".join("?" * len(variables))

    def _status_var_stats(variables):
        """(count, date_min, date_max) del conjunto de *variables*, o None."""
        if not variables:
            return None
        try:
            with db_connection(db_name) as con:
                return con.execute(
                    f"""
                    SELECT COUNT(*) AS cnt,
                           MIN(date) AS date_min,
                           MAX(date) AS date_max
                    FROM readings
                    WHERE variable IN ({_in(variables)})
                    """,
                    variables,
                ).fetchone()
        except duckdb.Error:
            log.exception("_status_var_stats(%s)", variables)
            return None

    def _status_breakdown(variables):
        """{variable: {"total", "date_min", "date_max", "by_status"}}."""
        try:
            with db_connection(db_name) as con:
                filas = con.execute(
                    f"""
                    SELECT variable, COALESCE(status, 'valid') AS status,
                           COUNT(*), MIN(date), MAX(date)
                    FROM readings
                    WHERE variable IN ({_in(variables)})
                    GROUP BY 1, 2
                    """,
                    variables,
                ).fetchall()
        except duckdb.Error:
            log.exception("_status_breakdown(%s)", variables)
            return {}
        resumen = {}
        for variable, status_val, cnt, d_min, d_max in filas:
            r = resumen.setdefault(variable, {"total": 0, "date_min": d_min,
                                              "date_max": d_max,
                                              "by_status": {}})
            r["total"] += int(cnt)
            r["date_min"] = min(r["date_min"], d_min)
            r["date_max"] = max(r["date_max"], d_max)
            r["by_status"][status_val] = int(cnt)
        return resumen

    def _range_counts(variables, start_date, end_date):
        """{variable: filas etiquetables del rango}: mismo filtro que el
        UPDATE (relabel_ranges) — lo mostrado = lo que se etiquetará."""
        with db_connection(db_name) as con:
            return {v: int(n) for v, n in con.execute(
                f"""
                SELECT variable, COUNT(*) FROM readings
                WHERE variable IN ({_in(variables)})
                  AND {DATE_RANGE_SQL}
                  AND {LABELABLE_SQL}
                GROUP BY 1
                """,
                [*variables, start_date, end_date],
            ).fetchall()}

    # ETQ-03 (BUGS-from-CODEX.md): la confirmación congela EXACTAMENTE lo
    # que el operador revisó — variables, rango o puntos, etiqueta y
    # conteo. El paso 2 ejecuta DESDE el snapshot, nunca releyendo
    # inputs; cambiar CUALQUIER input (incluido target_status) lo invalida.
    rv_status_snapshot = reactive.Value(None)

    # ── Vista previa: datos y eventos de la gráfica ─────────────────
    def _plot_input(name, default):
        """Entrada del puente JS, o *default* si aún no llegó ninguna."""
        valor = input[name]
        return valor() if valor.is_set() else default

    @reactive.calc
    def _preview_data():
        """Lecturas del rango: las grafica la vista previa y sobre ellas
        se resuelve la selección. None si no hay variables/rango o falla."""
        _ = rv_bitacora_tick.get()   # colores al día tras etiquetar/borrar
        variables = _variables()
        try:
            dates = input.status_dates()
        except Exception:
            return None
        if not variables or dates is None:
            return None
        start_date, end_date = str(dates[0]), str(dates[1])
        try:
            with db_connection(db_name) as con:
                df = con.execute(
                    f"""
                    SELECT variable, date, value,
                           COALESCE(status, 'valid') AS status
                    FROM readings
                    WHERE variable IN ({_in(variables)})
                      AND {DATE_RANGE_SQL}
                    ORDER BY date
                    """,
                    [*variables, start_date, end_date],
                ).fetchdf()
        except duckdb.Error:
            log.exception("status_plot: lectura del rango")
            return None
        # una traza por (variable, etiqueta), en este orden: el índice de
        # traza que manda plotly (curveNumber) es la posición en la lista
        grupos = []
        for variable in variables:
            de_variable = df[df["variable"] == variable]
            for status_val, grp in de_variable.groupby("status"):
                grupos.append((variable, status_val, grp))
        return {"variables": variables, "start": start_date,
                "end": end_date, "n": len(df), "groups": grupos}

    # Puntos encerrados con box/lasso: {(variable, status): fechas}.
    # Con selección, «Label» etiqueta SOLO esos puntos; sin selección,
    # todo el rango de fechas de las variables elegidas.
    rv_sel_parts = reactive.Value({})

    @reactive.calc
    def _selection():
        """{variable: DatetimeIndex ordenado} de los puntos seleccionados,
        o None si no hay selección."""
        # lo que no se ve no se etiqueta: fuera las etiquetas ocultas
        ocultas = set(_plot_input("status_plot_hidden", ()))
        por_variable = {}
        for (variable, status_val), fechas in rv_sel_parts.get().items():
            if status_val not in ocultas:
                por_variable.setdefault(variable, []).append(fechas)
        if not por_variable:
            return None
        return {v: pd.DatetimeIndex(np.concatenate(partes)).sort_values()
                for v, partes in por_variable.items()}

    @reactive.Effect
    @reactive.event(input.status_plot_selected)
    def _on_plot_selection():
        evento = input.status_plot_selected() or {}
        datos = _preview_data()
        curvas = np.asarray(evento.get("curve") or [], dtype=int)
        puntos = np.asarray(evento.get("point") or [], dtype=int)
        partes = {}
        if datos is not None and len(curvas) == len(puntos):
            for i, (variable, status_val, grp) in enumerate(datos["groups"]):
                # un hueco del logger (missing) es inmutable: no se selecciona
                if status_val == "missing":
                    continue
                idx = puntos[curvas == i]
                idx = idx[(idx >= 0) & (idx < len(grp))]
                if len(idx):
                    partes[(variable, status_val)] = \
                        grp["date"].to_numpy()[idx]
        rv_sel_parts.set(partes)

    # la selección pertenece a la gráfica que se estaba viendo: cambiar
    # variables o rango, o mutar la base, reconstruye la gráfica y la anula
    @reactive.Effect
    @reactive.event(input.status_variable, input.status_dates,
                    rv_bitacora_tick)
    def _clear_selection():
        rv_sel_parts.set({})

    # el zoom horizontal ES el rango de fechas (días completos); doble
    # clic / «Reset axes» regresa al registro completo de las variables
    @reactive.Effect
    @reactive.event(input.status_plot_zoom)
    def _zoom_to_dates():
        zoom = input.status_plot_zoom() or {}
        row = _status_var_stats(_variables())
        if row is None or row[0] == 0:
            return
        date_min, date_max = row[1].date(), row[2].date()
        if zoom.get("reset"):
            start, end = date_min, date_max
        else:
            try:
                start, end = sorted(pd.Timestamp(zoom[k]).date()
                                    for k in ("x0", "x1"))
            except (KeyError, ValueError, TypeError):
                return
            # «Zoom out» y el paneo pueden salirse del registro
            start = min(max(start, date_min), date_max)
            end = max(min(end, date_max), date_min)
        ui.update_date_range("status_dates", start=start, end=end)

    @reactive.Effect
    @reactive.event(input.status_variable, input.status_dates,
                    input.target_status, input.status_motivo, _selection)
    def _reset_status_snapshot():
        rv_status_snapshot.set(None)

    # ── Status: variable info table (una columna por variable) ────
    @output
    @render.ui
    def status_variable_info():
        _ = rv_bitacora_tick.get()   # el desglose cambia al etiquetar
        variables = _variables()
        if not variables:
            return None

        resumen = _status_breakdown(variables)
        if not resumen:
            return ui.tags.div(
                t("admin.status.no_records", variable=", ".join(variables)),
                class_="text-warning",
            )

        try:
            dates = input.status_dates()
        except Exception:
            dates = None

        def _fila(titulo, valores, negrita=True, class_=None):
            estilo = "font-weight:bold;" if negrita else "padding-left:1em;"
            return ui.tags.tr(
                ui.tags.td(titulo, style=estilo),
                *[ui.tags.td(v, class_=class_) for v in valores],
            )

        def _de(campo, formato):
            return [formato(resumen[v][campo]) if v in resumen else "—"
                    for v in variables]

        rows = []
        if len(variables) > 1:
            rows.append(ui.tags.tr(
                ui.tags.td(""),
                *[ui.tags.th(v) for v in variables]))
        rows += [
            _fila(t("admin.status.total"), _de("total", "{:,}".format)),
            _fila(t("admin.status.date_min"), _de("date_min", str)),
            _fila(t("admin.status.date_max"), _de("date_max", str)),
        ]
        # desglose por etiqueta, en el orden de la taxonomía
        for status_val in STATUS_VALUES:
            if not any(status_val in r["by_status"] for r in resumen.values()):
                continue
            rows.append(_fila(
                status_val,
                [f"{resumen[v]['by_status'].get(status_val, 0):,}"
                 if v in resumen else "—" for v in variables],
                negrita=False))

        seleccion = _selection()
        if seleccion is not None:
            # box/lasso: manda sobre el rango de fechas
            rows.append(_fila(
                t("admin.status.selected_plot"),
                [f"{len(seleccion.get(v, ())):,}" for v in variables],
                class_="text-warning"))
        elif dates is not None:
            try:
                # solo etiquetables: lo mostrado = lo que se etiquetará
                conteos = _range_counts(variables, str(dates[0]),
                                        str(dates[1]))
            except duckdb.Error:
                log.exception("status_variable_info: conteo del rango")
                conteos = None
            if conteos is not None:
                rows.append(_fila(
                    t("admin.status.selected"),
                    [f"{conteos.get(v, 0):,}" for v in variables],
                    class_="text-warning"))

        return ui.tags.table(
            ui.tags.tbody(*rows),
            class_="table table-sm table-borderless w-auto mb-2",
        )

    # ── Status: date range with suggested min/max ─────────────────
    @output
    @render.ui
    def status_date_range_ui():
        row = _status_var_stats(_variables())
        if row is None or row[0] == 0:
            return ui.input_date_range("status_dates", t("admin.admin.date_range"))
        date_min, date_max = row[1].date(), row[2].date()
        start, end = date_min, date_max
        # agregar o quitar una variable no debe perder el zoom: el rango
        # actual se conserva si cae dentro del registro de las elegidas
        with reactive.isolate():
            actual = (input.status_dates()
                      if input.status_dates.is_set() else None)
        if (actual and actual[0] and actual[1]
                and actual[0] <= date_max and actual[1] >= date_min):
            start, end = max(actual[0], date_min), min(actual[1], date_max)
        return ui.input_date_range(
            "status_dates",
            t("admin.admin.date_range"),
            start=start,
            end=end,
        )

    # ── Status: preview plot (color-coded by status) ──────────────
    # Plotly: una fila por variable con el tiempo compartido. La leyenda
    # activa/desactiva cada etiqueta en todas las filas, el zoom horizontal
    # se vuelve el rango de fechas y box select / lasso marcan los puntos
    # a etiquetar. Los eventos llegan por _PREVIEW_EVENTS_JS.
    # El eje Y no se hace zoom a mano: se autoajusta a las etiquetas
    # visibles (ocultar «bad» quita sus valores extremos de la escala).
    def _preview_message(text):
        fig = go.Figure()
        fig.add_annotation(text=text.replace("\n", "<br>"), showarrow=False,
                           xref="paper", yref="paper", x=0.5, y=0.5)
        fig.update_layout(template="plotly_white", height=400,
                          xaxis_visible=False, yaxis_visible=False)
        return fig

    @render_widget
    def status_preview_plot():
        datos = _preview_data()
        if datos is None:
            return None
        if datos["n"] == 0:
            return _preview_message(
                t("admin.status.no_data_plot",
                  variable=", ".join(datos["variables"]),
                  start=datos["start"], end=datos["end"]))

        # La gráfica se reconstruye en cada cambio de rango: se conservan
        # las etiquetas ocultas y la herramienta activa. Aisladas: un clic
        # en la leyenda o en la barra no debe redibujar.
        with reactive.isolate():
            ocultas = set(_plot_input("status_plot_hidden", ()))
            dragmode = _plot_input("status_plot_dragmode", "zoom")

        # solo las variables con datos en el rango ocupan una fila
        con_datos = list(dict.fromkeys(g[0] for g in datos["groups"]))
        filas = {variable: i for i, variable in enumerate(con_datos, start=1)}
        fig = make_subplots(rows=len(con_datos), cols=1, shared_xaxes=True,
                            vertical_spacing=0.08 / len(con_datos))
        en_leyenda = set()
        for variable, status_val, grp in datos["groups"]:
            # STATUS_COLORS usa nombres de matplotlib ('tab:green')
            color = to_hex(STATUS_COLORS.get(status_val, "gray"))
            fig.add_trace(go.Scattergl(
                x=grp["date"], y=grp["value"],
                mode="markers", name=status_val,
                # una entrada de leyenda por etiqueta: el clic la oculta
                # o muestra en todas las variables
                legendgroup=status_val,
                showlegend=status_val not in en_leyenda,
                marker=dict(size=4, color=color, opacity=0.7),
                visible="legendonly" if status_val in ocultas else True,
                hovertemplate=f"{variable}<br>"
                              "%{x|%Y-%m-%d %H:%M}<br>%{y}"
                              f"<extra>{status_val}</extra>",
            ), row=filas[variable], col=1)
            en_leyenda.add(status_val)
        for variable, fila in filas.items():
            # zoom solo en el tiempo
            fig.update_yaxes(title_text=variable, fixedrange=True,
                             row=fila, col=1)
        fig.update_xaxes(title_text=t("common.axis.date"),
                         row=len(con_datos), col=1)
        fig.update_layout(
            template="plotly_white",
            title=t("admin.status.plot_title", variable=", ".join(con_datos),
                    n=f"{datos['n']:,}", start=datos["start"],
                    end=datos["end"]),
            height=max(400, 110 + 200 * len(con_datos)),
            dragmode=dragmode,
            # siempre visible: con una sola etiqueta plotly la esconde y
            # no habría cómo volver a mostrar una traza oculta
            showlegend=True,
            legend=dict(itemsizing="constant"),
            margin=dict(l=60, r=20, t=50, b=40),
        )
        return fig

    # ── Status: step 1 – show confirmation ────────────────────────
    def _confirm_points(seleccion, target, motivo):
        """Paso 1 para una selección box/lasso: congela los puntos exactos."""
        puntos = {}
        try:
            with db_connection(db_name) as con:
                for variable, fechas in seleccion.items():
                    con.register("sel_points", pd.DataFrame({"date": fechas}))
                    # mismo filtro que el UPDATE (relabel_point_sets)
                    count = con.execute(
                        f"""
                        SELECT COUNT(*) FROM readings
                        WHERE variable = ?
                          AND {LABELABLE_SQL}
                          AND date IN (SELECT date::TIMESTAMP FROM sel_points)
                        """,
                        [variable],
                    ).fetchone()[0]
                    con.unregister("sel_points")
                    if count:
                        puntos[variable] = (fechas, int(count))
        except duckdb.Error as e:
            return ui.tags.div(t("common.error", error=e), class_="text-danger")

        if not puntos:
            return ui.tags.div(t("admin.status.no_labelable_points"),
                               class_="text-warning")

        fmt = "%Y-%m-%d %H:%M"
        snap = {"variables": list(puntos),
                "points": {v: fechas for v, (fechas, _n) in puntos.items()},
                "start": min(f[0] for f, _n in puntos.values()).strftime(fmt),
                "end": max(f[-1] for f, _n in puntos.values()).strftime(fmt),
                "target": target, "motivo": motivo,
                "count": sum(n for _f, n in puntos.values())}
        rv_status_snapshot.set(snap)
        return ui.tags.div(
            t("admin.status.will_label_points", n=f"{snap['count']:,}",
              variable=", ".join(snap["variables"]), target=snap["target"],
              start=snap["start"], end=snap["end"]),
            class_="text-warning",
        )

    @output
    @render.ui
    @reactive.event(input.btn_mark_status)
    async def status_change_msg():
        try:
            dates = input.status_dates()
        except Exception:
            return ui.tags.div(t("admin.status.pick_dates"), class_="text-warning")
        variables = _variables()
        target = input.target_status()
        if not variables or dates is None:
            return ui.tags.div(t("admin.status.pick_var_dates"), class_="text-warning")
        motivo = (input.status_motivo() or "").strip()
        if not motivo:
            # F2.3: motivo obligatorio, paridad con el borrado
            return ui.tags.div(t("admin.del.reason_required"),
                               class_="text-danger")

        seleccion = _selection()
        if seleccion is not None:
            return _confirm_points(seleccion, target, motivo)

        start_date = str(dates[0])
        end_date = str(dates[1])

        try:
            # el conteo confirmado es exactamente lo que se ejecutará
            conteos = _range_counts(variables, start_date, end_date)
        except duckdb.Error as e:
            return ui.tags.div(t("common.error", error=e), class_="text-danger")

        # una variable sin filas en el rango no se etiqueta ni se registra
        con_filas = [v for v in variables if conteos.get(v)]
        if not con_filas:
            return ui.tags.div(
                t("admin.status.no_records_range",
                  variable=", ".join(variables), start=start_date,
                  end=end_date),
                class_="text-warning",
            )

        # snapshot inmutable: lo que este mensaje muestra es lo ÚNICO que
        # el paso 2 puede ejecutar
        snap = {"variables": con_filas, "start": start_date, "end": end_date,
                "target": target, "motivo": motivo,
                "count": sum(conteos[v] for v in con_filas)}
        rv_status_snapshot.set(snap)
        return ui.tags.div(
            t("admin.status.will_label", n=f"{snap['count']:,}",
              variable=", ".join(snap["variables"]), target=snap["target"],
              start=snap["start"], end=snap["end"]),
            class_="text-warning",
        )

    # ── Status: confirm button (appears only after step 1) ────────
    @output
    @render.ui
    def status_confirm_ui():
        if rv_status_snapshot.get() is None:
            return None
        # task button: ocupado mientras corre el UPDATE + mean-year
        return ui.input_task_button(
            "btn_status_confirm",
            t("admin.status.btn_confirm"),
            icon=fa.icon_svg("triangle-exclamation"),
            label_busy=t("admin.status.btn_busy"),
            class_="btn btn-warning w-100",
        )

    # ── Status: step 2 – actually update (FROM the snapshot) ─────
    @reactive.Effect
    @reactive.event(input.btn_status_confirm)
    async def _do_mark_status():
        snap = rv_status_snapshot.get()
        if snap is None:
            return

        try:
            # UPDATE + bitácora en una sola transacción, con missing
            # inmutable y bit manual_override — la lógica vive Shiny-free
            # en utils/bitacora (F1.1/F1.2). Se ejecuta EXACTAMENTE lo
            # confirmado (ETQ-03), no los inputs actuales.
            if "points" in snap:
                conteos = relabel_point_sets(snap["points"], snap["target"],
                                             snap["motivo"])
            else:
                conteos = relabel_ranges(snap["variables"], snap["start"],
                                         snap["end"], snap["target"],
                                         snap["motivo"])
        except (duckdb.Error, ValueError) as e:
            rv_status_snapshot.set(None)
            ui.notification_show(t("common.error", error=e), type="error")
            return
        count = sum(conteos.values())

        rv_bitacora_tick.set(rv_bitacora_tick.get() + 1)

        # el mean year es un derivado de los datos valid: se regenera para
        # que FV/Statistics no sigan calculando con valores recién
        # re-etiquetados (regla: toda mutación de readings regenera derivados)
        with ui.Progress(min=0, max=1) as p:
            p.set(0, message=t("admin.progress.mean_year"))
            await asyncio.to_thread(_build_mean_year)
            p.set(1)

        rv_status_snapshot.set(None)
        ui.notification_show(
            t("admin.notify.labeled_points" if "points" in snap
              else "admin.notify.labeled", n=f"{count:,}",
              variable=", ".join(snap["variables"]), target=snap["target"],
              start=snap["start"], end=snap["end"]),
            type="warning",
        )

    # ── Borrar datos (zona de peligro): solo ingestas erróneas ───────
    # mismo patrón de snapshot que el etiquetado (ETQ-03): cambiar
    # variables, fechas o motivo invalida la confirmación visible
    rv_del_snapshot = reactive.Value(None)

    @reactive.Effect
    @reactive.event(input.del_variables, input.del_fechas, input.del_motivo)
    def _reset_del_snapshot():
        rv_del_snapshot.set(None)

    def _del_seleccion():
        variables_sel = list(input.del_variables() or ())
        fechas = input.del_fechas()
        motivo = (input.del_motivo() or "").strip()
        return variables_sel, fechas, motivo

    @output
    @render.ui
    @reactive.event(input.btn_del_datos)
    def del_msg():
        rv_del_snapshot.set(None)
        variables_sel, fechas, motivo = _del_seleccion()
        if not variables_sel or fechas is None:
            return ui.tags.div(t("admin.del.pick"),
                               class_="text-warning")
        if not motivo:
            return ui.tags.div(t("admin.del.reason_required"),
                               class_="text-danger")
        ph = ",".join("?" * len(variables_sel))
        with db_connection(db_name) as con:
            count = con.execute(
                f"SELECT COUNT(*) FROM readings WHERE variable IN ({ph}) "
                f"AND {DATE_RANGE_SQL}",
                [*variables_sel, str(fechas[0]), str(fechas[1])],
            ).fetchone()[0]
        if count == 0:
            return ui.tags.div(t("admin.del.no_rows"), class_="text-warning")
        snap = {"variables": variables_sel, "start": str(fechas[0]),
                "end": str(fechas[1]), "motivo": motivo, "count": int(count)}
        rv_del_snapshot.set(snap)
        return ui.tags.div(
            t("admin.del.warning", n=f"{snap['count']:,}",
              variables=", ".join(snap["variables"]),
              start=snap["start"], end=snap["end"]),
            class_="text-danger fw-bold",
        )

    @output
    @render.ui
    def del_confirm_ui():
        if rv_del_snapshot.get() is None:
            return None
        # task button: ocupado mientras corre el DELETE + mean-year
        return ui.input_task_button(
            "btn_del_confirm", t("admin.del.btn_confirm"),
            icon=fa.icon_svg("triangle-exclamation"),
            label_busy=t("admin.del.btn_busy"),
            class_="btn btn-danger w-100",
        )

    @reactive.Effect
    @reactive.event(input.btn_del_confirm)
    async def _do_del_datos():
        snap = rv_del_snapshot.get()
        if snap is None:
            return
        try:
            # borra y registra en bitácora (utils/bitacora.delete_data),
            # EXACTAMENTE lo confirmado (ETQ-03)
            conteos = delete_data(snap["variables"], snap["start"],
                                  snap["end"], snap["motivo"])
        except Exception as e:
            rv_del_snapshot.set(None)
            ui.notification_show(t("common.error", error=e), type="error")
            return

        total = int(sum(conteos.values()))
        rv_bitacora_tick.set(rv_bitacora_tick.get() + 1)
        await asyncio.to_thread(_build_mean_year)   # derivado: se regenera
        rv_del_snapshot.set(None)
        ui.notification_show(
            t("admin.notify.deleted", n=f"{total:,}"), type="warning",
        )

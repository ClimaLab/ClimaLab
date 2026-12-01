"""Diccionario de textos de la interfaz (i18n).

Cada entrada: clave -> {código de idioma: texto}.

Convenciones:
  - Clave "<módulo>.<lugar>.<qué>", p. ej. "sunpath.input.lat",
    "admin.notify.db_deleted", "common.month.1".
  - El inglés ("en") es el idioma por defecto y el fallback: toda entrada
    DEBE tener "en"; los demás idiomas son opcionales (hay un test que
    verifica la regla).
  - Textos dinámicos usan placeholders de str.format ("{error}", "{day}");
    se rellenan pasando kwargs a t().  Un texto sin kwargs no pasa por
    .format(), así que las plantillas de plotly ("%{x:.1f}") son seguras.
  - El acceso es siempre vía utils.i18n.t(clave), no importando este dict.
"""

texts = {
    # ── común (compartido entre herramientas) ─────────────────────────
    "common.month.1":  {"en": "January",   "es": "enero"},
    "common.month.2":  {"en": "February",  "es": "febrero"},
    "common.month.3":  {"en": "March",     "es": "marzo"},
    "common.month.4":  {"en": "April",     "es": "abril"},
    "common.month.5":  {"en": "May",       "es": "mayo"},
    "common.month.6":  {"en": "June",      "es": "junio"},
    "common.month.7":  {"en": "July",      "es": "julio"},
    "common.month.8":  {"en": "August",    "es": "agosto"},
    "common.month.9":  {"en": "September", "es": "septiembre"},
    "common.month.10": {"en": "October",   "es": "octubre"},
    "common.month.11": {"en": "November",  "es": "noviembre"},
    "common.month.12": {"en": "December",  "es": "diciembre"},
    # "January 21" vs "21 de enero"
    "common.format.date": {"en": "{month} {day}", "es": "{day} de {month}"},
    "common.month_abbr.1":  {"en": "Jan", "es": "Ene"},
    "common.month_abbr.2":  {"en": "Feb", "es": "Feb"},
    "common.month_abbr.3":  {"en": "Mar", "es": "Mar"},
    "common.month_abbr.4":  {"en": "Apr", "es": "Abr"},
    "common.month_abbr.5":  {"en": "May", "es": "May"},
    "common.month_abbr.6":  {"en": "Jun", "es": "Jun"},
    "common.month_abbr.7":  {"en": "Jul", "es": "Jul"},
    "common.month_abbr.8":  {"en": "Aug", "es": "Ago"},
    "common.month_abbr.9":  {"en": "Sep", "es": "Sep"},
    "common.month_abbr.10": {"en": "Oct", "es": "Oct"},
    "common.month_abbr.11": {"en": "Nov", "es": "Nov"},
    "common.month_abbr.12": {"en": "Dec", "es": "Dic"},
    "common.axis.hour_of_day":  {"en": "Hour of day", "es": "Hora del día"},
    "common.axis.month":        {"en": "Month", "es": "Mes"},
    "common.axis.temperature":  {"en": "Temperature (°C)", "es": "Temperatura (°C)"},
    "common.axis.energy":       {"en": "Energy (kWh)", "es": "Energía (kWh)"},
    "common.compass.n": {"en": "N", "es": "N"},
    "common.compass.e": {"en": "E", "es": "E"},
    "common.compass.s": {"en": "S", "es": "S"},
    "common.compass.w": {"en": "W", "es": "O"},

    # ── app explorer: navegación de primer nivel ──────────────────────
    "app.nav.tools":            {"en": "Tools", "es": "Herramientas"},

    # ── explorer (Descargar / Explorar / Estadística) ─────────────────
    "explorer.nav.explore":     {"en": "Explore", "es": "Explorar"},
    "explorer.nav.download":    {"en": "Download", "es": "Descargar"},
    "explorer.nav.statistics":  {"en": "Statistics", "es": "Estadística"},
    "explorer.input.dates":     {"en": "Dates:", "es": "Fechas:"},
    "common.dates.separator":   {"en": "to", "es": "a"},
    "explorer.btn.dl_parquet":  {"en": "Download parquet", "es": "Descargar parquet"},
    "explorer.btn.dl_csv":      {"en": "Download csv", "es": "Descargar csv"},
    "explorer.btn.dl_status":   {"en": "Download with status", "es": "Descargar con status"},
    "explorer.tooltip.dl_status": {
        "en": "Raw audit data: ALL readings exactly as measured by the sensor, "
              "with their verdict (valid, suspect, bad, missing) and the "
              "qc_flags provenance bitmask (which test fired). Unlike the "
              "other downloads, nothing is filtered and the "
              "nighttime-irradiance zero is not applied.",
        "es": "Datos crudos de auditoría: TODAS las lecturas tal como las "
              "midió el sensor, con su veredicto (valid, suspect, bad, "
              "missing) y la máscara de procedencia qc_flags (qué prueba "
              "disparó). A diferencia de las otras descargas, no se filtra "
              "ni se aplica el cero nocturno de irradiancia.",
    },
    # descarga del año promedio completo (pestaña Statistics)
    "explorer.btn.dl_mean_year": {"en": "Download mean year (parquet)",
                                  "es": "Descargar año promedio (parquet)"},
    "explorer.tooltip.dl_mean_year": {
        "en": "The complete mean climatological year: the average of every "
              "variable for each calendar instant and, in the columns ending "
              "in _years, the number of years of record behind each value. "
              "The year in the dates is nominal.",
        "es": "El año climatológico promedio completo: el promedio de cada "
              "variable para cada instante del calendario y, en las columnas "
              "que terminan en _years, el número de años de registro detrás "
              "de cada valor. El año de las fechas es nominal.",
    },
    "explorer.info.no_data":    {"en": "No data in the database",
                                 "es": "Sin datos en la base"},
    # "records from/to", no "available": entre extremos puede haber huecos
    # de años (SW-6a) — el heatmap de cobertura de la pestaña dice dónde
    "explorer.info.date_range": {"en": "Records from {start} to {end}",
                                 "es": "Registros de {start} a {end}"},
    "explorer.coverage.range_label": {
        "en": "Useful coverage in the selected range:",
        "es": "Cobertura útil en el rango seleccionado:",
    },
    "explorer.coverage.info_title": {
        "en": "How to read the coverage",
        "es": "Cómo leer la cobertura",
    },
    "explorer.coverage.info_html": {
        "en": (
            "<p>The summary shows the <b>useful coverage</b> per variable in "
            "the selected range: measurements with a value that passed "
            "quality control, counted against each sensor's own sampling "
            "cadence.</p>"
            "<p>The map adapts its granularity to the range length: "
            "<b>daily</b> up to 120 days, <b>weekly</b> up to about 2 years, "
            "<b>monthly</b> beyond that. Each aggregated cell shows its "
            "<b>worst day</b> — a single day without data paints its whole "
            "week/month red, so gaps are exaggerated, never hidden.</p>"
            "<p>To locate a gap exactly, narrow the date range over the red "
            "zone: the map switches back to weekly and then daily detail.</p>"
        ),
        "es": (
            "<p>El resumen muestra la <b>cobertura útil</b> por variable en "
            "el rango seleccionado: mediciones con valor que pasaron el "
            "control de calidad, contadas contra la cadencia de muestreo "
            "propia de cada sensor.</p>"
            "<p>El mapa adapta su granularidad al tamaño del rango: "
            "<b>diaria</b> hasta 120 días, <b>semanal</b> hasta unos 2 años, "
            "<b>mensual</b> más allá. Cada celda agregada muestra su "
            "<b>peor día</b> — un solo día sin datos pinta de rojo su semana "
            "o mes completo: los huecos se exageran, nunca se esconden.</p>"
            "<p>Para ubicar un hueco con exactitud, acota el rango de fechas "
            "sobre la zona roja: el mapa regresa solo a detalle semanal y "
            "luego diario.</p>"
        ),
    },

    # ── tools: títulos de pestañas ─────────────────────────────────────
    "tools.nav.sunpath":        {"en": "SunPath", "es": "SunPath"},
    "tools.nav.pv":             {"en": "Photovoltaics", "es": "FotoVoltaica"},
    "tools.nav.comfort":        {"en": "Thermal comfort", "es": "Confort térmico"},

    "common.btn.plot":   {"en": "Plot", "es": "Graficar"},
    "common.season.spring": {"en": "Spring", "es": "Primavera"},
    "common.season.summer": {"en": "Summer", "es": "Verano"},
    "common.season.autumn": {"en": "Autumn", "es": "Otoño"},
    "common.season.winter": {"en": "Winter", "es": "Invierno"},

    "common.input.year": {"en": "Year", "es": "Año"},
    "common.btn.info":   {"en": "ℹ️ Info", "es": "ℹ️ Información"},
    "common.btn.close":  {"en": "Close", "es": "Cerrar"},

    "common.error":          {"en": "Error: {error}", "es": "Error: {error}"},
    # procedencia de datos de las herramientas que consumen mean-year.parquet
    # (SW-15: si algún día el producto es un TMY metodológico, cambiar aquí)
    "common.note.mean_year": {
        "en": ("Results are computed from the mean climatological year: the "
               "average of all historical data labeled «valid» or «suspect» "
               "for each calendar instant (not a TMY, not an observed year)."),
        "es": ("Los resultados se calculan con el año climatológico promedio: "
               "el promedio de todos los datos históricos etiquetados «valid» "
               "o «suspect» para cada instante del calendario (no es un TMY "
               "ni un año observado)."),
    },
    # cobertura del año promedio: {years} es un número ("2") o un rango
    # ("1–2"), leído de las columnas <variable>_years del parquet
    "common.note.mean_year_years": {
        "en": ("The mean year is indicative. Years of record averaged per "
               "calendar instant: {years}."),
        "es": ("El año promedio es orientador. Años de registro promediados "
               "por instante del calendario: {years}."),
    },
    "common.msg.no_mean_year": {
        "en": "No mean year yet: ingest data in the Admin app to build it.",
        "es": "Aún no hay año promedio: ingesta datos en la app Admin para generarlo.",
    },
    "common.msg.no_data_range": {
        "en": "No data in the selected range.",
        "es": "Sin datos en el rango seleccionado.",
    },
    "common.msg.no_data_db": {
        "en": "No data in the database yet: ingest data in the Admin app.",
        "es": "Aún no hay datos en la base: ingesta datos en la app Admin.",
    },
    "common.note.observed_years": {
        "en": ("Results are computed from the observed station data for the "
               "selected year (not from the mean climatological year)."),
        "es": ("Los resultados se calculan con los datos observados de la "
               "estación para el año seleccionado (no con el año "
               "climatológico promedio)."),
    },
    "common.axis.date":      {"en": "Date", "es": "Fecha"},
    "common.table.variable": {"en": "Variable", "es": "Variable"},
    "common.table.detail":   {"en": "Detail", "es": "Detalle"},
    "common.time.day":       {"en": "Day", "es": "Día"},
    "common.time.week":      {"en": "Week", "es": "Semana"},
    "common.time.month":     {"en": "Month", "es": "Mes"},

    # ── admin: navegación ────────────────────────────────────────────
    "admin.nav.ingest":    {"en": "Ingest", "es": "Ingesta"},
    "admin.nav.database":  {"en": "Database", "es": "Base de datos"},
    "admin.nav.docs":      {"en": "Documentation", "es": "Documentación"},
    "admin.nav.upload":    {"en": "1 · Upload file", "es": "1 · Cargar archivo"},
    "admin.nav.qc":        {"en": "2 · Review QC", "es": "2 · Revisar QC"},
    "admin.nav.confirm":   {"en": "3 · Confirm ingest", "es": "3 · Confirmar ingesta"},
    "admin.nav.log":       {"en": "Log", "es": "Bitácora"},
    "admin.nav.admin":     {"en": "Manage", "es": "Administrar"},
    "admin.nav.coverage":  {"en": "Coverage", "es": "Cobertura"},
    "admin.nav.export":    {"en": "Export", "es": "Exportar"},

    # ── admin: cargar archivo ────────────────────────────────────────
    "admin.upload.file_header":  {"en": "File", "es": "Archivo"},
    "admin.upload.select_file":  {"en": "Select file", "es": "Seleccionar archivo"},
    "admin.upload.browse":       {"en": "Browse", "es": "Examinar"},
    "admin.upload.placeholder":  {"en": "FILE", "es": "ARCHIVO"},
    "admin.upload.template_csv": {"en": "CSV template", "es": "Plantilla CSV"},
    "admin.upload.template_parquet": {"en": "Parquet template", "es": "Plantilla Parquet"},
    "admin.upload.inspect_header": {"en": "File inspection", "es": "Inspección del archivo"},
    "admin.upload.gaps_tab":   {"en": "Gaps", "es": "Huecos"},
    "admin.upload.series_tab": {"en": "Series", "es": "Series"},
    "admin.upload.dtypes_header": {"en": "Column detail (dtypes)",
                                     "es": "Detalle de columnas (dtypes)"},
    "admin.upload.columns":      {"en": "Columns", "es": "Columnas"},

    # ── admin: revisión de llegada y reporte de mapeo ────────────────
    "admin.check.header":   {"en": "Arrival check", "es": "Revisión de llegada"},
    "admin.check.bad_ts":   {"en": "Invalid timestamps", "es": "Timestamps inválidos"},
    "admin.check.discarded": {"en": "{n} discarded", "es": "{n} descartados"},
    "admin.check.coerced":  {"en": "Non-numeric values", "es": "Valores no numéricos"},
    "admin.check.pre_min_year": {"en": "Rows before {year} (logger clock)",
                                   "es": "Filas pre-{year} (reloj del logger)"},
    "admin.check.dups":     {"en": "Duplicate timestamps", "es": "Duplicados de tiempo"},
    "admin.check.removed":  {"en": "{n} removed", "es": "{n} eliminados"},
    "admin.check.rows":     {"en": "{n} rows", "es": "{n} filas"},
    "admin.check.dtypes":   {"en": "Numeric types", "es": "Tipos numéricos"},
    "admin.check.all_numeric": {"en": "all numeric", "es": "todos numéricos"},
    "admin.report.by_variable": {"en": "Inserted by variable",
                                   "es": "Insertadas por variable"},
    "admin.report.conflicts": {"en": "Value conflicts (kept existing)",
                                 "es": "Conflictos de valor (se conservó lo existente)"},
    "admin.report.already_ingested": {"en": "Content previously ingested",
                                        "es": "Contenido ya ingerido antes"},
    "admin.report.loaded":  {"en": "Rows loaded", "es": "Filas cargadas"},
    "admin.report.mapped":  {"en": "Columns mapped", "es": "Columnas mapeadas"},
    "admin.report.missing": {"en": "Missing (skipped)", "es": "Faltantes (omitidas)"},
    "admin.report.ignored": {"en": "Ignored", "es": "Ignoradas"},

    # ── admin: QC ────────────────────────────────────────────────────
    "admin.qc.series_header": {"en": "Labeled time series",
                                 "es": "Serie temporal etiquetada"},
    "admin.qc.radiation_header": {"en": "Radiation QC — profile: {profile}",
                                    "es": "QC de radiación — perfil: {profile}"},
    "admin.qc.radiation_off": {"en": "Radiation QC layer disabled (config.py).",
                                 "es": "Capa de QC de radiación desactivada (config.py)."},
    "admin.qc.radiation_help": {
        "en": "QCRad/BSRN labels on ghi/dhi/dni (Long & Shi 2008, via "
              "pvanalytics): hard limits → bad; extremely-rare limits, "
              "3-component closure, diffuse ratio, clear-sky ceiling and "
              "tropical minima → suspect. Each test records its bit in "
              "qc_flags. Values are never modified. Switch profile with "
              "qc_radiation_profile in config.py.",
        "es": "Etiquetas QCRad/BSRN en ghi/dhi/dni (Long & Shi 2008, vía "
              "pvanalytics): límites duros → bad; límites extremadamente "
              "raros, cierre de 3 componentes, razón difusa, techo de cielo "
              "claro y mínimos tropicales → suspect. Cada prueba deja su bit "
              "en qc_flags. Los valores nunca se modifican. El perfil se "
              "cambia con qc_radiation_profile en config.py.",
    },
    "admin.qc.rad_hard": {"en": "Hard limits (→ bad)",
                            "es": "Límites duros (→ bad)"},
    "admin.qc.rad_soft": {"en": "Soft limits (→ suspect)",
                            "es": "Límites blandos (→ suspect)"},
    "admin.qc.rad_csi":  {"en": "Clear-sky index ceiling (csi_max)",
                            "es": "Techo de índice de cielo claro (csi_max)"},
    "admin.qc.rad_site": {"en": "Site (altitude · pressure)",
                            "es": "Sitio (altitud · presión)"},
    "admin.qc.summary_header": {"en": "QC summary by variable",
                                  "es": "Resumen del QC por variable"},
    "admin.qc.rules_header": {"en": "Active QC rules (config.py)",
                                "es": "Reglas de QC vigentes (config.py)"},
    "admin.qc.rules_help": {
        "en": "Global sentinels (±{tolerance}): {sentinels} · max nighttime "
              "irradiance: {night_max} W/m². A value out of range or near a "
              "sentinel is labeled bad — it is not deleted, and the cause "
              "is recorded in the qc_flags bitmask.",
        "es": "Centinelas globales (±{tolerance}): {sentinels} · irradiancia "
              "nocturna máx: {night_max} W/m². Un valor fuera de rango o cercano "
              "a un centinela se etiqueta bad — no se borra, y la causa queda "
              "en la máscara qc_flags.",
    },
    "admin.qc.unit":      {"en": "Unit", "es": "Unidad"},
    "admin.qc.range":     {"en": "Physical range", "es": "Rango físico"},
    "admin.qc.sentinels": {"en": "Sentinels", "es": "Centinelas"},

    # ── admin: contexto del flujo de ingesta ─────────────────────────
    "admin.context.none": {"en": "No file in progress — 1 · Upload file.",
                             "es": "Sin archivo en curso — 1 · Cargar archivo."},
    "admin.context.file": {"en": "File in progress", "es": "Archivo en curso"},
    "admin.context.info": {"en": "{rows} rows · {pct}% labeled",
                             "es": "{rows} filas · {pct}% etiquetado"},
    "admin.delete.dev_note": {"en": "dev tool — disable in config.py",
                                "es": "herramienta de desarrollo — se desactiva en config.py"},

    # ── admin: confirmar ingesta / borrar base ───────────────────────
    "admin.load.header":     {"en": "Import into the database", "es": "Importar a la base"},
    "admin.load.no_file": {"en": "No file loaded — go to 1 · Upload file.",
                             "es": "No hay archivo cargado — ve a 1 · Cargar archivo."},
    "admin.load.summary_header": {"en": "About to import",
                                    "es": "Lo que se va a importar"},
    "admin.report.file":  {"en": "File", "es": "Archivo"},
    "admin.report.rows_long": {"en": "Rows to insert (long format)",
                                 "es": "Filas a insertar (formato largo)"},
    "admin.report.radiation_profile": {"en": "Radiation QC profile",
                                        "es": "Perfil QC de radiación"},
    "admin.load.btn_import": {"en": "Import into the database",
                                "es": "Importar a la base de datos"},
    "admin.load.btn_importing": {"en": "Importing…", "es": "Importando…"},
    "admin.load.btn_delete_db": {"en": "Delete database", "es": "Eliminar base de datos"},
    "admin.progress.start":  {"en": "Starting load…", "es": "Iniciando carga…"},
    "admin.progress.step1": {"en": "1/5 Loading file", "es": "1/5 Cargando archivo"},
    "admin.progress.step2": {"en": "2/5 Checking arrival", "es": "2/5 Revisando llegada"},
    "admin.progress.step3": {"en": "3/5 Column types", "es": "3/5 Tipos de columnas"},
    "admin.progress.step4": {"en": "4/5 QC labeling", "es": "4/5 QC: etiquetado"},
    "admin.progress.step5": {"en": "5/5 Plotting data", "es": "5/5 Graficando datos"},
    "import.error.no_timestamp": {
        "en": "The file has no TIMESTAMP column. Download the template "
              "from the app to see the expected format.",
        "es": "El archivo no tiene columna TIMESTAMP. Descarga la plantilla "
              "desde la app para ver el formato esperado.",
    },
    "import.error.no_datetime_index": {
        "en": "The Parquet must carry the date as a datetime index. "
              "Download the template from the app to see the expected format.",
        "es": "El Parquet debe traer la fecha como índice datetime. "
              "Descarga la plantilla desde la app para ver el formato esperado.",
    },
    "import.error.tz_aware": {
        "en": "The Parquet index is timezone-aware; ClimaLab stores naive "
              "LOCAL station time. Convert it first, e.g. "
              "df.tz_convert(<station tz>).tz_localize(None).",
        "es": "El índice del Parquet trae zona horaria; ClimaLab almacena "
              "hora LOCAL naive de la estación. Conviértelo primero, p. ej. "
              "df.tz_convert(<tz de la estación>).tz_localize(None).",
    },
    "admin.log.sum_ingest": {
        "en": "{rows} rows · {flagged} labeled non-valid",
        "es": "{rows} filas · {flagged} etiquetadas no-valid",
    },
    "admin.log.sum_skipped": {
        "en": " · {skipped} already existed",
        "es": " · {skipped} ya existían",
    },
    "admin.log.sum_manual": {
        "en": "{variable} → {label} ({rows} points)",
        "es": "{variable} → {label} ({rows} puntos)",
    },
    "admin.log.sum_deletion": {
        "en": "{rows} rows deleted · reason: {reason}",
        "es": "{rows} filas borradas · motivo: {reason}",
    },
    "admin.progress.rows":   {"en": "Loading rows {first}-{last}…",
                                "es": "Cargando filas {first}-{last}…"},
    "admin.progress.mean_year": {"en": "Updating mean year…",
                                   "es": "Actualizando año promedio…"},
    "admin.report.done":     {"en": "Import complete · mean year updated",
                                "es": "Importación completada · año promedio actualizado"},
    "admin.report.inserted": {"en": "Rows inserted", "es": "Filas insertadas"},
    "admin.report.skipped":  {"en": "Rows skipped (already existed)",
                                "es": "Filas omitidas (ya existían)"},
    "admin.report.data_range": {"en": "Data range", "es": "Rango de datos"},
    "admin.report.qc_labels":  {"en": "QC labels", "es": "Etiquetas QC"},
    "admin.delete.warning": {
        "en": "This will permanently delete the entire database, including the "
              "log. Click 'Confirm deletion' to continue.",
        "es": "Esto eliminará permanentemente toda la base de datos, incluida la "
              "bitácora. Haz clic en 'Confirmar eliminación' para continuar.",
    },
    "admin.delete.btn_busy": {"en": "Deleting…", "es": "Eliminando…"},
    "admin.status.btn_busy": {"en": "Applying…", "es": "Aplicando…"},
    "admin.del.btn_busy": {"en": "Deleting…", "es": "Borrando…"},
    "admin.delete.btn_confirm": {"en": "Confirm deletion", "es": "Confirmar eliminación"},
    "admin.notify.db_not_found": {"en": "Database not found.",
                                    "es": "No se encontró la base de datos."},
    "admin.notify.db_locked": {
        "en": "Cannot delete: close open connections or restart the app.",
        "es": "No se puede eliminar: cierre las conexiones abiertas o reinicie la app.",
    },
    "admin.notify.db_delete_error": {"en": "Error deleting the database: {error}",
                                       "es": "Error al eliminar la base de datos: {error}"},
    "admin.notify.db_deleted": {"en": "Database deleted.", "es": "Base de datos eliminada."},

    # ── admin: administrar (etiquetado, borrado) ─────────────────────
    "admin.admin.label_header": {
        "en": "Label by variables and date range or plot selection",
        "es": "Etiquetar por variables y rango de fechas o selección en la gráfica",
    },
    "admin.admin.target_status": {"en": "Target label", "es": "Etiqueta destino"},
    "admin.admin.btn_label":   {"en": "Label", "es": "Etiquetar"},
    "admin.admin.date_range":  {"en": "Date range", "es": "Rango de fechas"},
    "admin.status.no_records": {"en": "No records of '{variable}' in the database.",
                                  "es": "Sin registros de '{variable}' en la base."},
    "admin.status.total":     {"en": "Total records", "es": "Registros totales"},
    "admin.status.date_min":  {"en": "Earliest date", "es": "Fecha mínima"},
    "admin.status.date_max":  {"en": "Latest date", "es": "Fecha máxima"},
    "admin.status.selected":  {"en": "Selected records", "es": "Registros seleccionados"},
    "admin.status.selected_plot": {"en": "Selected on the plot",
                                     "es": "Seleccionados en la gráfica"},
    "admin.status.no_labelable_points": {
        "en": "None of the selected points can be labeled.",
        "es": "Ninguno de los puntos seleccionados se puede etiquetar.",
    },
    "admin.status.will_label_points": {
        "en": "{n} records of '{variable}' selected on the plot will be "
              "labeled '{target}' (between {start} and {end}).",
        "es": "{n} registros de '{variable}' seleccionados en la gráfica se "
              "etiquetarán como '{target}' (entre {start} y {end}).",
    },
    "admin.notify.labeled_points": {
        "en": "{n} records of '{variable}' selected on the plot labeled "
              "'{target}' (between {start} and {end}).",
        "es": "{n} registros de '{variable}' seleccionados en la gráfica "
              "etiquetados como '{target}' (entre {start} y {end}).",
    },
    "admin.status.no_data_plot": {"en": "No data for '{variable}'\n{start} to {end}",
                                    "es": "Sin datos de '{variable}'\n{start} a {end}"},
    "admin.status.plot_title": {"en": "{variable} — {n} records ({start} to {end})",
                                  "es": "{variable} — {n} registros ({start} a {end})"},
    "admin.status.pick_dates": {"en": "Select a date range first.",
                                  "es": "Selecciona primero un rango de fechas."},
    "admin.msg.no_canonical": {
        "en": "No canonical variable arrived: 0 columns mapped. Check the "
              "logger mapping in config.py or download a template.",
        "es": "No llegó ninguna variable canónica: 0 columnas mapeadas. "
              "Revisa el mapeo del logger en config.py o descarga una plantilla.",
    },
    "admin.msg.no_rows": {
        "en": "The file has no rows left after filtering (invalid "
              "timestamps / before min_year).",
        "es": "El archivo quedó sin filas tras el filtrado (timestamps "
              "inválidos / anteriores a min_year).",
    },
    "admin.status.pick_var_dates": {
        "en": "Select at least one variable and a date range.",
        "es": "Selecciona al menos una variable y un rango de fechas.",
    },
    "admin.status.no_records_range": {
        "en": "No records of '{variable}' between {start} and {end}.",
        "es": "Sin registros de '{variable}' entre {start} y {end}.",
    },
    "admin.status.will_label": {
        "en": "{n} records of '{variable}' will be labeled '{target}' ({start} to {end}).",
        "es": "{n} registros de '{variable}' se etiquetarán como '{target}' ({start} a {end}).",
    },
    "admin.status.btn_confirm": {"en": "Confirm labeling", "es": "Confirmar etiquetado"},
    "admin.notify.labeled": {
        "en": "{n} records of '{variable}' labeled '{target}' ({start} to {end}).",
        "es": "{n} registros de '{variable}' etiquetados como '{target}' ({start} a {end}).",
    },
    "admin.admin.preview_header": {"en": "Preview", "es": "Vista previa"},
    "admin.admin.danger_header": {"en": "⚠️ Delete data (danger zone)",
                                    "es": "⚠️ Borrar datos (zona de peligro)"},
    "admin.admin.danger_help": {
        "en": "Only for erroneous ingests (wrong file, wrong resolution). Bad "
              "measurements are NOT deleted: they are labeled. The operation is "
              "irreversible and is recorded in the Log.",
        "es": "Solo para ingestas erróneas (archivo equivocado, resolución "
              "incorrecta). Las mediciones malas NO se borran: se etiquetan. "
              "La operación es irreversible y queda registrada en la Bitácora.",
    },
    "admin.admin.variables": {"en": "Variables", "es": "Variables"},
    "admin.admin.reason":   {"en": "Reason (required)", "es": "Motivo (obligatorio)"},
    "admin.admin.reason_placeholder": {"en": "e.g. 20-min file uploaded by mistake",
                                         "es": "p. ej. archivo a 20 min subido por error"},
    "admin.admin.btn_delete": {"en": "Delete data", "es": "Borrar datos"},
    "admin.del.pick": {"en": "Select variable(s) and a date range.",
                         "es": "Selecciona variable(s) y rango de fechas."},
    "admin.del.reason_required": {"en": "The reason is required (it is stored in the log).",
                                    "es": "El motivo es obligatorio (queda en la bitácora)."},
    "admin.del.no_rows": {"en": "No rows in that selection.",
                            "es": "No hay filas en esa selección."},
    "admin.del.warning": {
        "en": "{n} rows of {variables} between {start} and {end} will be deleted. "
              "This operation is IRREVERSIBLE.",
        "es": "Se borrarán {n} filas de {variables} entre {start} y {end}. "
              "Esta operación es IRREVERSIBLE.",
    },
    "admin.del.btn_confirm": {"en": "Confirm deletion", "es": "Confirmar borrado"},
    "admin.notify.deleted": {
        "en": "{n} rows deleted. Recorded in the Log. Mean year updated.",
        "es": "{n} filas borradas. Registrado en la Bitácora. Año promedio actualizado.",
    },

    # ── coverage: heatmap compartido Admin/Explorer (utils/coverage.py) ──
    "coverage.hover.pct": {
        "en": "%{x|%Y-%m-%d} · %{y}<br>coverage: %{z}%<extra></extra>",
        "es": "%{x|%Y-%m-%d} · %{y}<br>cobertura: %{z}%<extra></extra>",
    },

    # ── admin: cobertura, bitácora, exportar ─────────────────────────
    "admin.coverage.header": {"en": "Database coverage", "es": "Cobertura de la base"},
    "admin.coverage.help": {
        "en": "The % shows USEFUL measurements (value present and status "
              "valid/suspect) against each variable's inferred cadence per day (it "
              "self-adapts if the station changes from 10 min to 1 min). In "
              "weekly/monthly view each cell shows its WORST day — a single "
              "day without data paints its whole period red, so no gap gets "
              "diluted.",
        "es": "El % muestra las mediciones ÚTILES (valor presente y status "
              "valid/suspect) contra la cadencia inferida de cada variable por día "
              "(se auto-adapta si la estación cambia de 10 min a 1 min). En "
              "vista semanal/mensual cada celda muestra su PEOR día — un solo "
              "día sin datos pinta rojo su periodo completo, para que ningún "
              "hueco se diluya.",
    },
    "admin.coverage.empty": {"en": "No data in the database yet",
                               "es": "Sin datos en la base todavía"},
    "admin.log.header": {"en": "Curation history", "es": "Historial de curación"},
    "admin.log.event":  {"en": "Event", "es": "Evento"},
    "admin.event.all":          {"en": "all", "es": "todos"},
    "admin.event.ingest":       {"en": "ingest", "es": "ingesta"},
    "admin.event.manual_label": {"en": "manual labeling", "es": "etiquetado-manual"},
    "admin.event.delete":       {"en": "data deletion", "es": "borrado-datos"},
    "admin.log.detail_header": {"en": "Selected event detail",
                                  "es": "Detalle del evento seleccionado"},
    "admin.log.empty": {"en": "No log records", "es": "Sin registros en la bitácora"},
    "admin.log.pick_row": {"en": "Select a row to see the detail.",
                             "es": "Selecciona una fila para ver el detalle."},
    "admin.ingest.none": {"en": "No ingests recorded", "es": "Sin ingestas registradas"},
    "admin.ingest.last": {"en": "Last ingested file", "es": "Último archivo ingestado"},
    "admin.ingest.meta": {"en": "Ingested on {ts} · data up to {end}",
                            "es": "Ingestado el {ts} · datos hasta {end}"},
    "admin.export.header": {"en": "Export database", "es": "Exportar base de datos"},
    "admin.export.help": {
        "en": "Re-ingestable raw: wide format with canonical names, all measured "
              "values unfiltered by status; it can be re-uploaded in Ingest to "
              "rebuild the readings table. Full with status: long format "
              "(date, variable, value, status) for auditing. Valid data by date "
              "range is downloaded from the explorer app.",
        "es": "Crudo re-ingestable: formato ancho con nombres canónicos, todos "
              "los valores medidos sin filtrar por status; se puede volver a "
              "subir en Ingesta para reconstruir la tabla readings. Completo "
              "con status: formato largo (date, variable, value, status) para "
              "auditoría. Los válidos por rango de fechas se descargan desde la "
              "app de exploración.",
    },
    "admin.export.btn_raw": {"en": "Export re-ingestable raw (Parquet)",
                               "es": "Exportar crudo re-ingestable (Parquet)"},
    "admin.export.btn_full": {"en": "Export full with status (Parquet)",
                                "es": "Exportar completo con status (Parquet)"},

    # ── admin: documentación in-app (modal ⓘ) ────────────────────────
    "admin.docs.title": {"en": "Documentation — ClimaLab Admin",
                           "es": "Documentación — ClimaLab Admin"},
    "admin.docs.intro": {
        "en": "This app manages the ingestion and curation of the station's "
              "data. Ingestion processes one file at a time; curation operates "
              "on the accumulated database. Whatever is labeled valid here is "
              "what the explorer shows to users.",
        "es": "Esta app administra la ingesta y la curación de los datos de "
              "la estación. La ingesta procesa un archivo a la vez; la "
              "curación opera sobre la base ya acumulada. Lo que aquí quede "
              "etiquetado como válido es lo que el explorer muestra a los "
              "usuarios.",
    },
    "admin.docs.principle_h": {"en": "Principle: non-destructive curation",
                                 "es": "Principio: curación no destructiva"},
    "admin.docs.principle_p": {
        "en": "Measured values are never modified or deleted. Quality control "
              "only assigns a status label to each value. A bad measurement is "
              "labeled, not removed; only erroneous ingests are deleted (wrong "
              "file, wrong resolution).",
        "es": "Los valores medidos nunca se modifican ni se borran. El "
              "control de calidad solo asigna una etiqueta de estado "
              "(status) a cada valor. Una medición mala se etiqueta, no se "
              "elimina; solo se borran las ingestas erróneas (archivo "
              "equivocado, resolución incorrecta).",
    },
    "admin.docs.ingest_h": {"en": "«Ingest» group — process a file",
                              "es": "Grupo «Ingesta» — procesar un archivo"},
    "admin.docs.step1_p": {
        "en": "Upload a logger CSV (Campbell TOA5 format) or a Parquet with "
              "the canonical schema; download the templates from the same "
              "panel. The app maps columns to the canonical variables "
              "tolerantly (it reports missing and ignored columns, and only "
              "rejects a file when the timestamp is missing). You will see the "
              "«Arrival check» (invalid timestamps, non-numeric values, "
              "duplicates), the mapping report, the types, the missing-data "
              "matrix (EDA) and a per-variable plot.",
        "es": "Sube un CSV de logger (formato Campbell TOA5) o un "
              "Parquet con el schema canónico; descarga las plantillas "
              "desde el mismo panel. La app mapea las columnas a las "
              "variables canónicas de forma tolerante (reporta faltantes "
              "e ignoradas, nunca rechaza salvo que falte la marca de "
              "tiempo). Verás la «Revisión de llegada» (timestamps "
              "inválidos, valores no numéricos, duplicados), el reporte "
              "de mapeo, los tipos, la matriz de datos faltantes (EDA) y "
              "un gráfico por variable.",
    },
    "admin.docs.step2_p": {
        "en": "Automatic labeling already ran on load. Here you review the "
              "label summary per variable, the table of non-valid values, and "
              "the active QC rules (physical ranges and sentinels, read from "
              "the configuration).",
        "es": "El etiquetado automático ya corrió al cargar. Aquí revisas "
              "el resumen de etiquetas por variable, la tabla de valores "
              "no válidos, y las reglas de QC vigentes (rangos físicos y "
              "centinelas, leídos de la configuración).",
    },
    "admin.docs.step3_p": {
        "en": "«Import into the database» loads the labeled data and "
              "regenerates the mean year. Loading is cumulative: records with "
              "the same date and variable that already exist are skipped (not "
              "overwritten) and the report shows how many rows were inserted "
              "and how many skipped. To fix data already loaded, delete it in "
              "«Database» and import it again. «Delete database» (if enabled) "
              "removes the whole file, including the log — it is an "
              "installation/testing tool.",
        "es": "«Importar a la base de datos» carga los datos etiquetados "
              "y regenera el año promedio. La carga es acumulativa: los "
              "registros con la misma fecha y variable que ya existen se "
              "omiten (no se sobrescriben) y el reporte indica cuántas "
              "filas se insertaron y cuántas se omitieron. Para corregir "
              "datos ya cargados, bórralos en «Base de datos» y vuelve a "
              "importarlos. «Eliminar base de datos» (si está habilitado) "
              "borra todo el archivo, incluida la bitácora — es una "
              "herramienta de instalación/pruebas.",
    },
    "admin.docs.db_h": {"en": "«Database» group — curate the accumulated database",
                          "es": "Grupo «Base de datos» — curar la base acumulada"},
    "admin.docs.log_p": {
        "en": "Curation history: every ingest, manual labeling and "
              "deletion leaves its trace, with the detail "
              "(mapping, QC parameters, counts) in JSON.",
        "es": "Historial de curación: cada ingesta, etiquetado manual "
              "y borrado deja su rastro, con el "
              "detalle (mapeo, parámetros de QC, conteos) en JSON.",
    },
    "admin.docs.admin_p": {
        "en": "Label manually by variable and date range (with two-step "
              "confirmation). You can choose several variables: the "
              "«Preview» draws one row per variable on a shared time "
              "axis, and labeling a date range applies to all of them. "
              "The «Preview» plots the values colored by "
              "label: click a label in the legend to hide or show it, "
              "drag to zoom and the zoom becomes the date range "
              "(double-click to return to the full record). With the "
              "box select or lasso tool of the plot you enclose the "
              "points to label: «Label» then changes only those points "
              "(click outside the selection to clear it); with no selection "
              "it labels the whole date range. "
              "The «danger zone» deletes rows by variable and date "
              "with a mandatory reason, and it is recorded in the log.",
        "es": "Etiqueta manualmente por variable y rango de fechas (con "
              "confirmación en dos pasos). Puedes elegir varias variables: "
              "la «Vista previa» dibuja una fila por variable con el "
              "tiempo compartido, y etiquetar un rango de fechas aplica a "
              "todas. La «Vista previa» grafica los "
              "valores coloreados por etiqueta: haz clic en una etiqueta "
              "de la leyenda para ocultarla o mostrarla, arrastra para "
              "hacer zoom y el zoom se vuelve el rango de fechas (doble "
              "clic para volver al registro completo). Con la herramienta "
              "box select o lasso de la gráfica encierras los puntos a "
              "etiquetar: «Etiquetar» cambia entonces solo esos puntos "
              "(clic fuera de la selección para quitarla); sin selección "
              "etiqueta todo el rango de fechas. "
              "La «zona de peligro» "
              "borra filas por variable y fecha con motivo obligatorio, y "
              "queda registrado en la bitácora.",
    },
    "admin.docs.coverage_p": {
        "en": "Heatmap of % of data per day and variable. The resolution is "
              "inferred from the data itself; in weekly/monthly view each "
              "cell shows its worst day so no gap gets diluted.",
        "es": "Mapa de calor de % de datos por día y variable. La resolución "
              "se infiere de los propios datos; en vista semanal/mensual "
              "cada celda muestra su peor día para que ningún hueco se "
              "diluya.",
    },
    "admin.docs.export_p": {
        "en": "Backups of the whole database in Parquet: re-ingestable raw "
              "(wide format with canonical names, all values unfiltered; it "
              "can be re-uploaded in «Ingest» to rebuild the database) or full "
              "with the status column (long format, for auditing). Valid data "
              "by date range is downloaded from the explorer app.",
        "es": "Respaldos de toda la base en Parquet: crudo re-ingestable "
              "(formato ancho con nombres canónicos, todos los valores "
              "sin filtrar; se puede volver a subir en «Ingesta» para "
              "reconstruir la base) o completo con la columna status "
              "(formato largo, para auditoría). Los válidos por rango de "
              "fechas se descargan desde la app de exploración.",
    },
    "admin.docs.status_h": {"en": "Quality labels (status)",
                              "es": "Etiquetas de calidad (status)"},
    "admin.docs.status_valid": {
        "en": "valid data; served to the explorer.",
        "es": "dato válido; se sirve al explorer.",
    },
    "admin.docs.status_suspect": {
        "en": "physically possible but improbable or inconsistent "
              "(radiation QC: extremely-rare limits, component closure, "
              "clear-sky ceiling, tropical minima). Served to the explorer "
              "alongside valid.",
        "es": "físicamente posible pero improbable o inconsistente (QC de "
              "radiación: límites extremadamente raros, cierre de "
              "componentes, techo de cielo claro, mínimos tropicales). Se "
              "sirve al explorer junto con valid.",
    },
    "admin.docs.status_bad": {
        "en": "failed a deterministic test: sentinel from a failing sensor, "
              "outside the physical range, positive irradiance at night or "
              "over the BSRN physically-possible ceiling. The cause lives in "
              "the qc_flags bitmask.",
        "es": "falló una prueba determinista: centinela de sensor en falla, "
              "fuera del rango físico, irradiancia positiva de noche o sobre "
              "el techo físicamente posible BSRN. La causa vive en la "
              "máscara qc_flags.",
    },
    "admin.docs.status_missing": {
        "en": "the datalogger reported no measurement (real gap; never the "
              "night). Only the logger produces it — it cannot be assigned "
              "manually.",
        "es": "el datalogger no reportó medición (hueco real; nunca la "
              "noche). Solo lo produce el logger — no se asigna manualmente.",
    },
    "admin.docs.status_note": {
        "en": "Only «valid» and «suspect» values reach the explorer, with "
              "nighttime irradiance set to zero. Labeling a value as «bad» "
              "hides it from the explorer without deleting it from the "
              "database; manual changes set the manual_override bit in "
              "qc_flags, preserving the original provenance.",
        "es": "Solo los valores «valid» y «suspect» llegan al explorer, con "
              "la irradiancia nocturna puesta en cero. Etiquetar un valor "
              "como «bad» lo oculta del explorer sin borrarlo de la base; "
              "los cambios manuales encienden el bit manual_override en "
              "qc_flags, preservando la procedencia original.",
    },
    "admin.docs.lifecycle_h": {"en": "Data life cycle",
                                 "es": "Ciclo de vida del dato"},
    "admin.docs.lifecycle_p": {
        "en": "file → labeling (QC: verdict + provenance bits) → database → "
              "curation (manual labeling, deletion of errors) → what the "
              "explorer shows.",
        "es": "archivo → etiquetado (QC: veredicto + bits de procedencia) → "
              "base de datos → curación (etiquetado manual, borrado de "
              "errores) → lo que ve el explorer.",
    },

    # ── comfort (Confort térmico) ──────────────────────────────────────
    "comfort.nav.temperature": {"en": "Comfort temperature", "es": "Temperatura de confort"},
    "comfort.nav.ddh":         {"en": "Discomfort degree-hours", "es": "Grados-hora de disconfort"},
    "comfort.nav.heatmap":     {"en": "Heat map", "es": "Heat map"},
    "comfort.nav.utci":        {"en": "UTCI", "es": "UTCI"},
    "comfort.input.lines":     {"en": "Show lines:", "es": "Mostrar líneas:"},
    "comfort.line.tdb":        {"en": "Daily average air temperature",
                                "es": "Temperatura del aire promedio diario"},
    "comfort.line.ashrae_cmf": {"en": "ASHRAE 55 comfort temperature",
                                "es": "Temperatura de confort ASHRAE 55"},
    "comfort.line.ashrae80":   {"en": "ASHRAE 55 comfort zone (80%)",
                                "es": "Zona de confort ASHRAE 55 (80%)"},
    "comfort.line.ashrae90":   {"en": "ASHRAE 55 comfort zone (90%)",
                                "es": "Zona de confort ASHRAE 55 (90%)"},
    "comfort.line.auliciems_tn": {"en": "Auliciems neutrality temperature",
                                  "es": "Temperatura de neutralidad de Auliciems"},
    "comfort.line.morillon_zone": {"en": "Morillón comfort zone",
                                   "es": "Zona de confort Morillón"},
    "comfort.input.model":     {"en": "Select a model", "es": "Selecciona un modelo"},
    "comfort.warn.rm_out_of_range": {
        "en": ("⚠ {n} days outside the adaptive model's validity "
               "(running mean 10–33.5 °C): no bands shown"),
        "es": ("⚠ {n} días fuera de la validez del modelo adaptativo "
               "(media móvil 10–33.5 °C): sin bandas"),
    },
    "comfort.utci.shade":      {"en": "In the shade", "es": "A la sombra"},
    "comfort.utci.sun":        {"en": "In the sun", "es": "Al sol"},
    "comfort.modal.adaptive_title": {"en": "Adaptive comfort temperature",
                                     "es": "Temperatura de confort adaptativo"},
    "comfort.modal.ddh_title":  {"en": "Discomfort degree-hours (DDH)",
                                 "es": "Grados-hora de disconfort (DDH)"},
    "comfort.modal.heatmap_title": {"en": "Thermal comfort heat map",
                                    "es": "Heat map de confort térmico"},
    "comfort.modal.utci_title": {"en": "Universal Thermal Climate Index (UTCI)",
                                 "es": "Índice Universal de Clima Térmico (UTCI)"},
    "comfort.modal.adaptive_md": {
        "en": """
**What it shows**

The daily mean air temperature over shaded comfort **bands** from two
adaptive models. Click items in the legend to show or hide each band;
drag on the plot to zoom into a season.

**How each band is computed**

- **ASHRAE 55 (adaptive)**: comfort temperature *per day*,
  **T꜀ = 0.31 · t_rm + 17.8**, where t_rm is the exponential running
  mean (α = 0.8) of the outdoor temperature over the **preceding 30
  calendar days** (at least 7 days with data). The bands are
  acceptability zones around T꜀: **80%** of occupants satisfied =
  T꜀ ± 3.5 °C, **90%** = T꜀ ± 2.5 °C. On days with mean temperature
  ≥ 25 °C and enough air movement, the upper limits rise (elevated air
  speed credit: +1.2 to +2.2 °C). The model is valid for
  10 ≤ t_rm ≤ 33.5 °C; days outside that range show no bands and are
  counted in the subtitle.
- **Morillón**: neutrality temperature *per month*,
  **Tn = 17.6 + 0.31 · T̄month** (Auliciems), where T̄month is the mean
  temperature of that month. Its band is **Tn ± amplitude/2**, with the amplitude
  (2.5 to 7 °C) assigned according to the month's mean temperature
  oscillation (mean of daily maxima minus mean of daily minima) — both
  the center and the width of the zone change every month.

**Assumptions**

- Mean radiant temperature = air temperature (outdoor, shaded screen).
- The model's air speed is the station's daily mean wind brought down to
  occupant level (1.5 m) with a boundary-layer power-law profile
  (α = 0.22, rough wooded terrain, as in EnergyPlus).
- All curves are daily means.

Both models are *adaptive*: the comfort reference moves with the climate
people have been experiencing — that is why the bands are not horizontal.
""",
        "es": """
**Qué muestra**

La temperatura media diaria del aire sobre **bandas** sombreadas de
confort de dos modelos adaptativos. Haz clic en la leyenda para mostrar
u ocultar cada banda; arrastra sobre la gráfica para hacer zoom en una
temporada.

**Cómo se calcula cada banda**

- **ASHRAE 55 (adaptativo)**: temperatura de confort *por día*,
  **T꜀ = 0.31 · t_rm + 17.8**, donde t_rm es la media móvil exponencial
  (α = 0.8) de la temperatura exterior de los **30 días calendario
  previos** (mínimo 7 días con dato). Las bandas son zonas de
  aceptabilidad alrededor de T꜀: **80%** de ocupantes satisfechos =
  T꜀ ± 3.5 °C, **90%** = T꜀ ± 2.5 °C. En días con temperatura media
  ≥ 25 °C y suficiente movimiento de aire, los límites superiores suben
  (crédito por velocidad de aire: +1.2 a +2.2 °C). El modelo es válido
  para 10 ≤ t_rm ≤ 33.5 °C; los días fuera de ese rango no muestran
  bandas y se cuentan en el subtítulo.
- **Morillón**: temperatura de neutralidad *por mes*,
  **Tn = 17.6 + 0.31 · T̄mes** (Auliciems), donde T̄mes es la temperatura
  media de ese mes. Su banda es **Tn ± amplitud/2**, con la amplitud (2.5 a 7 °C)
  asignada según la oscilación media del mes (media de máximas diarias
  menos media de mínimas diarias) — el centro y el ancho de la zona
  cambian mes a mes.

**Supuestos**

- Temperatura radiante media = temperatura del aire (exterior, a la
  sombra de caseta).
- La velocidad de aire del modelo es el viento medio diario de la
  estación llevado a nivel de persona (1.5 m) con un perfil de capa
  límite de ley de potencia (α = 0.22, terreno rugoso/arbolado, como
  EnergyPlus).
- Todas las curvas son medias diarias.

Ambos modelos son *adaptativos*: la referencia de confort se mueve con el
clima que la gente venía experimentando — por eso las bandas no son
horizontales.
""",
    },
    "comfort.modal.ddh_md": {
        "en": """
**How it is computed**

Temperature is averaged to hourly steps and every hour of the year is
compared against the **comfort zone** of the selected model — discomfort
starts at the edge of the zone, not at its center:

- **Heat degree-hours** (red) = Σ max(0, T − upper limit), in °C·h
- **Cold degree-hours** (blue) = Σ max(0, lower limit − T), in °C·h
- **Comfort** (green) = hours inside the zone — note: it is measured in
  **hours**, not °C·h (inside the zone there are no "excess degrees" to
  accumulate).

In degree-hours, doubling the temperature excess or doubling its
duration weigh the same.

**The comfort zone by model**

- **Morillón**: one zone *per month*, **Tn ± amplitude/2**, with
  **Tn = 17.6 + 0.31 · T̄month** (Auliciems) and the amplitude
  (2.5 to 7 °C) according to that month's mean daily temperature
  oscillation.
- **ASHRAE 55 (adaptive)**: one zone *per day* — the 80% acceptability
  band, **T꜀ ± 3.5 °C**, with **T꜀ = 0.31 · t_rm + 17.8** where t_rm is
  the exponential running mean of the outdoor temperature of the
  preceding days (up to 30 days, minimum 7).
""",
        "es": """
**Cómo se calcula**

La temperatura se promedia a paso horario y cada hora del año se compara
contra la **zona de confort** del modelo elegido — el disconfort empieza
en el borde de la zona, no en su centro:

- **Grados-hora de calor** (rojo) = Σ max(0, T − límite superior), en °C·h
- **Grados-hora de frío** (azul) = Σ max(0, límite inferior − T), en °C·h
- **Confort** (verde) = horas dentro de la zona — ojo: se mide en
  **horas**, no en °C·h (dentro de la zona no hay "grados de exceso" que
  acumular).

En los grados-hora, duplicar el exceso de temperatura o duplicar su
duración pesan lo mismo.

**La zona de confort según el modelo**

- **Morillón**: una zona *por mes*, **Tn ± amplitud/2**, con
  **Tn = 17.6 + 0.31 · T̄mes** (Auliciems) y la amplitud (2.5 a 7 °C)
  según la oscilación media diaria de ese mes.
- **ASHRAE 55 (adaptativo)**: una zona *por día* — la banda de
  aceptabilidad del 80%, **T꜀ ± 3.5 °C**, con **T꜀ = 0.31 · t_rm + 17.8**
  donde t_rm es la media móvil exponencial de la temperatura exterior de
  los días previos (hasta 30 días, mínimo 7).
""",
    },
    "comfort.modal.heatmap_md": {
        "en": """
**How it is computed**

Temperature is averaged to hourly steps and each cell (month, hour) is
the average of that combination in the selected year — e.g. the
(Apr, 15:00) cell is the average of all the 15:00 hours of April of that
year. The color classifies that average against the comfort zone of its
month.

**Comfort zone (Morillón model)**

- Neutrality temperature *per month*: **Tn = 17.6 + 0.31 · T̄month**
  (Auliciems), where T̄month is the mean temperature of that month.
- Comfort zone: **Tn ± amplitude/2**. The amplitude (2.5 to 7 °C) is
  assigned according to the month's mean temperature oscillation
  (difference between the mean of daily maxima and of daily minima).
  The subtitle shows the range the monthly Tn spans over the year.
- Years with coverage below 80% are flagged with ⚠ in the selector and
  the subtitle: their Tn is biased by the available months.

**Colors**: blue = cold (below the zone), green = comfort, red = heat
(above the zone), black = no data.
""",
        "es": """
**Cómo se calcula**

La temperatura se promedia a paso horario y cada celda (mes, hora) es el
promedio de esa combinación en el año seleccionado — p. ej. la celda
(Abr., 15:00) es el promedio de todas las 15:00 de abril de ese año. El
color clasifica ese promedio contra la zona de confort de su mes.

**Zona de confort (modelo de Morillón)**

- Temperatura de neutralidad *por mes*: **Tn = 17.6 + 0.31 · T̄mes**
  (Auliciems), donde T̄mes es la temperatura media de ese mes.
- Zona de confort: **Tn ± amplitud/2**. La amplitud (2.5 a 7 °C) se
  asigna según la oscilación media del mes (diferencia entre la media de
  máximas y de mínimas diarias). El subtítulo muestra el rango que la Tn
  mensual recorre en el año.
- Los años con cobertura menor a 80% se marcan con ⚠ en el selector y el
  subtítulo: su Tn viene sesgada por los meses disponibles.

**Colores**: azul = frío (bajo la zona), verde = confort, rojo = calor
(sobre la zona), negro = sin datos.
""",
    },
    "comfort.modal.utci_md": {
        "en": """
**What is the UTCI**

The Universal Thermal Climate Index (UTCI) is the "equivalent
temperature" a reference person walking outdoors would feel: the
temperature of a reference environment (calm wind, moderate humidity, no
extra radiation) that would produce the same physiological response as
the actual conditions. It is computed from air temperature, wind speed,
relative humidity and mean radiant temperature (Tmrt), using
`pythermalcomfort`. The chart counts the hours of the period in each
thermal stress category.

**Exposure**

- **In the shade**: Tmrt = air temperature (no direct solar load).
- **In the sun**: Tmrt = air temperature + ΔTmrt using the SolarCal
  model equations (ASHRAE 55) and the **three radiation components
  measured** by the station: direct (DNI, projected by the site's solar
  altitude), diffuse (DHI) and ground-reflected (albedo × GHI) — unlike
  standard SolarCal, which estimates the diffuse component as 0.2·DNI
  and fails under cloudy skies. Assumptions: standing person, body fully
  exposed to the sun, skin/clothing absorptivity 0.7, sun from the side
  and ground albedo 0.2. Daytime hours without radiation measurements
  are not counted.

**Wind height and validity range**

The UTCI polynomial is defined with wind at 10 m: the station wind is
converted to its 10 m equivalent with a boundary-layer power-law
profile (α = 0.22, rough wooded terrain, as in EnergyPlus) before
evaluating it. The polynomial is only valid for −50 < T < 50 °C, wind
between 0.5 and 17 m/s (at 10 m) and −30 < Tmrt − T < 70 °C. Hours
measured outside those ranges — typically calm nights — are excluded
from the count and reported in the chart title.

**Categories (UTCI in °C)**

| UTCI | Category |
|---|---|
| < −40 | Extreme cold stress |
| −40 to −27 | Very strong cold stress |
| −27 to −13 | Strong cold stress |
| −13 to 0 | Moderate cold stress |
| 0 to 9 | Slight cold stress |
| **9 to 26** | **No thermal stress** |
| 26 to 32 | Moderate heat stress |
| 32 to 38 | Strong heat stress |
| 38 to 46 | Very strong heat stress |
| ≥ 46 | Extreme heat stress |
""",
        "es": """
**Qué es el UTCI**

El Índice Universal de Clima Térmico (UTCI, *Universal Thermal Climate
Index*) es la "temperatura equivalente" que sentiría una persona de
referencia caminando al aire libre: la temperatura de un ambiente de
referencia (viento en calma, humedad moderada, sin radiación extra) que
produciría la misma respuesta fisiológica que las condiciones reales. Se
calcula con la temperatura del aire, la velocidad del viento, la humedad
relativa y la temperatura radiante media (Tmrt), usando
`pythermalcomfort`. La gráfica cuenta las horas del periodo en cada
categoría de estrés térmico.

**Exposición**

- **A la sombra**: Tmrt = temperatura del aire (sin carga solar directa).
- **Al sol**: Tmrt = temperatura del aire + ΔTmrt con las ecuaciones del
  modelo SolarCal (ASHRAE 55) y las **tres componentes de radiación
  medidas** por la estación: la directa (DNI, proyectada según la altura
  solar del sitio), la difusa (DHI) y la reflejada por el suelo (albedo ×
  GHI) — a diferencia del SolarCal estándar, que estima la difusa como
  0.2·DNI y falla con cielo nublado. Supuestos: persona de pie, cuerpo
  totalmente expuesto al sol, absortividad de piel/ropa 0.7, sol de
  costado y albedo del suelo 0.2. Las horas diurnas sin medición de
  radiación no se cuentan.

**Altura del viento y rango de validez**

El polinomio del UTCI está definido con viento a 10 m: el viento de la
estación se convierte a su equivalente a 10 m con un perfil de capa
límite de ley de potencia (α = 0.22, terreno rugoso/arbolado, como
EnergyPlus) antes de evaluarlo. El polinomio solo es válido para
−50 < T < 50 °C, viento entre 0.5 y 17 m/s (a 10 m) y
−30 < Tmrt − T < 70 °C. Las horas medidas fuera de esos rangos —
típicamente noches en calma — se excluyen del conteo y se reportan en
el título de la gráfica.

**Categorías (UTCI en °C)**

| UTCI | Categoría |
|---|---|
| < −40 | Frío extremo |
| −40 a −27 | Frío muy fuerte |
| −27 a −13 | Frío fuerte |
| −13 a 0 | Frío moderado |
| 0 a 9 | Frío ligero |
| **9 a 26** | **Sin estrés** |
| 26 a 32 | Calor moderado |
| 32 a 38 | Calor fuerte |
| 38 a 46 | Calor muy fuerte |
| ≥ 46 | Calor extremo |
""",
    },
    "comfort.plot.adaptive_title": {"en": "Outdoor temperature vs adaptive comfort",
                                    "es": "Temperatura exterior vs confort adaptativo"},
    "comfort.line.ashrae80_low": {"en": "ASHRAE 55 lower limit (80%)",
                                  "es": "Límite inferior ASHRAE 55 (80%)"},
    "comfort.line.ashrae80_up":  {"en": "ASHRAE 55 upper limit (80%)",
                                  "es": "Límite superior ASHRAE 55 (80%)"},
    "comfort.line.ashrae90_low": {"en": "ASHRAE 55 lower limit (90%)",
                                  "es": "Límite inferior ASHRAE 55 (90%)"},
    "comfort.line.ashrae90_up":  {"en": "ASHRAE 55 upper limit (90%)",
                                  "es": "Límite superior ASHRAE 55 (90%)"},
    "comfort.line.morillon_low": {"en": "Morillón lower limit", "es": "Límite inferior Morillón"},
    "comfort.line.morillon_up":  {"en": "Morillón upper limit", "es": "Límite superior Morillón"},
    "comfort.cat.cold":    {"en": "Cold", "es": "Frío"},
    "comfort.cat.comfort": {"en": "Comfort", "es": "Confort"},
    "comfort.cat.heat":    {"en": "Heat", "es": "Calor"},
    "comfort.hover.heatmap": {"en": "%{x} · %{y}<br>Mean T: %{customdata:.1f} °C — %{text}<extra></extra>",
                              "es": "%{x} · %{y}<br>T media: %{customdata:.1f} °C — %{text}<extra></extra>"},
    "comfort.plot.zone_year":  {"en": "Thermal comfort zone — year {year}",
                                "es": "Zona de confort térmico — año {year}"},
    "comfort.plot.zone_years": {"en": "Thermal comfort zone — hourly average of {years}",
                                "es": "Zona de confort térmico — promedio horario de {years}"},
    "comfort.plot.zone_sub":   {"en": "Morillón: monthly Tn {tn} °C, comfort zone within [{low}, {high}] °C",
                                "es": "Morillón: Tn mensual {tn} °C, zona de confort dentro de [{low}, {high}] °C"},
    "comfort.plot.zone_sub_navg": {"en": " (average of {n} years)", "es": " (promedio de {n} años)"},
    "comfort.warn.low_coverage": {"en": " · ⚠ coverage below 80%",
                                  "es": " · ⚠ cobertura menor a 80%"},
    "comfort.warn.utci_out_of_range": {
        "en": "⚠ {n} h measured but outside the UTCI validity range, not counted ({calm} h of calm wind < 0.5 m/s)",
        "es": "⚠ {n} h medidas pero fuera del rango de validez del UTCI, no contadas ({calm} h de viento en calma < 0.5 m/s)",
    },
    "comfort.warn.low_coverage_years": {
        "en": "<br>⚠ years with coverage below 80%: {years} — Tn weighted by data hours",
        "es": "<br>⚠ años con cobertura menor a 80%: {years} — Tn ponderada por horas de datos",
    },
    "comfort.warn.no_data_pct": {"en": " · no data (black): {pct}%",
                                 "es": " · sin datos (negro): {pct}%"},
    "comfort.axis.month_of_year": {"en": "Month of year", "es": "Mes del año"},
    "comfort.axis.week_of_year":  {"en": "Week of year", "es": "Semana del año"},
    "comfort.label.year":     {"en": "year {year}", "es": "año {year}"},
    "comfort.label.range":    {"en": "{start} to {end}", "es": "{start} a {end}"},
    "comfort.label.coverage": {"en": "{period} (coverage {coverage}{warn})",
                               "es": "{period} (cobertura {coverage}{warn})"},
    "comfort.plot.ddh_title": {"en": "Discomfort degree-hours ({model})",
                               "es": "Grados-hora de disconfort ({model})"},
    "comfort.axis.ddh": {
        "en": "Cold/Heat: degree-hours outside the zone [°C·h] · Comfort: hours inside the zone [h]",
        "es": "Frío/Calor: grados-hora fuera de la zona [°C·h] · Confort: horas dentro de la zona [h]",
    },
    "comfort.utci.extreme_cold":     {"en": "Extreme cold stress", "es": "Frío extremo"},
    "comfort.utci.very_strong_cold": {"en": "Very strong cold stress", "es": "Frío muy fuerte"},
    "comfort.utci.strong_cold":      {"en": "Strong cold stress", "es": "Frío fuerte"},
    "comfort.utci.moderate_cold":    {"en": "Moderate cold stress", "es": "Frío moderado"},
    "comfort.utci.slight_cold":      {"en": "Slight cold stress", "es": "Frío ligero"},
    "comfort.utci.no_stress":        {"en": "No thermal stress", "es": "Sin estrés"},
    "comfort.utci.moderate_heat":    {"en": "Moderate heat stress", "es": "Calor moderado"},
    "comfort.utci.strong_heat":      {"en": "Strong heat stress", "es": "Calor fuerte"},
    "comfort.utci.very_strong_heat": {"en": "Very strong heat stress", "es": "Calor muy fuerte"},
    "comfort.utci.extreme_heat":     {"en": "Extreme heat stress", "es": "Calor extremo"},
    "comfort.utci.none":             {"en": "Uncategorized", "es": "Sin categoría"},
    "comfort.utci.in_sun":   {"en": "in the sun", "es": "al sol"},
    "comfort.utci.in_shade": {"en": "in the shade", "es": "a la sombra"},
    "comfort.plot.utci_title": {"en": "Hours by thermal stress category (UTCI, {exposure})",
                                "es": "Horas por categoría de estrés térmico (UTCI, {exposure})"},
    "comfort.axis.time_h": {"en": "Time [h]", "es": "Tiempo [h]"},

    # ── pv (FotoVoltaica) ──────────────────────────────────────────────
    "pv.title":            {"en": "Solar photovoltaic analysis",
                            "es": "Análisis solar fotovoltaico"},
    "pv.input.module":     {"en": "Select a PV module model",
                            "es": "Selecciona un modelo de módulo FV"},
    "pv.input.assembly":   {"en": "Select a mounting type",
                            "es": "Selecciona un modo de instalación"},
    "pv.assembly.open_rack": {"en": "Mono/polycrystalline module on open rack",
                              "es": "Módulo monocristalino/policristalino en rack abierto"},
    "pv.assembly.insulated": {"en": "Module on insulated-back structure",
                              "es": "Módulo en estructura con aislamiento"},
    "pv.input.inverter":   {"en": "Select an inverter model",
                            "es": "Seleccione un modelo de inversor"},
    "pv.input.losses":     {"en": "Losses % (optical, soiling)",
                            "es": "Pérdidas % (ópticas, suciedad)"},
    "pv.input.tilt":       {"en": "Module tilt angle (°)",
                            "es": "Ángulo de inclinación del módulo (°)"},
    "pv.input.azimuth":    {"en": "Module azimuth angle (°)",
                            "es": "Ángulo de azimuth del módulo (°)"},
    "common.btn.calculate": {"en": "Calculate", "es": "Calcular"},
    "common.btn.calculating": {"en": "Calculating…", "es": "Calculando…"},
    "common.btn.help":     {"en": "ℹ️ Help", "es": "ℹ️ Ayuda"},
    "pv.help.title":       {"en": "Relevant information", "es": "Información relevante"},
    "pv.help.html": {
        "en": """<ul>
            <li><strong>Losses</strong> are for a single module (1%-3%), not for a string.</li>
            <li>The <strong>azimuth</strong> angle is the module orientation relative to true north.</li>
            <li>An azimuth of <strong>180°</strong> means facing south; <strong>90°</strong> is east.</li>
            <li><strong>POA</strong> means <em>plane-of-array</em>: the plane of the PV module.</li>
            <li><strong>POA irradiance</strong> is the irradiance on a plane or PV module in [W/m^2].</li>
            <li><strong>Energy from POA irradiance</strong> in the bar chart accounts for the module area, hence the unit is kWh.</li>
            <li><strong>PSH</strong> means <em>peak sun hours</em>.</li>
        </ul>""",
        "es": """<ul>
            <li><strong>Pérdidas</strong> para un sólo módulo (1%-3%), no para un string.</li>
            <li>El ángulo de <strong>azimuth</strong> representa la orientación del módulo respecto al norte geográfico.</li>
            <li>Un azimuth de <strong>180°</strong> indica orientación al sur; <strong>90°</strong> es el este.</li>
            <li><strong>POA</strong> significa <em>plane-of-array</em>: el plano del módulo FV.</li>
            <li><strong>Irradiancia POA</strong> es la irradiancia sobre un plano o módulo FV en [W/m^2].</li>
            <li><strong>Energía por irradiancia POA</strong> en el gráfico de barras contempla el área del módulo correspondiente, por ello, la unidad es kWh.</li>
            <li><strong>HSP</strong> significa <em>hora solar pico</em>.</li>
        </ul>""",
    },
    "pv.btn.download_poa": {"en": "Download POA irradiance + AC power data",
                            "es": "Descargar datos irradiancia POA + Potencia AC"},
    "pv.table.hsp_title":  {"en": "Monthly and annual average PSH by tilt",
                            "es": "Tabla de HSP promedio mensual y anual por inclinación"},
    "pv.btn.download_hsp": {"en": "Download PSH table", "es": "Descargar tabla HSP"},

    # ── plots (explorer: matplotlib + año promedio) ────────────────────
    "plots.axis.temperature": {"en": "Temperature [°C]", "es": "Temperatura [°C]"},
    "plots.axis.pressure":    {"en": "Pressure [hPa]", "es": "Presión [hPa]"},
    "plots.axis.irradiance":  {"en": "Irradiance [W/m2]", "es": "Irradiancia [W/m2]"},
    "plots.axis.rh":          {"en": "RH [%]", "es": "HR [%]"},
    "plots.windrose.title":   {"en": "Wind Rose", "es": "Rosa de Vientos"},
    "plots.range.month":      {"en": "1 m", "es": "1 m"},
    "plots.range.6months":    {"en": "6 m", "es": "6 m"},
    "plots.range.year":       {"en": "1 y", "es": "1 a"},
    "plots.range.all":        {"en": "All", "es": "Todo"},
    "plots.legend.tdb_mean":  {"en": "Mean TDB", "es": "TDB media"},
    "plots.hover.mean":       {"en": "Mean: %{y:.1f} °C", "es": "Media: %{y:.1f} °C"},
    "plots.hover.avg":        {"en": "Average: %{y:.2f}°C<extra></extra>",
                               "es": "Promedio: %{y:.2f}°C<extra></extra>"},
    "plots.hover.ghi":        {"en": "GHI: %{y:.2f} kWh/m²·day<extra></extra>",
                               "es": "GHI: %{y:.2f} kWh/m²·día<extra></extra>"},
    "plots.annot.avg_ghi":    {"en": "average {value} kWh/m²·day",
                               "es": "promedio {value} kWh/m²·día"},
    "plots.mean_year.title":  {"en": "Mean year: daily temperature and GHI insolation",
                               "es": "Año promedio: temperatura e insolación GHI diarias"},
    "plots.axis.ghi_insolation": {"en": "GHI insolation (kWh/m²·day)",
                                  "es": "Insolación GHI (kWh/m²·día)"},

    # ── pv: figuras y tabla HSP ────────────────────────────────────────
    "pv.plot.avg_day":     {"en": "Day with annual average irradiance",
                            "es": "Día con irradiancia promedio anual"},
    "pv.plot.hsp_title":   {"en": "Annual average PSH for the selected tilt",
                            "es": "Visualización de HSP promedio anual para la inclinación seleccionada"},
    "pv.axis.irradiance":  {"en": "Irradiance (W/m^2)", "es": "Irradiancia (W/m^2)"},
    "pv.plot.gen_bar":     {"en": "PV generation", "es": "Generación FV"},
    "pv.plot.poa_bar":     {"en": "POA irradiance", "es": "Irradiancia POA"},
    "pv.plot.monthly_title": {"en": "Monthly energy: PV generation vs POA irradiance",
                              "es": "Energía mensual: Generación FV vs Irradiancia POA"},
    "pv.plot.max_day":     {"en": "Day with maximum energy ({date})",
                            "es": "Día con máxima energía ({date})"},
    "pv.plot.min_day":     {"en": "Day with minimum energy ({date})",
                            "es": "Día con mínima energía ({date})"},
    "pv.plot.poa_compare_title": {
        "en": "POA global irradiance: maximum- vs minimum-energy day of the year",
        "es": "Comparación de irradiancias (POA global) del día de máxima y mínima energía del año",
    },
    "pv.plot.ac_compare_title": {
        "en": "AC power: maximum- vs minimum-energy day of the year",
        "es": "Comparación de potencia AC del día de máxima y mínima energía del año",
    },
    "pv.axis.irradiance_sup": {"en": "Irradiance (W/m²)", "es": "Irradiancia (W/m²)"},
    "pv.axis.ac_power":    {"en": "AC power [W]", "es": "Potencia AC [W]"},
    "pv.hsp.month_col":    {"en": "{month} (h)", "es": "{month} (h)"},
    "pv.hsp.avg_col":      {"en": "Average (h)", "es": "Promedio (h)"},
    "pv.hsp.tilt_col":     {"en": "Tilt (°)", "es": "Inclinación (°)"},

    # ── sunpath ────────────────────────────────────────────────────────
    "sunpath.title":            {"en": "Interactive sun path",
                                 "es": "Trayectoria solar interactiva"},
    "sunpath.input.lat":        {"en": "Latitude:", "es": "Latitud:"},
    "sunpath.hint.lat":         {"en": "North positive, South negative",
                                 "es": "Norte positivo, Sur negativo"},
    "sunpath.input.lon":        {"en": "Longitude:", "es": "Longitud:"},
    "sunpath.hint.lon":         {"en": "East positive, West negative",
                                 "es": "Este positivo, Oeste negativo"},
    "sunpath.input.time_mode":  {"en": "Time reference:", "es": "Horario:"},
    "sunpath.option.civil":     {"en": "Standard (civil) time",
                                 "es": "Horario estándar (civil)"},
    "sunpath.option.solar":     {"en": "True solar time",
                                 "es": "Horario solar verdadero"},
    "sunpath.input.gmt_offset": {"en": "GMT offset:", "es": "Desfase GMT:"},
    "sunpath.input.plot_type":  {"en": "Plot type:", "es": "Tipo de gráfico:"},
    "sunpath.option.cartesian": {"en": "Cartesian", "es": "Cartesiano"},
    "sunpath.option.polar":     {"en": "Polar", "es": "Polar"},
    "sunpath.mode.civil":       {"en": "civil", "es": "civil"},
    "sunpath.mode.solar":       {"en": "solar", "es": "solar"},
    "sunpath.hover.cartesian":  {"en": "Date: %{text}<br>Azimuth: %{x:.1f}°<br>Elevation: %{y:.1f}°",
                                 "es": "Fecha: %{text}<br>Azimut: %{x:.1f}°<br>Elevación: %{y:.1f}°"},
    "sunpath.hover.polar":      {"en": "Date: {date}<br>Azimuth: {az}°, Zenith: {zen}°",
                                 "es": "Fecha: {date}<br>Azimut: {az}°, Cénit: {zen}°"},
    "sunpath.legend.hourly":    {"en": "Hourly solar position",
                                 "es": "Posición solar horaria"},
    "sunpath.axis.azimuth":     {"en": "Azimuth (degrees)", "es": "Azimutal (grados)"},
    "sunpath.axis.elevation":   {"en": "Solar elevation (degrees)",
                                 "es": "Elevación solar (grados)"},
    "sunpath.axis.zenith":      {"en": "0° (zenith)", "es": "0° (cenit)"},
    "sunpath.axis.horizon":     {"en": "90° (horizon)", "es": "90° (horizonte)"},
}

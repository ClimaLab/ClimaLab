# Changelog

Todos los cambios notables de ClimaLab se documentan en este archivo.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es/1.1.0/)
y el proyecto usa [Versionado Semántico](https://semver.org/lang/es/).

## [Unreleased]

## [1.1.0] — 2026-12-02

Versión que acompaña la revisión del artículo de SoftwareX.

### Added
- El README describe el etiquetado manual del panel Manage: varias
  variables a la vez, por rango de fechas o por los puntos encerrados
  con box select o lasso, y lo que guarda el evento de bitácora.
- Prueba de portabilidad en GitHub Actions (`.github/workflows/ci.yml`,
  antes desactivado): la suite de pruebas y el demo end-to-end
  (`scripts/build_demo_db.py`) corren en Linux, macOS y Windows con
  Python 3.10, 3.11, 3.12 y 3.13. Python 3.14 queda fuera porque
  `uv.lock` fija `llvmlite` 0.44.0, que no se instala en esa versión.
- `requirements.txt` exportado de `uv.lock` (`uv export --format
  requirements-txt --frozen --no-dev --no-hashes`), con las mismas
  versiones exactas, para instalar sin uv. Se regenera cada vez que
  cambia `uv.lock`.
- `docs/related-tools.md`: comparación de ClimaLab con otras
  herramientas abiertas (MeteoIO, titanlib, SaQC, GHOST, WeeWX y
  ContDataQC), con la versión considerada, el criterio de cada columna
  y la cita y el enlace que respaldan cada celda. Es la evidencia de la
  Tabla 2 del artículo; el README la enlaza.
- El año climatológico promedio informa su cobertura.
  `mean-year.parquet` guarda, por cada variable, la columna
  `<variable>_years`: el número de años de registro detrás de cada
  celda (años distintos con al menos una lectura usable). No se exige
  un mínimo de años, porque una estación puede empezar con uno solo.
  El Explorer (pestaña Statistics) y la herramienta fotovoltaica
  muestran el rango de años de las variables que usan y avisan que el
  año promedio es orientador (clave `common.note.mean_year_years`, en
  inglés y español). La nota aparece cuando el año promedio se
  regenera con esta versión, es decir, en la siguiente ingesta,
  etiquetado o borrado. Pruebas en `tests/test_mean_year.py`.
- Descarga del año climatológico promedio completo. La pestaña
  Statistics del Explorer tiene el botón «Download mean year
  (parquet)», que entrega `mean-year.parquet` tal como está en disco:
  el promedio de todas las variables y sus columnas `<variable>_years`.
  Así los años de registro de cada celda llegan al usuario, y no solo
  el rango que resume la nota. Sin año promedio, el botón avisa con
  `common.msg.no_mean_year`. Claves `explorer.btn.dl_mean_year` y
  `explorer.tooltip.dl_mean_year`, en inglés y español;
  `utils/mean_year.mean_year_bytes` lee el archivo. Pruebas en
  `tests/test_mean_year.py`.
- Etiquetado manual por selección en la gráfica (Admin, pestaña
  Manage). Con las herramientas box select o lasso de la vista previa
  se encierran los puntos y «Label» cambia solo esos; sin selección
  etiqueta todo el rango de fechas, como antes. La confirmación en dos
  pasos congela la lista exacta de puntos. El detalle del evento guarda
  `"selection": "points"` y `segments`: los tramos `[inicio, fin]` de
  lecturas consecutivas que se tocaron, para poder revisar o revertir
  el cambio. Las etiquetas ocultas en la leyenda no entran en la
  selección.
- Manage admite varias variables a la vez. El selector es múltiple, la
  vista previa dibuja una fila por variable con el tiempo compartido y
  la tabla de registros tiene una columna por variable. Etiquetar un
  rango aplica a todas las variables elegidas; una selección box/lasso
  aplica a los puntos encerrados de cada fila (las selecciones de filas
  distintas se suman). Agregar o quitar una variable conserva el rango
  de fechas.
- `utils/bitacora.relabel_ranges` y `relabel_point_sets` etiquetan
  varias variables con el mismo contrato de siempre (los `missing` no
  se tocan, `manual_override`, motivo obligatorio): un evento de
  bitácora por variable y todo en una sola transacción, así que se
  etiquetan todas o ninguna. `relabel_readings` y la nueva
  `relabel_points` son la forma de una sola variable. Pruebas en
  `tests/test_bitacora.py`.

### Changed
- La vista previa de Manage es ahora una gráfica Plotly interactiva
  (antes una imagen de matplotlib). La leyenda oculta o muestra cada
  etiqueta; el zoom es horizontal y se escribe en el rango de fechas
  (doble clic vuelve al registro completo); el eje vertical se ajusta
  a las etiquetas visibles. La gráfica y el desglose por etiqueta se
  actualizan después de etiquetar. Los eventos de la gráfica llegan al
  servidor por un puente propio (`_PREVIEW_EVENTS_JS` en
  `components/admin/curation.py`), porque shinywidgets pierde mensajes
  cuando plotly emite varios seguidos.
- La serie etiquetada del paso «2 · Review QC» del Admin dibuja las
  lecturas `valid` como puntos, igual que las demás etiquetas (antes
  una línea que unía todos los valores). Una línea une lecturas que no
  son consecutivas y dibuja valores que nadie midió. Los `valid` van al
  fondo y la leyenda conserva el conteo de cada etiqueta
  (`utils/plots.plot_qc_series`).
- `db_connection`, el único punto de conexión de las dos apps, ahora
  **espera** cuando el archivo de la base está en uso en vez de fallar
  al instante. DuckDB embebido admite un proceso que escribe o varios
  que leen: antes, una consulta del Explorer que coincidía con una
  ingesta mostraba «sin datos» y una escritura que coincidía con una
  lectura fallaba. La conexión se reintenta hasta `db_busy_timeout`
  segundos (10 por defecto, en `utils/config.py`); agotado ese tiempo
  el comportamiento es el anterior. Pruebas en `tests/test_db_busy.py`.
- `pyproject.toml` declara `requires-python = ">=3.10,<3.14"`: son las
  versiones de Python que `uv.lock` instala y que la prueba de
  portabilidad ejercita (con 3.14 no instala). `uv.lock` se regeneró
  con ese intervalo sin cambiar la versión de ningún paquete; solo
  salen los archivos de Python 3.14. `requirements.txt` queda igual.
- Los comentarios de `utils/config.py` dicen de dónde sale cada rango
  de aceptación y cada centinela: los marcados «site (ESOLMET)» los
  eligió el personal de esa estación, y los demás se siguen de la
  definición de la variable. Antes decían que estaban pendientes de
  confirmar. El corte de 85° de las envolventes mínimas tropicales
  queda señalado como valor del sitio: Nollas et al. (2023) dan la
  envolvente como válida hasta 90°. Solo cambian comentarios.
- El botón «Delete database» del Admin (paso 3) queda desactivado por
  defecto: `show_delete_database = False` en `utils/config.py`. El
  comentario de esa opción ya decía que en producción debe quedar en
  False, pero el valor publicado era True. Quien configura una
  instancia lo activa a mano mientras ajusta variables y control de
  calidad.

### Fixed
- En Windows, `db_connection` a veces no esperaba cuando el archivo de
  la base estaba en uso: la consulta devolvía «sin datos» o la escritura
  fallaba al instante. La espera reconocía el archivo ocupado por el
  texto «File is already open in», que DuckDB agrega solo cuando Windows
  le dice qué proceso tiene el archivo; cuando no se lo dice, el error
  trae únicamente «Cannot open file» y el mensaje del sistema. Ahora, en
  Windows, ese error sobre un archivo que existe también se reintenta
  hasta `db_busy_timeout` segundos. Lo detectó la prueba de portabilidad
  (falló una de doce combinaciones).
- `scripts/build_demo_db.py` terminaba con `UnicodeEncodeError` en
  Windows cuando su salida se redirigía a un archivo o a un pipe: el
  resumen final lleva «→» y Python lo codificaba en cp1252. La base ya
  estaba construida, pero el script salía con error. Ahora escribe su
  salida en UTF-8. Lo detectó la prueba de portabilidad.
- La nota de procedencia del año climatológico promedio
  (`common.note.mean_year`, en la pestaña Statistics y en la
  herramienta fotovoltaica) decía que promedia «todos los datos
  válidos». Ahora dice lo que hace el código: promedia los datos
  etiquetados «valid» o «suspect» (`config.USABLE_STATUSES`), igual que
  la documentación del Admin. Solo cambia el texto, en inglés y
  español.
- El mínimo difuso de Rayleigh (bit `tropical_minima` de `dhi`) se
  evalúa ahora con las condiciones del test publicado (Long y Shi
  2008): solo con GHI > 50 W/m² y DHI/GHI < 0.8, y con 1 W/m² de
  margen. Antes se comparaba la difusa con el límite en cualquier
  condición con cenit < 85°, y con cielo cubierto o poca luz
  etiquetaba como `suspect` difusas legítimas. Los tres valores están
  en `utils/config.py` (`rayleigh_min_ghi`,
  `rayleigh_max_diffuse_ratio`, `rayleigh_margin`) y entran en la foto
  de parámetros de la bitácora. En el archivo de ejemplo (870,518
  lecturas) las difusas etiquetadas por este test pasan de 716 a 111,
  y el total de `suspect` de 69,526 a 68,931 (`valid`: de 793,433 a
  794,028; `bad` y `missing` no cambian). Las etiquetas ya guardadas
  en una base no cambian: el ajuste aplica a las ingestas nuevas.

## [1.0.0] — 2026-09-04

Primera versión publicada en <https://github.com/climalab/climalab>
(envío a SoftwareX).

### Added
- Licencia MIT (`LICENSE`), declarada también en `pyproject.toml` y
  `CITATION.cff`.
- Variable propia del sitio `ghi_inc` (irradiancia global sobre plano
  inclinado, columna `I_glo_inc_Avg` del logger) con rango físico
  `(-4, None)`, el piso BSRN de las demás irradiancias. Las plantillas
  toleran variables nuevas y las pruebas derivan el número de variables
  de la config. README documenta cómo agregar una variable del sitio.

### Changed
- El repositorio se muda a <https://github.com/climalab/climalab>;
  README, CONTRIBUTING y CITATION apuntan a la nueva URL.
- Versión 1.0.0 en `pyproject.toml` y `CITATION.cff`.

### Removed
- El alias de despliegue `app_dataagg.py`: el Admin se ejecuta con
  `shiny run app_admin.py` (README, CONTRIBUTING y pruebas actualizados).

### Fixed
- Confort térmico: el título de las gráficas de grados-hora de
  disconfort y de UTCI se cortaba al ajustarse la figura al tamaño del
  contenedor (motor de layout `tight` persistente en lugar de
  `plt.tight_layout()`).
- Confort térmico: la gráfica de temperatura de confort emitía un
  `DeprecationWarning` por cada fecha al serializarse hacia el navegador
  (el eje de fechas se envía como texto ISO).
- Geometría solar: `FutureWarning` de pandas al construir el índice de
  fechas en `calcular_posicion_solar` (los rangos se concatenan de una
  sola vez).

## [0.9] — línea base

Plataforma funcional desplegada en el IER-UNAM para la estación ESOLMET:
Admin (ingesta con QC etiquetado no destructivo, curación, bitácora de
auditoría, cobertura) + Explorer (exploración, descargas y herramientas:
geometría solar, FV, viento, confort térmico).

[Unreleased]: https://github.com/climalab/climalab/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/climalab/climalab/releases/tag/v1.0.0

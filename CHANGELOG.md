# Changelog

Todos los cambios notables de ClimaLab se documentan en este archivo.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es/1.1.0/)
y el proyecto usa [Versionado Semántico](https://semver.org/lang/es/).

## [Unreleased]

### Added
- `requirements.txt` exportado de `uv.lock` (`uv export --format
  requirements-txt --frozen --no-dev --no-hashes`), con las mismas
  versiones exactas, para instalar sin uv. Se regenera cada vez que
  cambia `uv.lock`.

### Changed
- `db_connection`, el único punto de conexión de las dos apps, ahora
  **espera** cuando el archivo de la base está en uso en vez de fallar
  al instante. DuckDB embebido admite un proceso que escribe o varios
  que leen: antes, una consulta del Explorer que coincidía con una
  ingesta mostraba «sin datos» y una escritura que coincidía con una
  lectura fallaba. La conexión se reintenta hasta `db_busy_timeout`
  segundos (10 por defecto, en `utils/config.py`); agotado ese tiempo
  el comportamiento es el anterior. Pruebas en `tests/test_db_busy.py`.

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

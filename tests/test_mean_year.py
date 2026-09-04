"""Pruebas del acceso único al año promedio (utils/mean_year.py) — SW-7:
instalación fresca sin crashes."""

import pandas as pd

import utils.mean_year as mean_year
import utils.plots as plots


def test_build_mean_year_sirve_suspect_y_excluye_bad(tmp_path):
    # decisión del operador (2026-07-14): el año promedio se construye con
    # config.USABLE_STATUSES (valid + suspect) — excluir suspect sesgaría
    # a la baja el realce de nubes real
    import duckdb
    from utils.db_helpers import READINGS_DDL
    db = str(tmp_path / "t.db")
    con = duckdb.connect(db)
    con.execute(READINGS_DDL)
    con.execute("INSERT INTO readings (date, variable, value, status) VALUES "
                "('2024-03-15 12:00','tdb',25.0,'valid'),"
                "('2024-03-15 12:00','ghi',500.0,'suspect'),"
                "('2024-03-15 12:00','rh',150.0,'bad')")
    con.close()
    out = str(tmp_path / "my.parquet")
    mean_year.build_mean_year(db_path=db, out_path=out)
    my = pd.read_parquet(out)
    assert my["ghi"].max() == 500.0        # la suspect entra al promedio
    assert "rh" not in my.columns          # la bad no


def test_load_mean_year_none_si_no_existe(tmp_path, monkeypatch):
    monkeypatch.setattr(mean_year, "mean_year_name",
                        str(tmp_path / "no-existe.parquet"))
    assert mean_year.load_mean_year() is None
    assert mean_year.mean_year_mtime() is None


def test_load_mean_year_lee_ordena_y_recorta(tmp_path, monkeypatch):
    df = pd.DataFrame({"tdb": [2.0, 1.0], "ghi": [5.0, 4.0]},
                      index=pd.to_datetime(["2001-01-02", "2001-01-01"]))
    p = tmp_path / "mean-year.parquet"
    df.to_parquet(p)
    monkeypatch.setattr(mean_year, "mean_year_name", str(p))
    out = mean_year.load_mean_year(columns=["tdb"])
    assert list(out.columns) == ["tdb"]
    assert out.index.is_monotonic_increasing
    assert mean_year.mean_year_mtime() is not None


def test_statistics_sin_parquet_da_figura_mensaje(tmp_path, monkeypatch):
    # antes: FileNotFoundError en os.path.getmtime (H10)
    monkeypatch.setattr(mean_year, "mean_year_name",
                        str(tmp_path / "no-existe.parquet"))
    monkeypatch.setattr(plots, "_mean_year_daily", None)
    monkeypatch.setattr(plots, "_mean_year_fig", None)
    fig = plots.plot_mean_year_plotly()
    assert fig.layout.annotations           # figura-mensaje, no excepción


def test_explorer_rango_vacio_da_figura_mensaje(monkeypatch):
    # antes: TypeError ('<=' entre float y Timedelta) con la base vacía o
    # un rango dentro de un hueco (p. ej. 2005-2013 en producción)
    monkeypatch.setattr(plots, "query_valid", lambda **kw: pd.DataFrame())
    fig = plots.plot_explorer_matplotlib(("2025-01-01", "2025-01-07"))
    assert fig is not None                  # figura-mensaje, no excepción


def test_explorer_columnas_faltantes_da_figura_mensaje(monkeypatch):
    # rango con datos pero sin todas las variables (p. ej. solo tdb)
    idx = pd.date_range("2025-01-01", periods=24, freq="h")
    solo_tdb = pd.DataFrame({"tdb": range(24)}, index=idx)
    monkeypatch.setattr(plots, "query_valid", lambda **kw: solo_tdb)
    fig = plots.plot_explorer_matplotlib(("2025-01-01", "2025-01-02"))
    assert fig is not None

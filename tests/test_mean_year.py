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


def _construir(tmp_path, filas):
    """mean-year.parquet de una base con las lecturas `filas` (SQL VALUES)."""
    import duckdb
    from utils.db_helpers import READINGS_DDL
    db = str(tmp_path / "t.db")
    con = duckdb.connect(db)
    con.execute(READINGS_DDL)
    con.execute("INSERT INTO readings (date, variable, value, status) "
                "VALUES " + filas)
    con.close()
    out = str(tmp_path / "my.parquet")
    mean_year.build_mean_year(db_path=db, out_path=out)
    return out


# 15-mar 12:00: tdb en dos años y ghi en uno; 16-mar 12:00: solo tdb, un año
_DOS_ANIOS = ("('2023-03-15 12:00','tdb',20.0,'valid'),"
              "('2024-03-15 12:00','tdb',30.0,'valid'),"
              "('2024-03-15 12:00','ghi',500.0,'valid'),"
              "('2024-03-16 12:00','tdb',22.0,'valid')")


def test_build_mean_year_guarda_los_anios_por_celda(tmp_path, monkeypatch):
    # sin mínimo de años: el producto existe desde el primero e informa
    # cuántos hay detrás de cada celda, por variable
    out = _construir(tmp_path, _DOS_ANIOS)
    my = pd.read_parquet(out)
    c15 = my[my.index.day == 15].iloc[0]
    c16 = my[my.index.day == 16].iloc[0]
    assert c15["tdb"] == 25.0 and c15["tdb_years"] == 2
    assert c15["ghi"] == 500.0 and c15["ghi_years"] == 1
    assert c16["tdb"] == 22.0 and c16["tdb_years"] == 1
    assert pd.isna(c16["ghi"]) and c16["ghi_years"] == 0

    # la descarga del Explorer (pestaña Statistics) entrega ese archivo
    # tal como está en disco, así que lleva los años de cada celda
    import io
    monkeypatch.setattr(mean_year, "mean_year_name", out)
    contenido = mean_year.mean_year_bytes()
    with open(out, "rb") as f:
        assert contenido == f.read()
    descarga = pd.read_parquet(io.BytesIO(contenido))
    assert descarga.equals(my)
    assert {"tdb_years", "ghi_years"} <= set(descarga.columns)


def test_mean_year_cuenta_anios_no_lecturas(tmp_path):
    # dos lecturas del mismo minuto y año (resolución menor a un minuto)
    # son UN año de registro, aunque el promedio use las dos
    my = pd.read_parquet(_construir(
        tmp_path,
        "('2024-03-15 12:00:00','tdb',20.0,'valid'),"
        "('2024-03-15 12:00:30','tdb',30.0,'valid')"))
    assert len(my) == 1
    assert my["tdb"].iloc[0] == 25.0
    assert my["tdb_years"].iloc[0] == 1


def test_nota_reporta_el_rango_de_anios(tmp_path, monkeypatch):
    from utils import config
    monkeypatch.setattr(mean_year, "mean_year_name",
                        _construir(tmp_path, _DOS_ANIOS))
    assert mean_year.mean_year_years(["tdb"]) == (1, 2)
    assert mean_year.mean_year_years(["tdb", "ghi"]) == (0, 2)
    # una variable que el parquet no trae se ignora; si no hay ninguna, None
    assert mean_year.mean_year_years(["tdb", "dni"]) == (1, 2)
    assert mean_year.mean_year_years(["dni"]) is None
    assert mean_year.mean_year_years_note(["dni"]) is None

    monkeypatch.setattr(config, "language", "en")
    assert mean_year.mean_year_years_note(["tdb"]).endswith(": 1–2.")
    assert "indicative" in mean_year.mean_year_years_note(["tdb"])
    monkeypatch.setattr(config, "language", "es")
    assert mean_year.mean_year_years_note(["tdb"]).endswith(": 1–2.")
    assert "orientador" in mean_year.mean_year_years_note(["tdb"])


def test_nota_con_un_solo_valor_no_escribe_rango(tmp_path, monkeypatch):
    from utils import config
    monkeypatch.setattr(config, "language", "en")
    monkeypatch.setattr(mean_year, "mean_year_name", _construir(
        tmp_path, "('2024-03-15 12:00','tdb',20.0,'valid')"))
    assert mean_year.mean_year_years(["tdb"]) == (1, 1)
    assert mean_year.mean_year_years_note(["tdb"]).endswith(": 1.")


def test_anios_none_con_parquet_anterior_o_ausente(tmp_path, monkeypatch):
    # un parquet de la versión anterior no trae <variable>_years: los
    # lectores del promedio siguen funcionando y la nota no se muestra
    df = pd.DataFrame({"tdb": [1.0], "ghi": [4.0]},
                      index=pd.to_datetime(["2001-01-01"]))
    p = tmp_path / "mean-year.parquet"
    df.to_parquet(p)
    monkeypatch.setattr(mean_year, "mean_year_name", str(p))
    assert mean_year.load_mean_year(columns=["tdb", "ghi"]) is not None
    assert mean_year.mean_year_years(["tdb", "ghi"]) is None
    assert mean_year.mean_year_years_note(["tdb", "ghi"]) is None

    monkeypatch.setattr(mean_year, "mean_year_name",
                        str(tmp_path / "no-existe.parquet"))
    assert mean_year.mean_year_years(["tdb", "ghi"]) is None


def test_load_mean_year_none_si_no_existe(tmp_path, monkeypatch):
    monkeypatch.setattr(mean_year, "mean_year_name",
                        str(tmp_path / "no-existe.parquet"))
    assert mean_year.load_mean_year() is None
    assert mean_year.mean_year_mtime() is None
    # sin parquet no hay qué descargar: el Explorer muestra
    # common.msg.no_mean_year
    assert mean_year.mean_year_bytes() is None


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

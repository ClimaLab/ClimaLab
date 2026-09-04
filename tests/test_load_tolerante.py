"""Pruebas de la carga tolerante — línea B del PLAN.md."""

import pandas as pd
import pytest

from utils.config import variables
from utils.data_importing import load_csv, load_parquet

CSV_FIXTURE = "data/Esolmet_CR6_IP_TableWEB_10min.csv"
# columnas canónicas (sin timestamp): los conteos siguen a la config
N_CANON = len([v for v in variables.values() if v != "timestamp"])


def toa5(cols, rows):
    """Arma un CSV con estructura TOA5 mínima (4 filas de encabezado)."""
    header = [
        ",".join(f'"{x}"' for x in ["TOA5", "t", "CR6", "0", "std", "cpu", "0", "tbl"]),
        ",".join(f'"{c}"' for c in cols),
        ",".join('""' for _ in cols),
        ",".join('""' for _ in cols),
    ]
    data = [",".join([f'"{r[0]}"'] + [str(v) for v in r[1:]]) for r in rows]
    return "\n".join(header + data) + "\n"


def test_csv_columna_faltante_carga_y_reporta(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text(toa5(["TIMESTAMP", "I_glo_Avg"],
                      [("2025-01-01 10:00:00", 100.0)]))
    df, rep = load_csv(p)
    assert "ghi" in df.columns and "dni" not in df.columns
    assert "I_dir_Avg" in rep["missing"]


def test_csv_columna_extra_se_ignora(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text(toa5(["TIMESTAMP", "I_glo_Avg", "DESCONOCIDA"],
                      [("2025-01-01 10:00:00", 100.0, 9.9)]))
    df, rep = load_csv(p)
    assert rep["ignored"] == ["DESCONOCIDA"]
    assert list(df.columns) == ["ghi"]


def test_csv_valor_corrupto_a_nan(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text(toa5(["TIMESTAMP", "I_glo_Avg"],
                      [("2025-01-01 10:00:00", '"texto"'),
                       ("2025-01-01 10:10:00", 100.0)]))
    df, rep = load_csv(p)
    assert rep["coerced"] == {"ghi": 1}
    assert df["ghi"].isna().sum() == 1        # el corrupto es hueco, no error


def test_csv_sin_timestamp_rechaza(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text(toa5(["I_glo_Avg"], [(100.0,)]))
    with pytest.raises(ValueError, match="TIMESTAMP"):
        load_csv(p)


def test_csv_dedup_solo_por_timestamp(tmp_path):
    # regresión del bug de drop_duplicates: timestamps distintos con valores
    # idénticos NO deben perderse; timestamps repetidos sí se deduplican
    p = tmp_path / "f.csv"
    p.write_text(toa5(["TIMESTAMP", "I_glo_Avg"],
                      [("2025-01-01 10:00:00", 100.0),
                       ("2025-01-01 10:10:00", 100.0),     # mismo valor, otra hora
                       ("2025-01-01 10:10:00", 100.0)]))   # timestamp repetido
    df, rep = load_csv(p)
    assert len(df) == 2
    assert rep["dropped_duplicates"] == 1


def test_parquet_menos_y_mas_columnas(tmp_path):
    idx = pd.DatetimeIndex(pd.to_datetime(["2025-01-01 10:00", "2025-01-01 10:10"]),
                           name="timestamp")
    pd.DataFrame({"ghi": [100.0, 200.0], "tdb": [20, 21], "extra": [1.0, 2.0],
                  "ws": ["a", "b"]}, index=idx).to_parquet(tmp_path / "f.parquet")
    df, rep = load_parquet(tmp_path / "f.parquet")
    assert list(df.columns) == ["ghi", "tdb"]         # solo canónicas numéricas
    assert df["tdb"].dtype == "float64"               # int aceptado y casteado
    assert rep["ignored"] == ["extra"]
    assert rep["wrong_dtype"] == ["ws"]
    assert len(rep["missing"]) == N_CANON - 3          # llegaron ghi, tdb y ws (tipo incorrecto)


def test_parquet_sin_indice_datetime_rechaza(tmp_path):
    pd.DataFrame({"timestamp": ["2025-01-01"], "ghi": [100.0]}).to_parquet(
        tmp_path / "f.parquet", index=False)
    # "datetime" aparece en el mensaje en ambos idiomas (i18n)
    with pytest.raises(ValueError, match="datetime"):
        load_parquet(tmp_path / "f.parquet")


# ── F2.2 (BUGS-from-CODEX): normalización temporal en la frontera ────

def test_parquet_tz_aware_rechaza(tmp_path):
    # el contrato es hora LOCAL naive: soltar el tz sin convertir
    # desplazaría todos los datos en silencio (decisión del operador: b)
    idx = pd.date_range("2025-01-01", periods=3, freq="10min", tz="UTC")
    pd.DataFrame({"ghi": [100.0, 200.0, 300.0]}, index=idx).to_parquet(
        tmp_path / "f.parquet")
    with pytest.raises(ValueError, match="tz|zona"):
        load_parquet(tmp_path / "f.parquet")


def test_pre_min_year_se_descarta_y_se_reporta(tmp_path):
    # PLAN-CONFIG punto 8: la guarda anti-basura (relojes de logger
    # des-configurados estampan 1934/1990) descarta PERO reporta — era
    # el único descarte mudo del flujo
    idx = pd.DatetimeIndex(["1990-01-01 00:00",
                            "2025-01-01 12:00",
                            "2025-01-01 12:10"])
    pd.DataFrame({"ghi": [1.0, 2.0, 3.0]}, index=idx).to_parquet(
        tmp_path / "f.parquet")
    df, rep = load_parquet(tmp_path / "f.parquet")
    assert rep["dropped_pre_min_year"] == 1
    assert len(df) == 2
    assert df.index.min().year >= 2001


def test_submini_se_trunca_en_la_frontera_y_el_dedup_lo_ve(tmp_path):
    # dos muestras del mismo minuto: el floor('min') de la frontera las
    # colisiona AHÍ y el dedup las cuenta (visible en la tabla de
    # llegada) — antes sobrevivían hasta el INSERT y se tragaban
    idx = pd.DatetimeIndex(["2025-01-01 12:00:05",
                            "2025-01-01 12:00:45",
                            "2025-01-01 12:10:00"])
    pd.DataFrame({"ghi": [1.0, 2.0, 3.0]}, index=idx).to_parquet(
        tmp_path / "f.parquet")
    df, rep = load_parquet(tmp_path / "f.parquet")
    assert rep["dropped_duplicates"] == 1
    assert list(df.index) == [pd.Timestamp("2025-01-01 12:00"),
                              pd.Timestamp("2025-01-01 12:10")]
    assert df["ghi"].iloc[0] == 1.0     # primera gana (política existente)
    assert df.index.second.max() == 0   # todo en la rejilla de minuto


def test_integracion_csv_real_reporte():
    df, rep = load_csv(CSV_FIXTURE)
    assert df.shape == (79138, N_CANON)               # filas idénticas a antes del refactor
    assert set(rep["ignored"]) == {"RECORD", "I_UVA_Avg"}   # extras del logger sin mapeo
    assert rep["missing"] == []

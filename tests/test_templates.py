"""Pruebas de las plantillas de datos — línea B del PLAN.md."""

import pandas as pd

from utils.config import variables
from utils.data_importing import load_csv, load_parquet
from utils.templates import template_csv, template_parquet

# columnas canónicas (sin timestamp): las plantillas siguen a la config
N_CANON = len([v for v in variables.values() if v != "timestamp"])


def test_round_trip_csv(tmp_path):
    path = tmp_path / "plantilla.csv"
    path.write_text(template_csv())
    df, rep = load_csv(path)
    assert df.shape == (3, N_CANON)
    assert rep["missing"] == [] and rep["ignored"] == [] and rep["coerced"] == {}
    assert (df.dtypes == "float64").all()


def test_round_trip_parquet(tmp_path):
    path = tmp_path / "plantilla.parquet"
    path.write_bytes(template_parquet())
    df, rep = load_parquet(path)
    assert df.shape == (3, N_CANON)
    assert rep["missing"] == [] and rep["wrong_dtype"] == []
    assert df.index.name == "timestamp"


def test_plantilla_csv_derivada_de_config():
    # la fila 2 del TOA5 debe traer exactamente los nombres crudos de config
    encabezados = template_csv().splitlines()[1]
    esperados = ",".join(f'"{c}"' for c in variables.keys())
    assert encabezados == esperados

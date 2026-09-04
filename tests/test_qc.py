"""Pruebas del control de calidad (apply_qc) — SW-2 / ETIQUETADO.md.

Dos capas:

1. **Mecanismo** (secciones 1-6): prueban el motor con reglas sintéticas
   inyectadas — no dependen de los valores del sitio en config.py, así la
   config puede evolucionar (D1/D2) sin romperlas.
2. **Consistencia con la config del sitio** (sección 8): los casos se
   derivan de config.physical_ranges / config.sentinels vigentes — se
   actualizan solos cuando el equipo publique los valores con cita
   bibliográfica.

El etiquetado es de dos niveles (ETIQUETADO.md): veredicto en ``status``
(valid/suspect/bad/missing) y causa en la máscara ``qc_flags``
(config.QC_TESTS).
"""

import numpy as np
import pandas as pd
import pytest

from utils import config
from utils.config import QC_TESTS
from utils.data_importing import load_csv
from utils.qc import apply_qc


# Sitio: lat 18.85, lon -99.23, GMT-6 → sol arriba a mediodía, abajo a medianoche
NOON = pd.Timestamp("2024-03-15 12:00")
MIDNIGHT = pd.Timestamp("2024-03-15 00:00")

CSV_FIXTURE = "data/Esolmet_CR6_IP_TableWEB_10min.csv"


def make_df(times, **cols):
    """DataFrame ancho indexado por timestamp, como lo entrega load_csv."""
    return pd.DataFrame(cols, index=pd.DatetimeIndex(times))


def _row(long_df, variable, when):
    row = long_df[(long_df.variable == variable) & (long_df.date == when)]
    assert len(row) == 1
    return row.iloc[0]


def get_status(long_df, variable, when):
    return _row(long_df, variable, when).status


def get_bits(long_df, variable, when):
    """Nombres de los tests encendidos en qc_flags."""
    fl = int(_row(long_df, variable, when).qc_flags)
    return {n for n, b in QC_TESTS.items() if fl & b}


# ── 1. Centinelas (mecanismo, reglas inyectadas) ─────────────────────

def test_sentinel_global_es_bad_en_cualquier_variable():
    df = make_df([NOON], tdb=[9999.0], ws=[-9999.0])
    long_df = apply_qc(df, sentinels={"*": [9999, -9999]}, physical_ranges={})
    assert get_status(long_df, "tdb", NOON) == "bad"
    assert get_bits(long_df, "tdb", NOON) == {"sentinel"}
    assert get_status(long_df, "ws", NOON) == "bad"
    assert get_bits(long_df, "ws", NOON) == {"sentinel"}


def test_sentinel_por_variable_no_contamina_a_las_demas():
    df = make_df([NOON], p_atm=[500.0], ghi=[500.0])
    long_df = apply_qc(df, sentinels={"p_atm": [500]}, physical_ranges={},
                       radiation_profile="off")
    assert get_status(long_df, "p_atm", NOON) == "bad"
    assert get_status(long_df, "ghi", NOON) == "valid"  # 500 W/m² de día es normal


def test_sentinel_con_tolerancia_de_calibracion():
    # el logger calibra el valor de falla: el 500 nominal de p_atm llega
    # como ~499.945 (caso real de la base) — debe disparar igual
    df = make_df([NOON], p_atm=[499.945])
    long_df = apply_qc(df, sentinels={"p_atm": [500]}, sentinel_tolerance=1.0,
                       physical_ranges={})
    assert get_status(long_df, "p_atm", NOON) == "bad"
    assert get_bits(long_df, "p_atm", NOON) == {"sentinel"}


def test_sentinel_tolerancia_cero_exige_igualdad_exacta():
    df = make_df([NOON, NOON + pd.Timedelta("10min")], p_atm=[499.945, 500.0])
    long_df = apply_qc(df, sentinels={"p_atm": [500]}, sentinel_tolerance=0.0,
                       physical_ranges={})
    assert get_status(long_df, "p_atm", NOON) == "valid"
    assert get_status(long_df, "p_atm", NOON + pd.Timedelta("10min")) == "bad"


# ── 2. Rangos físicos (mecanismo) ────────────────────────────────────

RANGO_TDB = {"tdb": (-10.0, 50.0)}   # rango sintético, NO el del sitio


def test_fuera_de_rango_es_bad():
    df = make_df([NOON, NOON + pd.Timedelta("10min")], tdb=[80.0, -20.0])
    long_df = apply_qc(df, physical_ranges=RANGO_TDB, sentinels={})
    assert get_status(long_df, "tdb", NOON) == "bad"
    assert get_bits(long_df, "tdb", NOON) == {"range_physical"}
    assert get_status(long_df, "tdb", NOON + pd.Timedelta("10min")) == "bad"


def test_limite_del_rango_es_inclusivo():
    df = make_df([NOON, NOON + pd.Timedelta("10min")], tdb=[50.0, -10.0])
    long_df = apply_qc(df, physical_ranges=RANGO_TDB, sentinels={})
    assert get_status(long_df, "tdb", NOON) == "valid"
    assert get_status(long_df, "tdb", NOON + pd.Timedelta("10min")) == "valid"


def test_extremo_none_no_etiqueta():
    # None = "el operador no definió ese extremo": el QC no etiqueta por
    # ese lado, sin importar qué tan grande sea el valor
    df = make_df([NOON], tdb=[80.0], ws=[-3.0])
    long_df = apply_qc(df,
                       physical_ranges={"tdb": (None, None), "ws": (0, None)},
                       sentinels={})
    assert get_status(long_df, "tdb", NOON) == "valid"        # sin rango
    assert get_status(long_df, "ws", NOON) == "bad"           # min sí definido


def test_extremo_abierto_por_arriba_no_etiqueta():
    df = make_df([NOON], ws=[1e6])
    long_df = apply_qc(df, physical_ranges={"ws": (0, None)}, sentinels={})
    assert get_status(long_df, "ws", NOON) == "valid"


def test_variable_sin_entrada_en_ranges_no_etiqueta():
    df = make_df([NOON], tdb=[1e9])
    long_df = apply_qc(df, physical_ranges={}, sentinels={})
    assert get_status(long_df, "tdb", NOON) == "valid"


# ── 3. Guarda y acumulación del pipeline (mecanismo) ─────────────────

def test_centinela_gana_a_rango_y_no_acumula_bits():
    # 9999 también está fuera del rango sintético, pero la GUARDA del
    # pipeline (paso 1 → 2) dicta: es un código de falla, no una medición
    # mala — bit sentinel solamente
    df = make_df([NOON], tdb=[9999.0])
    long_df = apply_qc(df, physical_ranges=RANGO_TDB, sentinels={"*": [9999]})
    assert get_status(long_df, "tdb", NOON) == "bad"
    assert get_bits(long_df, "tdb", NOON) == {"sentinel"}


def test_deterministas_del_mismo_paso_acumulan_bits():
    # 3000 W/m² DE NOCHE viola la regla nocturna Y el techo QCRad
    # físicamente posible: los deterministas del paso 2 comparten guarda
    # y suman sus bits. (El rango plano de irradiancia ya no existe —
    # PLAN-CONFIG punto 5: el techo lo pone QCRad.)
    df = make_df([MIDNIGHT], ghi=[3000.0])
    long_df = apply_qc(df, radiation_profile="qcrad_default")
    assert get_status(long_df, "ghi", MIDNIGHT) == "bad"
    assert get_bits(long_df, "ghi", MIDNIGHT) == {"night_irradiance",
                                                  "bsrn_physical"}


def test_bad_no_recibe_bits_blandos():
    # la guarda del paso 2 → 3: un dato ya bad no se evalúa en las blandas
    df = make_df([NOON], ghi=[3000.0])
    long_df = apply_qc(df, radiation_profile="qcrad_default")
    bits = get_bits(long_df, "ghi", NOON)
    assert not bits & {"bsrn_extreme", "qcrad_closure", "qcrad_diffuse",
                       "clearsky_ceiling", "tropical_minima"}


# ── 4. Regla nocturna de irradiancia (mecanismo) ─────────────────────

REGLAS_IRR = dict(physical_ranges={"ghi": (-4.0, 1361.0)}, sentinels={},
                  night_irradiance_max=5.0, radiation_profile="off")


def test_noche_offset_pequeno_es_valid():
    df = make_df([MIDNIGHT], ghi=[-3.0])
    assert get_status(apply_qc(df, **REGLAS_IRR), "ghi", MIDNIGHT) == "valid"


def test_noche_positivo_sobre_umbral_es_bad():
    df = make_df([MIDNIGHT], ghi=[50.0])
    long_df = apply_qc(df, **REGLAS_IRR)
    assert get_status(long_df, "ghi", MIDNIGHT) == "bad"
    assert get_bits(long_df, "ghi", MIDNIGHT) == {"night_irradiance"}


def test_dia_valores_normales_y_excesivos():
    df = make_df([NOON, NOON + pd.Timedelta("10min")], ghi=[800.0, 1500.0])
    long_df = apply_qc(df, **REGLAS_IRR)
    assert get_status(long_df, "ghi", NOON) == "valid"
    assert get_status(long_df, "ghi", NOON + pd.Timedelta("10min")) == "bad"


def test_negativo_bajo_el_minimo_es_bad_a_cualquier_hora():
    df = make_df([NOON, MIDNIGHT], ghi=[-20.0, -20.0])
    long_df = apply_qc(df, **REGLAS_IRR)
    assert get_status(long_df, "ghi", NOON) == "bad"
    assert get_status(long_df, "ghi", MIDNIGHT) == "bad"


# ── 5. Missing y no destrucción ──────────────────────────────────────

def test_nan_es_missing_y_valid_nunca_nan():
    df = make_df([NOON, MIDNIGHT], ghi=[9999.0, np.nan], tdb=[25.0, 26.0])
    long_df = apply_qc(df)
    # filas = timestamps × variables presentes
    assert len(long_df) == 2 * 2
    # el 9999 sigue ahí, etiquetado pero intacto
    assert _row(long_df, "ghi", NOON).value == 9999.0
    # el NaN (hueco del logger) es missing con su bit — nunca valid
    fila = _row(long_df, "ghi", MIDNIGHT)
    assert pd.isna(fila.value)
    assert fila.status == "missing"
    assert get_bits(long_df, "ghi", MIDNIGHT) == {"missing_gap"}
    # restricción del diseño: valid jamás devuelve NaN
    assert not long_df[long_df.status == "valid"].value.isna().any()


def test_missing_es_solo_del_logger_no_de_la_noche():
    # medición nocturna presente (0.0): valid, no missing
    df = make_df([MIDNIGHT], ghi=[0.0])
    long_df = apply_qc(df, **REGLAS_IRR)
    assert get_status(long_df, "ghi", MIDNIGHT) == "valid"


def test_todo_status_emitido_esta_en_el_enum():
    df = make_df([NOON, MIDNIGHT],
                 ghi=[3000.0, np.nan], tdb=[9999.0, 25.0], rh=[150.0, 50.0])
    long_df = apply_qc(df)
    assert set(long_df.status) <= set(config.STATUS_VALUES)
    assert long_df.qc_flags.dtype == np.uint16


# ── 6. Sin fuga de columnas auxiliares / entradas vacías ─────────────

def test_columnas_no_canonicas_quedan_fuera():
    df = make_df([NOON], ghi=[800.0], solar_altitude=[45.0], extra=[1.0])
    long_df = apply_qc(df)
    assert set(long_df.variable.unique()) == {"ghi"}


ESQUEMA_LARGO = ["date", "variable", "value", "status", "qc_flags"]


def test_sin_canonicas_devuelve_largo_vacio_bien_formado():
    # F1.4 (BUGS-from-CODEX): antes tronaba con pd.concat([])
    df = make_df([NOON], solo_auxiliar=[1.0])
    long_df = apply_qc(df)
    assert long_df.empty
    assert list(long_df.columns) == ESQUEMA_LARGO
    assert long_df.qc_flags.dtype == np.uint16


def test_sin_filas_devuelve_largo_vacio_bien_formado():
    df = pd.DataFrame({"ghi": pd.Series(dtype=float)},
                      index=pd.DatetimeIndex([]))
    long_df = apply_qc(df)
    assert long_df.empty
    assert list(long_df.columns) == ESQUEMA_LARGO


def test_csv_solo_timestamp_no_truena(tmp_path):
    # el reproductor exacto de Codex (ING-02): un TOA5 con únicamente la
    # columna TIMESTAMP supera la carga tolerante y llega a apply_qc
    csv = tmp_path / "solo_ts.csv"
    csv.write_text(
        '"TOA5","meta"\n'
        '"TIMESTAMP"\n'
        '"TS"\n'
        '""\n'
        '"2024-03-15 12:00:00"\n'
        '"2024-03-15 12:10:00"\n'
    )
    df, rep = load_csv(str(csv))
    assert rep["mapped"] == {}          # 0 canónicas: la llegada lo dirá en rojo
    long_df = apply_qc(df)              # antes: ValueError No objects to concatenate
    assert long_df.empty
    assert list(long_df.columns) == ESQUEMA_LARGO


# ── 7. Integración con datos reales ──────────────────────────────────

def test_integracion_csv_real():
    df, _ = load_csv(CSV_FIXTURE)
    long_df = apply_qc(df)

    # solo variables canónicas (el CSV trae RECORD, I_UVA_Avg extra; los
    # nombres crudos del logger nunca llegan al formato largo)
    assert "I_UVA_Avg" not in set(long_df.variable)
    assert "I_glo_inc_Avg" not in set(long_df.variable)
    assert "solar_altitude" not in set(long_df.variable)

    # sin destrucción: filas = timestamps × variables canónicas
    canonicas = [v for v in config.variables.values() if v != "timestamp"]
    assert len(long_df) == len(df) * len(canonicas)

    # PLAN-CONFIG punto 5: el techo de irradiancia es QCRad (por cenit),
    # ya no un plano en 1361 — la franja 1361–techo puede ser suspect
    # legítimo (realce de nubes). Por ENCIMA de todo techo QCRad posible
    # (~2,160 a μ0=1) el veredicto sigue siendo bad, vía bsrn_physical o
    # night_irradiance (se excluyen los centinelas 9999, que llevan solo
    # su propio bit)
    extremos = long_df[(long_df.value > 2200) & (long_df.value < 9000)
                       & long_df.variable.isin(["dni", "ghi", "dhi"])]
    assert len(extremos) > 0  # el archivo los tiene (ej. dhi=5719)
    assert (extremos.status == "bad").all()
    assert all(extremos.qc_flags
               & (QC_TESTS["bsrn_physical"] | QC_TESTS["night_irradiance"]))

    # determinismo: dos corridas → mismos conteos
    counts_1 = long_df.status.value_counts().to_dict()
    counts_2 = apply_qc(df).status.value_counts().to_dict()
    assert counts_1 == counts_2


# ── 8. Consistencia con la config del sitio (capa config-driven) ─────
#
# Estos tests derivan sus casos de config.py: cuando el equipo actualice
# los rangos/centinelas con valores de la literatura (D1/D2), se
# actualizan solos. No fijan los valores del sitio — verifican que la
# instancia aplica exactamente lo que su config declara.

EPS = 0.01


def _cerca_de_sentinela(variable, valor):
    sent = config.sentinels.get("*", []) + config.sentinels.get(variable, [])
    return any(abs(valor - s) <= config.sentinel_tolerance for s in sent)


def _sitio(variable, valor):
    # NOON: de día la regla nocturna de irradiancia no interfiere.
    # radiation_profile="off": esta sección verifica la capa de
    # rangos/centinelas; la capa QCRad tiene sus propios tests
    # config-driven en test_qc_radiation.py
    df = make_df([NOON], **{variable: [float(valor)]})
    lq = apply_qc(df, radiation_profile="off")
    return get_status(lq, variable, NOON), get_bits(lq, variable, NOON)


@pytest.mark.parametrize("variable", sorted(config.physical_ranges))
def test_config_rangos_del_sitio_se_aplican(variable):
    vmin, vmax = config.physical_ranges[variable]
    if vmin is None and vmax is None:
        pytest.skip(f"{variable}: sin extremos definidos en config")
    casos = []
    if vmin is not None:
        casos += [(vmin - EPS, "bad"), (vmin, "valid")]
    if vmax is not None:
        casos += [(vmax + EPS, "bad"), (vmax, "valid")]
    for valor, esperado in casos:
        status, bits = _sitio(variable, valor)
        assert status == esperado, (variable, valor)
        if esperado == "bad":
            # la causa correcta: centinela si está cerca de uno, rango si no
            bit = ("sentinel" if _cerca_de_sentinela(variable, valor)
                   else "range_physical")
            assert bits == {bit}, (variable, valor, bits)


@pytest.mark.parametrize("clave", sorted(config.sentinels))
def test_config_centinelas_del_sitio_se_aplican(clave):
    variable = "tdb" if clave == "*" else clave   # '*' → cualquier variable
    for s in config.sentinels[clave]:
        for valor in (s, s + config.sentinel_tolerance):
            status, bits = _sitio(variable, valor)
            assert status == "bad"
            assert "sentinel" in bits


def test_config_sanidad():
    canonicas = [v for v in config.variables.values() if v != "timestamp"]
    for var in canonicas:
        assert var in config.physical_ranges, f"{var}: sin entrada en physical_ranges"
    for var, (vmin, vmax) in config.physical_ranges.items():
        if vmin is not None and vmax is not None:
            assert vmin < vmax, f"{var}: min >= max"
    assert config.sentinel_tolerance >= 0
    assert config.night_irradiance_max > 0
    # centinela por-variable dentro del rango físico = indistinguible de
    # una medición real → error de config
    for var, vals in config.sentinels.items():
        if var == "*" or var not in config.physical_ranges:
            continue
        vmin, vmax = config.physical_ranges[var]
        if vmin is not None and vmax is not None:
            for s in vals:
                assert not (vmin - config.sentinel_tolerance <= s <= vmax + config.sentinel_tolerance), \
                    f"{var}: centinela {s} dentro del rango físico"


def test_config_garantia_dos_pruebas_por_variable():
    # ETIQUETADO.md §2: not_evaluated (QARTOD 2) se omite porque toda
    # variable canónica tiene ≥2 pruebas aplicables — rango físico
    # (entrada obligatoria, test_config_sanidad) + centinelas globales
    assert len(config.sentinels.get("*", [])) >= 1
    canonicas = [v for v in config.variables.values() if v != "timestamp"]
    for var in canonicas:
        assert var in config.physical_ranges


def test_config_vocabulario_sano():
    assert config.STATUS_VALUES == ["valid", "suspect", "bad", "missing"]
    assert set(config.STATUS_COLORS) == set(config.STATUS_VALUES)
    assert set(config.USABLE_STATUSES) <= set(config.STATUS_VALUES)
    assert set(config.MANUAL_STATUSES) <= set(config.STATUS_VALUES)
    assert "missing" not in config.MANUAL_STATUSES
    bits = list(config.QC_TESTS.values())
    assert len(bits) == len(set(bits))                # únicos
    assert all(b & (b - 1) == 0 for b in bits)        # potencias de 2
    assert max(bits) < 2**16                          # caben en UINT16

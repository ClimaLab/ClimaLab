"""Pruebas del QC de radiación (QCRad/BSRN vía pvanalytics) — máscaras
por test (ETIQUETADO.md §3–4).

Mismo esquema de dos capas que test_qc.py:

1. **Mecanismo** (secciones 1-5): perfil sintético inyectado — no
   dependen de la config del sitio.
2. **Integración y config** (secciones 6-7): veredicto + bits dentro de
   apply_qc y sanidad de los perfiles declarados en config.py.
"""

import numpy as np
import pandas as pd

from utils import config
from utils.config import QC_TESTS
from utils.qc import apply_qc
from utils.qc_radiation import (
    _rayleigh_dhi_min,
    radiation_hard_masks,
    radiation_soft_masks,
)
from utils.solar_geometry import clearsky_ghi, solar_position

NOON = pd.Timestamp("2024-03-15 12:00")
MIDNIGHT = pd.Timestamp("2024-03-15 00:00")

PERFIL = {   # = qcrad_default, inyectado: el mecanismo no depende de config
    "limits_hard": "physical",
    "limits_soft": "extreme",
    "consistency": None,
    "csi_max": 1.1,
}
# techo de csi imposible de disparar: aísla tests de otras pruebas
PERFIL_SIN_CSI = dict(PERFIL, csi_max=99.0)
PERFIL_MINIMA = dict(PERFIL_SIN_CSI, minima=True)


def make_df(times, **cols):
    return pd.DataFrame(cols, index=pd.DatetimeIndex(times))


def _dispara(tests, test, col):
    return tests.get(test, {}).get(col, np.zeros(1, bool)).tolist()


# ── 1. Límites QCRad (mecanismo) ─────────────────────────────────────

def test_fisicamente_imposible_es_bsrn_physical():
    # 3000 W/m² supera el techo físico Sa·1.5·μ0^1.2+100 (~2000 a mediodía)
    df = make_df([NOON], ghi=[3000.0])
    hard = radiation_hard_masks(df, profile=PERFIL)
    assert _dispara(hard, "bsrn_physical", "ghi") == [True]


def test_raro_pero_posible_es_bsrn_extreme_no_physical():
    # 1700 está entre el techo extremo (~1570) y el físico (~2000)
    df = make_df([NOON], ghi=[1700.0])
    hard = radiation_hard_masks(df, profile=PERFIL)
    soft = radiation_soft_masks(df, profile=PERFIL_SIN_CSI)
    assert _dispara(hard, "bsrn_physical", "ghi") == [False]
    assert _dispara(soft, "bsrn_extreme", "ghi") == [True]


def test_valor_normal_no_dispara_nada():
    df = make_df([NOON], ghi=[800.0], dhi=[100.0], dni=[750.0])
    hard = radiation_hard_masks(df, profile=PERFIL)
    soft = radiation_soft_masks(df, profile=PERFIL)
    for tests in (hard, soft):
        for per_col in tests.values():
            assert not any(m.any() for m in per_col.values())


def test_offset_nocturno_bajo_el_extremo_es_extreme():
    # QCRad: lb físico -4, lb extremo -2 → -3 es raro pero no imposible
    df = make_df([MIDNIGHT], ghi=[-3.0])
    hard = radiation_hard_masks(df, profile=PERFIL)
    soft = radiation_soft_masks(df, profile=PERFIL_SIN_CSI)
    assert _dispara(hard, "bsrn_physical", "ghi") == [False]
    assert _dispara(soft, "bsrn_extreme", "ghi") == [True]


def test_nan_nunca_dispara():
    df = make_df([NOON], ghi=[np.nan], dhi=[np.nan], dni=[np.nan])
    hard = radiation_hard_masks(df, profile=PERFIL)
    soft = radiation_soft_masks(df, profile=PERFIL)
    for tests in (hard, soft):
        for per_col in tests.values():
            assert not any(m.any() for m in per_col.values())


# ── 2. Cierre de 3 componentes y razón difusa (mecanismo) ────────────

def test_cierre_inconsistente_marca_las_tres():
    # ghi=400 vs dni·cosSZA+dhi≈940: cociente ~0.43, fuera de [0.92,1.08];
    # el test es no-definitivo → las tres componentes quedan marcadas
    df = make_df([NOON], ghi=[400.0], dhi=[100.0], dni=[900.0])
    soft = radiation_soft_masks(df, profile=PERFIL_SIN_CSI)
    for c in ("ghi", "dhi", "dni"):
        assert _dispara(soft, "qcrad_closure", c) == [True]


def test_razon_difusa_marca_ghi_y_dhi_no_dni():
    # dni=0 → cierre = ghi/dhi = 0.93 ∈ [0.92,1.08] pasa;
    # razón difusa dhi/ghi = 1.075 > 1.05 falla → ghi y dhi, dni limpio
    df = make_df([NOON], ghi=[93.0], dhi=[100.0], dni=[0.0])
    soft = radiation_soft_masks(df, profile=PERFIL_SIN_CSI)
    assert _dispara(soft, "qcrad_diffuse", "ghi") == [True]
    assert _dispara(soft, "qcrad_diffuse", "dhi") == [True]
    assert "dni" not in soft.get("qcrad_diffuse", {})
    assert _dispara(soft, "qcrad_closure", "dni") == [False]


def test_cierre_fuera_de_dominio_no_marca():
    # proporciones rotas pero fuera del dominio de los tests: el cierre
    # aplica con suma de componentes (dni·cosSZA+dhi) > 50 y la razón
    # difusa con GHI > 50 — aquí suma≈27 y ghi=10, y de noche todo chico
    dia = make_df([NOON], ghi=[10.0], dhi=[30.0], dni=[20.0])
    noche = make_df([MIDNIGHT], ghi=[4.0], dhi=[1.0], dni=[9.0])
    for df in (dia, noche):
        soft = radiation_soft_masks(df, profile=PERFIL_SIN_CSI)
        for per_col in soft.values():
            assert not any(m.any() for m in per_col.values())


def test_guarda_un_centinela_no_contamina_el_cierre():
    # dhi=9999 rompería el cierre de ghi/dni — pero si dhi ya no es valid
    # (la guarda), el cierre no evalúa la fila (defecto del esquema
    # anterior, corregido en ETIQUETADO.md §1)
    df = make_df([NOON], ghi=[800.0], dhi=[9999.0], dni=[750.0])
    valid = {"ghi": np.array([True]), "dhi": np.array([False]),
             "dni": np.array([True])}
    soft = radiation_soft_masks(df, profile=PERFIL_SIN_CSI, valid=valid)
    assert _dispara(soft, "qcrad_closure", "ghi") == [False]
    # sin guarda (valid=None → notna) el defecto reaparece
    soft2 = radiation_soft_masks(df, profile=PERFIL_SIN_CSI)
    assert _dispara(soft2, "qcrad_closure", "ghi") == [True]


# ── 3. Techo de cielo claro (mecanismo) ──────────────────────────────

def test_sobre_el_techo_de_cielo_claro_dispara():
    cs = float(clearsky_ghi(pd.DatetimeIndex([NOON])).iloc[0])
    df = make_df([NOON], ghi=[cs * 1.15])
    soft = radiation_soft_masks(df, profile=PERFIL)
    assert _dispara(soft, "clearsky_ceiling", "ghi") == [True]


def test_bajo_el_techo_de_cielo_claro_pasa():
    cs = float(clearsky_ghi(pd.DatetimeIndex([NOON])).iloc[0])
    df = make_df([NOON], ghi=[cs * 1.05])
    soft = radiation_soft_masks(df, profile=PERFIL)
    assert _dispara(soft, "clearsky_ceiling", "ghi") == [False]


# ── 4. Mínimos físicos tropicales (mecanismo) ────────────────────────

def test_ghi_casi_cero_a_mediodia_es_tropical_minima():
    df = make_df([NOON], ghi=[0.5])
    soft = radiation_soft_masks(df, profile=PERFIL_MINIMA)
    assert _dispara(soft, "tropical_minima", "ghi") == [True]


def test_ghi_bajo_pero_legitimo_no_se_marca():
    # convección profunda: bajísimo pero sobre la envolvente de Nollas
    df = make_df([NOON], ghi=[15.0])
    soft = radiation_soft_masks(df, profile=PERFIL_MINIMA)
    assert _dispara(soft, "tropical_minima", "ghi") == [False]


def _rayleigh_a_mediodia():
    zen = solar_position(pd.DatetimeIndex([NOON]))["zenith"].to_numpy()
    return float(_rayleigh_dhi_min(zen, config.station_pressure)[0])


def test_dhi_bajo_rayleigh_es_tropical_minima():
    # el mínimo Rayleigh a mediodía con 875 hPa ronda 45-50 W/m²; con
    # cielo no cubierto (GHI 600, razón difusa 0.01) una DHI de 5 falla
    df = make_df([NOON], ghi=[600.0], dhi=[5.0])
    soft = radiation_soft_masks(df, profile=PERFIL_MINIMA)
    assert _dispara(soft, "tropical_minima", "dhi") == [True]


def test_rayleigh_no_aplica_con_poca_luz():
    # cielo cubierto oscuro: DHI = GHI = 30 queda bajo el mínimo de
    # Rayleigh, pero el test publicado exige GHI > 50 W/m²
    df = make_df([NOON], ghi=[30.0], dhi=[30.0])
    assert 30.0 < _rayleigh_a_mediodia() - config.rayleigh_margin
    soft = radiation_soft_masks(df, profile=PERFIL_MINIMA)
    assert _dispara(soft, "tropical_minima", "dhi") == [False]


def test_rayleigh_no_aplica_bajo_cielo_cubierto():
    # GHI > 50 pero casi toda difusa (razón 0.84 ≥ 0.8): cielo cubierto
    df = make_df([NOON], ghi=[51.0], dhi=[43.0])
    assert 43.0 < _rayleigh_a_mediodia() - config.rayleigh_margin
    soft = radiation_soft_masks(df, profile=PERFIL_MINIMA)
    assert _dispara(soft, "tropical_minima", "dhi") == [False]


def test_rayleigh_respeta_el_margen():
    # Long & Shi: la difusa debe quedar más de 1 W/m² bajo el límite
    rl = _rayleigh_a_mediodia()
    for dhi, esperado in ((rl - 0.5, False), (rl - 1.5, True)):
        df = make_df([NOON], ghi=[600.0], dhi=[dhi])
        soft = radiation_soft_masks(df, profile=PERFIL_MINIMA)
        assert _dispara(soft, "tropical_minima", "dhi") == [esperado]


def test_rayleigh_exige_ghi_presente_y_valida():
    # sin la GHI de la fila el test no puede evaluarse
    df = make_df([NOON], dhi=[5.0])
    soft = radiation_soft_masks(df, profile=PERFIL_MINIMA)
    assert _dispara(soft, "tropical_minima", "dhi") == [False]
    # con la GHI ya descartada por un paso determinista, tampoco
    df = make_df([NOON], ghi=[600.0], dhi=[5.0])
    guarda = {"ghi": np.array([False]), "dhi": np.array([True])}
    soft = radiation_soft_masks(df, profile=PERFIL_MINIMA, valid=guarda)
    assert _dispara(soft, "tropical_minima", "dhi") == [False]


def test_minimos_no_aplican_con_sol_bajo_ni_de_noche():
    # SZA > 85°: el offset térmico sin corregir daría falsos positivos
    df = make_df([MIDNIGHT], ghi=[0.0], dhi=[0.0])
    soft = radiation_soft_masks(df, profile=PERFIL_MINIMA)
    per_col = soft.get("tropical_minima", {})
    assert not any(m.any() for m in per_col.values())


def test_minimos_apagados_en_perfil_general():
    df = make_df([NOON], ghi=[0.5], dhi=[5.0])
    soft = radiation_soft_masks(df, profile=PERFIL_SIN_CSI)
    assert "tropical_minima" not in soft


def test_techo_extremo_relajado_intertropical():
    # 1600 W/m² a mediodía: sobre el extremo general (~1570) pero bajo el
    # intertropical (mult 1.3, ~1690) — realce de nubes tolerado
    relajado = {"ghi_ub": {"mult": 1.3, "exp": 1.2, "min": 50},
                "dhi_ub": {"mult": 0.75, "exp": 1.2, "min": 30},
                "dni_ub": {"mult": 0.95, "exp": 0.2, "min": 10},
                "ghi_lb": -2.0, "dhi_lb": -2.0, "dni_lb": -2.0}
    df = make_df([NOON], ghi=[1600.0])
    soft_gen = radiation_soft_masks(df, profile=PERFIL_SIN_CSI)
    soft_trop = radiation_soft_masks(
        df, profile=dict(PERFIL_SIN_CSI, limits_soft=relajado))
    assert _dispara(soft_gen, "bsrn_extreme", "ghi") == [True]    # general: raro
    assert _dispara(soft_trop, "bsrn_extreme", "ghi") == [False]  # tolerado


# ── 5. Perfil off / sin irradiancia ──────────────────────────────────

def test_perfil_off_no_calcula_nada():
    df = make_df([NOON], ghi=[3000.0])
    assert radiation_hard_masks(df, profile="off") == {}
    assert radiation_soft_masks(df, profile="off") == {}


def test_sin_columnas_de_irradiancia_no_calcula_nada():
    df = make_df([NOON], tdb=[25.0])
    assert radiation_hard_masks(df, profile=PERFIL) == {}
    assert radiation_soft_masks(df, profile=PERFIL) == {}


# ── 6. Integración con apply_qc (veredicto + bits) ───────────────────

SIN_REGLAS = dict(physical_ranges={}, sentinels={})


def _row(long_df, variable, when):
    row = long_df[(long_df.variable == variable) & (long_df.date == when)]
    assert len(row) == 1
    return row.iloc[0]


def bits(long_df, variable, when):
    fl = int(_row(long_df, variable, when).qc_flags)
    return {n for n, b in QC_TESTS.items() if fl & b}


def test_apply_qc_blando_es_suspect_con_su_bit():
    df = make_df([NOON], ghi=[1700.0])
    long_df = apply_qc(df, radiation_profile=PERFIL, **SIN_REGLAS)
    fila = _row(long_df, "ghi", NOON)
    assert fila.status == "suspect"
    # 1700 supera el extremo Y el techo de cielo claro: bits acumulados
    assert bits(long_df, "ghi", NOON) == {"bsrn_extreme", "clearsky_ceiling"}


def test_apply_qc_duro_es_bad_sin_rangos():
    # el techo QCRad etiqueta aunque physical_ranges esté vacío
    df = make_df([NOON], ghi=[3000.0])
    long_df = apply_qc(df, radiation_profile=PERFIL, **SIN_REGLAS)
    assert _row(long_df, "ghi", NOON).status == "bad"
    assert bits(long_df, "ghi", NOON) == {"bsrn_physical"}


def test_apply_qc_centinela_gana_al_qc_radiacion():
    df = make_df([NOON], ghi=[9999.0])
    long_df = apply_qc(df, radiation_profile=PERFIL,
                       physical_ranges={}, sentinels={"*": [9999]})
    assert _row(long_df, "ghi", NOON).status == "bad"
    assert bits(long_df, "ghi", NOON) == {"sentinel"}


def test_apply_qc_guarda_del_cierre_end_to_end():
    # dhi centinela: ghi/dni quedan valid — el cierre no los contamina
    df = make_df([NOON], ghi=[800.0], dhi=[9999.0], dni=[750.0])
    long_df = apply_qc(df, radiation_profile=PERFIL,
                       physical_ranges={}, sentinels={"*": [9999]})
    assert _row(long_df, "dhi", NOON).status == "bad"
    assert _row(long_df, "ghi", NOON).status == "valid"
    assert _row(long_df, "dni", NOON).status == "valid"


def test_apply_qc_cielo_cubierto_no_es_suspect_por_rayleigh():
    # mediodía cubierto: DHI = GHI = 40 y sin directa. La difusa queda
    # bajo el mínimo de Rayleigh, pero no es un error de medición
    df = make_df([NOON], ghi=[40.0], dhi=[40.0], dni=[0.0])
    assert 40.0 < _rayleigh_a_mediodia() - config.rayleigh_margin
    long_df = apply_qc(df, radiation_profile=PERFIL_MINIMA, **SIN_REGLAS)
    assert _row(long_df, "dhi", NOON).status == "valid"
    assert "tropical_minima" not in bits(long_df, "dhi", NOON)


def test_apply_qc_radiacion_off_no_etiqueta():
    df = make_df([NOON], ghi=[1700.0])
    long_df = apply_qc(df, radiation_profile="off", **SIN_REGLAS)
    assert _row(long_df, "ghi", NOON).status == "valid"


def test_realce_1400_mediodia_es_suspect_no_bad():
    # PLAN-CONFIG punto 5: el techo plano de 1361 marcaba bad el realce
    # de nubes real; con el techo delegado a QCRad, 1400 a mediodía es
    # suspect (posible pero improbable) — nunca bad
    df = make_df([NOON], ghi=[1400.0])
    long_df = apply_qc(df, radiation_profile="intertropical")
    fila = _row(long_df, "ghi", NOON)
    assert fila.status == "suspect"
    assert "clearsky_ceiling" in bits(long_df, "ghi", NOON)


def test_apply_qc_sin_kwarg_usa_config():
    # el default (None) resuelve al perfil de config — la instancia
    # etiqueta lo que su config declara
    df = make_df([NOON], ghi=[3000.0])
    long_df = apply_qc(df, physical_ranges={}, sentinels={})
    esperado = "valid" if config.qc_radiation_profile == "off" else "bad"
    assert _row(long_df, "ghi", NOON).status == esperado


# ── 7. Sanidad de la config del sitio ────────────────────────────────

def test_config_perfil_radiacion_sano():
    assert (config.qc_radiation_profile == "off"
            or config.qc_radiation_profile in config.QC_RADIATION_PROFILES)
    for nombre, p in config.QC_RADIATION_PROFILES.items():
        for clave in ("limits_hard", "limits_soft", "consistency", "csi_max"):
            assert clave in p, f"{nombre}: falta {clave}"
        assert p["csi_max"] > 1.0, f"{nombre}: csi_max debe superar 1"
    # los dos modos de detección del sitio: general e intertropical
    assert "qcrad_default" in config.QC_RADIATION_PROFILES
    assert "intertropical" in config.QC_RADIATION_PROFILES
    trop = config.QC_RADIATION_PROFILES["intertropical"]
    assert trop["limits_hard"] == "physical"    # el límite físico no se toca
    assert trop["csi_max"] > config.QC_RADIATION_PROFILES["qcrad_default"]["csi_max"]
    assert trop.get("minima") is True

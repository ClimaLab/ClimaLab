"""QC de radiación (QCRad/BSRN) vía pvanalytics — máscaras POR TEST.

Capa específica para las componentes de irradiancia (ghi, dhi, dni) sobre
el df ancho ya cargado. ``apply_qc`` la invoca en dos fases que mapean
1:1 al pipeline de ETIQUETADO.md §4:

- ``radiation_hard_masks``  → paso 2 (determinista): ``bsrn_physical``
  → veredicto ``bad``.
- ``radiation_soft_masks``  → paso 3 (no-definitivo/raro):
  ``bsrn_extreme``, ``qcrad_closure``, ``qcrad_diffuse``,
  ``clearsky_ceiling``, ``tropical_minima`` → veredicto ``suspect``.

Cada test conserva su identidad hasta la salida (claves de
``config.QC_TESTS``) para que apply_qc encienda su bit de procedencia.
La GUARDA del pipeline (cada test corre solo sobre filas aún ``valid``)
la aporta el llamador vía *valid*; el cierre y la razón difusa exigen
además las TRES componentes aún valid en la fila — un centinela ya no
contamina el veredicto de las otras dos.

Tests (Long & Shi 2008; Long & Dutton BSRN, vía pvanalytics). El perfil
(umbral por umbral) vive en config.QC_RADIATION_PROFILES;
"qcrad_default" reproduce los defaults de pvanalytics. Los NaN (huecos
del logger) nunca se etiquetan aquí — son ``missing`` desde el paso 0.
"""

import numpy as np
import pandas as pd
import pvlib
from pvanalytics.quality.irradiance import (
    check_irradiance_limits_qcrad,
    check_irradiance_consistency_qcrad,
    clearsky_limits,
)

from . import config
from .solar_geometry import solar_position, clearsky_ghi

RADIATION_COLS = ("ghi", "dhi", "dni")

def _nollas_ghimin(zenith_deg):
    """Envolvente mínima de GHI (Nollas, Salazar & Gueymard 2023).

    Construida sobre estaciones BSRN mayormente tropicales: por debajo
    de ella el GHI es erróneo; los mínimos legítimos de convección
    profunda quedan arriba. En W/m²; SZA en grados.
    """
    z = zenith_deg
    return (6.5331 - 0.065502 * z + 1.8312e-4 * z**2) / (1 + 0.01113 * z)


def _rayleigh_dhi_min(zenith_deg, pressure_hpa):
    """Mínimo difuso de cielo Rayleigh puro (Long & Shi 2008, ec. de RL).

    Con la presión de la estación: a 875 hPa el mínimo a mediodía es
    ~47 W/m². Ninguna difusa medida bajo cielo NO cubierto debe quedar
    por debajo; bajo cielo cubierto sí cae por debajo legítimamente, y
    por eso el test se evalúa con las condiciones publicadas (ver
    ``radiation_soft_masks``).
    """
    mu0 = np.clip(np.cos(np.radians(zenith_deg)), 0.0, None)
    return mu0 * (209.3 + 0.046725 * pressure_hpa - 708.3 * mu0
                  + 1128.7 * mu0**2 - 911.2 * mu0**3 + 287.85 * mu0**4)


def _resolve_profile(profile):
    """None → config; str → nombre en QC_RADIATION_PROFILES ("off" → None)."""
    if profile is None:
        profile = config.qc_radiation_profile
    if isinstance(profile, str):
        if profile == "off":
            return None
        profile = config.QC_RADIATION_PROFILES[profile]
    return profile


def _radiation_cols(df):
    return [c for c in RADIATION_COLS if c in df.columns]


def radiation_hard_masks(df, *, profile=None, zenith=None):
    """Paso 2 del pipeline: tests DETERMINISTAS de radiación → ``bad``.

    Parameters
    ----------
    df : pandas.DataFrame
        Ancho, indexado por timestamp, variables canónicas.
    profile : None | str | dict
        None → config.qc_radiation_profile · "off" desactiva · dict
        inyectado (tests).
    zenith : pandas.Series, opcional
        Cenit solar ya calculado (evita repetir solar_position).

    Returns
    -------
    dict[test, dict[col, numpy.ndarray]]
        ``{'bsrn_physical': {col: True donde viola el límite físicamente
        posible}}``. La guarda (solo filas aún valid) la aplica el
        llamador. Vacío con perfil "off" o sin columnas de irradiancia.
    """
    profile = _resolve_profile(profile)
    cols = _radiation_cols(df)
    if profile is None or not cols:
        return {}

    if zenith is None:
        zenith = solar_position(df.index)["zenith"]
    dni_extra = pvlib.irradiance.get_extra_radiation(df.index)

    comp = {c: df[c] for c in cols}
    ok = check_irradiance_limits_qcrad(
        zenith, dni_extra,
        ghi=comp.get("ghi"), dhi=comp.get("dhi"), dni=comp.get("dni"),
        limits=profile["limits_hard"],
    )
    masks = {}
    for c, ok_c in zip(RADIATION_COLS, ok):
        if ok_c is not None and c in cols:
            masks[c] = (~ok_c.to_numpy()) & df[c].notna().to_numpy()
    return {"bsrn_physical": masks}


def radiation_soft_masks(df, *, profile=None, valid=None, zenith=None):
    """Paso 3 del pipeline: tests NO-DEFINITIVOS / raros → ``suspect``.

    Parameters
    ----------
    valid : dict[col, numpy.ndarray], opcional
        La GUARDA: qué filas de cada componente siguen ``valid`` tras los
        pasos deterministas. Default: ``notna`` (sin guarda externa).
        Los tests por componente se evalúan solo ahí; el cierre y la
        razón difusa exigen las TRES componentes aún valid en la fila.

    Returns
    -------
    dict[test, dict[col, numpy.ndarray]] con claves de config.QC_TESTS:
        ``bsrn_extreme`` (por componente), ``qcrad_closure`` (las tres —
        no-definitiva: marca a las involucradas), ``qcrad_diffuse``
        (ghi y dhi), ``clearsky_ceiling`` (solo ghi),
        ``tropical_minima`` (ghi/dhi; solo perfiles con ``minima`` y
        SZA < 85°; el mínimo difuso exige además GHI > 50 W/m² y
        DHI/GHI < 0.8). Vacío con perfil "off" o sin columnas.
    """
    profile = _resolve_profile(profile)
    cols = _radiation_cols(df)
    if profile is None or not cols:
        return {}

    if zenith is None:
        zenith = solar_position(df.index)["zenith"]
    zen = zenith.to_numpy() if hasattr(zenith, "to_numpy") else zenith
    dni_extra = pvlib.irradiance.get_extra_radiation(df.index)

    comp = {c: df[c] for c in cols}
    if valid is None:
        valid = {c: df[c].notna().to_numpy() for c in cols}

    tests = {}

    # bsrn_extreme: límites extremadamente raros, por componente
    ok = check_irradiance_limits_qcrad(
        zenith, dni_extra,
        ghi=comp.get("ghi"), dhi=comp.get("dhi"), dni=comp.get("dni"),
        limits=profile["limits_soft"],
    )
    extreme = {}
    for c, ok_c in zip(RADIATION_COLS, ok):
        if ok_c is not None and c in cols:
            extreme[c] = (~ok_c.to_numpy()) & valid[c]
    tests["bsrn_extreme"] = extreme

    # cierre de 3 componentes + razón difusa (exigen las tres presentes
    # y aún valid en la fila). outside_domain=True: fuera del dominio
    # (noche, suma<50, SZA>93°) cuenta como "pasa" — no se etiqueta
    # donde el test no aplica.
    if len(cols) == 3:
        all_valid = valid["ghi"] & valid["dhi"] & valid["dni"]
        cons, dif = check_irradiance_consistency_qcrad(
            zenith, comp["ghi"], comp["dhi"], comp["dni"],
            param=profile["consistency"], outside_domain=True,
        )
        closure_bad = (~cons.to_numpy()) & all_valid
        tests["qcrad_closure"] = {c: closure_bad for c in cols}
        ratio_bad = (~dif.to_numpy()) & all_valid
        tests["qcrad_diffuse"] = {"ghi": ratio_bad, "dhi": ratio_bad}

    # techo contra cielo claro (solo ghi)
    if "ghi" in cols:
        cs = clearsky_ghi(df.index)
        day = (cs >= config.csi_min_clearsky).to_numpy()
        ok = clearsky_limits(comp["ghi"], cs, csi_max=profile["csi_max"])
        tests["clearsky_ceiling"] = {
            "ghi": (~ok.to_numpy()) & valid["ghi"] & day}

    # mínimos físicos tropicales: solo con sol alto — cerca del horizonte
    # el offset térmico NO corregido del piranómetro daría falsos
    # positivos (Nollas exige esa corrección; por eso el veredicto es
    # suspect, nunca bad).
    if profile.get("minima"):
        sol_alto = zen < config.minima_max_zenith
        minima = {}
        if "ghi" in cols:
            minima["ghi"] = ((comp["ghi"].to_numpy() < _nollas_ghimin(zen))
                             & valid["ghi"] & sol_alto)
        # Mínimo de Rayleigh con las condiciones del test publicado (Long
        # & Shi 2008): solo con GHI > 50 W/m² y DHI/GHI < 0.8 — bajo
        # cielo cubierto la difusa cae legítimamente por debajo del valor
        # de cielo despejado — y con 1 W/m² de margen. Necesita la GHI
        # de la misma fila, presente y aún valid.
        if "dhi" in cols and "ghi" in cols:
            rl = _rayleigh_dhi_min(zen, config.station_pressure)
            dhi = comp["dhi"].to_numpy()
            ghi = comp["ghi"].to_numpy()
            no_cubierto = ((ghi > config.rayleigh_min_ghi)
                           & (dhi < config.rayleigh_max_diffuse_ratio * ghi))
            minima["dhi"] = ((dhi < rl - config.rayleigh_margin)
                             & no_cubierto
                             & valid["dhi"] & valid["ghi"] & sol_alto)
        tests["tropical_minima"] = minima

    return tests

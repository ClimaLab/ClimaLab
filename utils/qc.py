"""Control de calidad (QC): el pipeline de etiquetado (ETIQUETADO.md).

La lectura/parseo de archivos vive en ``utils.data_importing`` (el punto de
extensión por fuente). Aquí queda lo que opera sobre el ``df_ancho`` ya
cargado y es agnóstico a la fuente:

- ``apply_qc``: veredicto (``status``) + procedencia (``qc_flags``) por
  valor, en formato largo listo para la base. Vive de ``config`` (rangos,
  centinelas, perfiles de radiación), no del formato del logger — por eso
  normalmente no se reescribe al cambiar de fuente.
"""

import numpy as np
import pandas as pd

from .solar_geometry import solar_position
from .qc_radiation import radiation_hard_masks, radiation_soft_masks
from . import config
from .config import variables, QC_TESTS


def apply_qc(
    df: pd.DataFrame,
    *,
    physical_ranges: dict | None = None,
    sentinels: dict | None = None,
    sentinel_tolerance: float | None = None,
    night_irradiance_max: float | None = None,
    radiation_profile: str | dict | None = None,
) -> pd.DataFrame:
    """Pipeline de etiquetado (ETIQUETADO.md §4) → formato largo
    ``(date, variable, value, status, qc_flags)``.

    Orden CON GUARDA — cada prueba corre solo sobre filas aún ``valid``:

    0. NaN                → ``missing``  (bit ``missing_gap``)
    1. centinelas         → ``bad``      (bit ``sentinel``)
    2. deterministas      → ``bad``      (``range_physical`` |
                                          ``night_irradiance`` |
                                          ``bsrn_physical``)
    3. blandas radiación  → ``suspect``  (``bsrn_extreme`` |
                                          ``qcrad_closure`` |
                                          ``qcrad_diffuse`` |
                                          ``clearsky_ceiling`` |
                                          ``tropical_minima``)
    4. resto              → ``valid``    (``qc_flags`` = 0)

    Las blandas comparten UNA guarda (el valid tras el paso 2) y sus bits
    se ACUMULAN — un dato puede ser suspect por cierre Y por techo de
    cielo claro a la vez; el veredicto no distingue causas, los bits sí.
    Nunca modifica valores — solo asigna ``status`` y ``qc_flags``.

    Parameters
    ----------
    df : pandas.DataFrame
        DataFrame ancho indexado por timestamp con variables canónicas.
    physical_ranges, sentinels, sentinel_tolerance, night_irradiance_max
        Reglas deterministas. Cada ``None`` toma el valor vigente de
        ``config`` — el comportamiento de producción. Los tests inyectan
        reglas sintéticas para probar el mecanismo sin depender de la
        config del sitio.
    radiation_profile
        Perfil del QC de radiación (``utils.qc_radiation``) para
        ghi/dhi/dni. ``None`` toma ``config.qc_radiation_profile``;
        ``"off"`` desactiva la capa; los tests inyectan un dict.

    Returns
    -------
    pandas.DataFrame
        Formato largo ``(date, variable, value, status, qc_flags)``. Solo
        incluye las variables canónicas de ``config.variables`` — las
        columnas auxiliares quedan fuera por construcción. Los NaN
        (huecos del logger) se conservan con status ``missing``:
        ``df[df.status == 'valid']`` nunca devuelve NaN.
    """
    if physical_ranges is None:
        physical_ranges = config.physical_ranges
    if sentinels is None:
        sentinels = config.sentinels
    if sentinel_tolerance is None:
        sentinel_tolerance = config.sentinel_tolerance
    if night_irradiance_max is None:
        night_irradiance_max = config.night_irradiance_max

    canonical = [v for v in variables.values() if v != "timestamp"]
    cols = [c for c in canonical if c in df.columns]

    # F1.4 (BUGS-from-CODEX.md): sin canónicas o sin filas no hay nada
    # que etiquetar — largo VACÍO con el esquema completo, nunca concat([])
    if not cols or df.empty:
        return pd.DataFrame({
            "date":     pd.Series(dtype="datetime64[ns]"),
            "variable": pd.Series(dtype=object),
            "value":    pd.Series(dtype=float),
            "status":   pd.Series(dtype=object),
            "qc_flags": pd.Series(dtype="uint16"),
        })

    # geometría solar UNA vez: máscara nocturna + cenit para ambas fases
    # del QC de radiación (helper único)
    irr_cols = [c for c in ("dni", "ghi", "dhi") if c in cols]
    if irr_cols:
        solpos = solar_position(df.index)
        night = (solpos["elevation"] < 0).to_numpy()
        zenith = solpos["zenith"]
    else:
        night, zenith = None, None

    # paso 2c precalculado (determinista, sin guarda interna: la guarda
    # se aplica al asignar)
    hard = radiation_hard_masks(df, profile=radiation_profile,
                                zenith=zenith) if irr_cols else {}
    bsrn_physical = hard.get("bsrn_physical", {})

    # estado por columna: veredicto + procedencia
    status = {c: np.full(len(df), "valid", dtype=object) for c in cols}
    flags = {c: np.zeros(len(df), dtype=np.uint16) for c in cols}

    for col in cols:
        value = df[col]
        st, fl = status[col], flags[col]

        # 0. missing: hueco real del logger — nunca la noche
        m = value.isna().to_numpy()
        st[m] = "missing"
        fl[m] |= QC_TESTS["missing_gap"]

        # 1. bad: centinelas — códigos de falla del logger, con
        #    tolerancia (el logger calibra el valor de falla: el 500
        #    nominal de p_atm llega como ~499.945)
        sent = sentinels.get("*", []) + sentinels.get(col, [])
        if sent:
            near = np.zeros(len(df), dtype=bool)
            for s in sent:
                near |= ((value - s).abs() <= sentinel_tolerance).to_numpy()
            m = near & (st == "valid")
            st[m] = "bad"
            fl[m] |= QC_TESTS["sentinel"]

        # 2. bad: deterministas físicos. Comparten la guarda (el valid
        #    tras centinelas) y sus bits se ACUMULAN — un 3000 W/m²
        #    viola el rango plano Y el techo QCRad, y la máscara lo dice.
        alive = st == "valid"

        # 2a. fuera del rango físicamente posible (plano, por variable)
        vmin, vmax = physical_ranges.get(col, (None, None))
        rng = np.zeros(len(df), dtype=bool)
        if vmin is not None:
            rng |= (value < vmin).to_numpy()
        if vmax is not None:
            rng |= (value > vmax).to_numpy()
        m = rng & alive
        st[m] = "bad"
        fl[m] |= QC_TESTS["range_physical"]

        # 2b. irradiancia positiva con el sol bajo el horizonte
        if col in irr_cols:
            m = night & (value > night_irradiance_max).to_numpy() & alive
            st[m] = "bad"
            fl[m] |= QC_TESTS["night_irradiance"]

        # 2c. techo QCRad físicamente posible (dependiente de SZA)
        if col in bsrn_physical:
            m = bsrn_physical[col] & alive
            st[m] = "bad"
            fl[m] |= QC_TESTS["bsrn_physical"]

    # 3. suspect: blandas de radiación — corren DESPUÉS de todas las
    #    columnas porque la guarda del cierre exige el valid de las TRES
    #    componentes tras el paso 2. Comparten una guarda y sus bits se
    #    acumulan (el veredicto no distingue causas; los bits sí).
    if irr_cols:
        valid = {c: status[c] == "valid" for c in irr_cols}
        soft = radiation_soft_masks(df, profile=radiation_profile,
                                    valid=valid, zenith=zenith)
        for test, per_col in soft.items():
            bit = QC_TESTS[test]
            for c, m in per_col.items():
                status[c][m] = "suspect"   # m ya viene guardado por valid
                flags[c][m] |= bit

    frames = [
        pd.DataFrame({
            "date": df.index,
            "variable": col,
            "value": df[col].to_numpy(),
            "status": status[col],
            "qc_flags": flags[col],
        })
        for col in cols
    ]
    return pd.concat(frames, ignore_index=True)

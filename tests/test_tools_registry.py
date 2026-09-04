"""Pruebas del registro de herramientas (SW-1): config.enabled_tools +
components/panels_explorer.TOOLS + app_explorer.build_app_ui."""

import pytest

from components.tools_registry import TOOLS, resolve_tools
from utils import config


def test_registro_incluye_las_tres_herramientas():
    assert list(TOOLS) == ["sunpath", "pv", "comfort"]


def test_config_enabled_tools_solo_refiere_registradas():
    # enabled_tools es parámetro del operador (puede ser un subconjunto);
    # el test no fija su valor, solo que cada nombre exista en el registro.
    resolve_tools(config.enabled_tools)  # no debe lanzar


def test_resolve_tools_rechaza_nombre_desconocido():
    with pytest.raises(ValueError, match="typo"):
        resolve_tools(["sunpath", "typo"])


def test_server_loaders_devuelven_callables():
    for tool, (_panel, loader) in TOOLS.items():
        assert callable(loader()), tool


@pytest.mark.parametrize(
    "subset",
    [
        [],
        ["sunpath"],
        ["pv", "comfort"],
        ["comfort", "pv", "sunpath"],  # orden distinto al default
        ["sunpath", "pv", "comfort"],
    ],
)
def test_ui_arranca_con_subconjuntos(subset):
    from app_explorer import build_app_ui
    assert build_app_ui(subset) is not None

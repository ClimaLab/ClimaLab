"""Pruebas del acceso a textos i18n (utils/i18n.py + utils/dictionary.py)."""

import pytest

from utils import config, dictionary
from utils.i18n import t


@pytest.fixture
def textos_demo(monkeypatch):
    monkeypatch.setitem(dictionary.texts, "test.saludo",
                        {"en": "Hello", "es": "Hola"})
    monkeypatch.setitem(dictionary.texts, "test.solo_en",
                        {"en": "Only English"})
    monkeypatch.setitem(dictionary.texts, "test.error",
                        {"en": "Error: {error}", "es": "Error: {error}"})
    monkeypatch.setitem(dictionary.texts, "test.plotly",
                        {"en": "Azimuth: %{x:.1f}"})


def test_devuelve_idioma_configurado(textos_demo, monkeypatch):
    monkeypatch.setattr(config, "language", "es")
    assert t("test.saludo") == "Hola"


def test_ingles_por_default(textos_demo, monkeypatch):
    monkeypatch.setattr(config, "language", "en")
    assert t("test.saludo") == "Hello"


def test_fallback_a_ingles_si_falta_traduccion(textos_demo, monkeypatch):
    monkeypatch.setattr(config, "language", "es")
    assert t("test.solo_en") == "Only English"


def test_clave_faltante_devuelve_la_clave(textos_demo):
    assert t("no.existe") == "no.existe"


def test_placeholders(textos_demo, monkeypatch):
    monkeypatch.setattr(config, "language", "es")
    assert t("test.error", error="boom") == "Error: boom"


def test_sin_kwargs_no_formatea(textos_demo, monkeypatch):
    # Las plantillas plotly llevan llaves; sin kwargs deben quedar intactas.
    monkeypatch.setattr(config, "language", "en")
    assert t("test.plotly") == "Azimuth: %{x:.1f}"


def test_toda_entrada_del_diccionario_tiene_ingles():
    sin_en = [k for k, v in dictionary.texts.items() if "en" not in v]
    assert sin_en == []

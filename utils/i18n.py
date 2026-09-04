"""Acceso a los textos de la interfaz en el idioma configurado.

Libre de Shiny: lo pueden importar tanto components/ como utils/.
"""

from utils import config
from utils.dictionary import texts


def t(key: str, **kwargs) -> str:
    """Texto de ``key`` en ``config.language``, con fallback a inglés.

    Nunca lanza: si la clave no está registrada devuelve la clave misma,
    visible en la UI para detectar textos sin traducir.  Los ``kwargs``
    rellenan placeholders de str.format; sin kwargs el texto se devuelve
    tal cual (las llaves de plantillas plotly no se tocan).
    """
    entry = texts.get(key)
    if entry is None:
        return key
    text = entry.get(config.language) or entry["en"]
    return text.format(**kwargs) if kwargs else text

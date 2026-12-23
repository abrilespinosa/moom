"""
El movimiento al pasar el ratón no puede llegar a las pantallas táctiles.

Allí :hover se activa al tocar, a la vez que :active, y le ganaba: en el móvil
las fichas no se hundían al pulsarlas (medido el 2026-12-23).
"""

import pathlib
import re

CSS = pathlib.Path(__file__).parent.parent / "frontend" / "style.css"


def _reglas(css, medio=""):
    """(medio, selector, declaraciones) de cada regla, entrando en los @media."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    i = 0
    while (abre := css.find("{", i)) != -1:
        cabeza, fondo, j = css[i:abre].split(";")[-1].strip(), 1, abre + 1
        while fondo:
            fondo += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        cuerpo = css[abre + 1:j - 1]
        if cabeza.startswith("@media"):
            yield from _reglas(cuerpo, cabeza)
        else:
            yield medio, cabeza, cuerpo
        i = j


def test_el_hover_que_mueve_solo_va_con_raton():
    con_movimiento = [
        (medio, selector)
        for medio, selector, cuerpo in _reglas(CSS.read_text(encoding="utf-8"))
        if re.search(r"transform: (?!none)", cuerpo) and ":hover" in selector and "#divisor" not in selector
    ]
    assert con_movimiento, "sin ninguna regla no se prueba nada"
    # El divisor se libra: en modo hoja no existe.
    for medio, selector in con_movimiento:
        assert "(hover: hover)" in medio, selector


def test_nadie_anula_la_pulsacion_en_tactil():
    for medio, selector, cuerpo in _reglas(CSS.read_text(encoding="utf-8")):
        assert not ("(hover: none)" in medio and "transform" in cuerpo), selector

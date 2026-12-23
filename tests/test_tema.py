"""
El modo oscuro: contraste AA de los pares de colores que se leen.

Mide los valores de tema.css, no capturas: cuesta milisegundos y salta si se
retoca un color por gusto y deja de leerse.
"""

import pathlib
import re

import pytest

FRONTEND = pathlib.Path(__file__).parent.parent / "frontend"


def _colores(archivo, bloque):
    css = (FRONTEND / archivo).read_text(encoding="utf-8")
    cuerpo = css[css.index(bloque):]
    return dict(re.findall(r"(--[\w-]+): (#[0-9a-fA-F]{6});", cuerpo[:cuerpo.index("\n}")]))


CLARO = _colores("style.css", ":root {")
OSCURO = {**CLARO, **_colores("tema.css", ':root[data-tema="oscuro"] {')}


def _contraste(a, b):
    def luz(color):
        canales = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    alta, baja = sorted((luz(a), luz(b)), reverse=True)
    return (alta + 0.05) / (baja + 0.05)


FONDOS = ("--superficie", "--fondo", "--gris-superficie", "--acento-suave", "--superficie-hover")


@pytest.mark.parametrize("tinta", ["--texto", "--texto-suave", "--acento-texto", "--rojo-cercanias"])
@pytest.mark.parametrize("fondo", FONDOS)
def test_el_texto_se_lee_en_oscuro(tinta, fondo):
    assert _contraste(OSCURO[tinta], OSCURO[fondo]) >= 4.5


def test_los_pares_sueltos_se_leen_en_oscuro():
    assert _contraste(OSCURO["--acento-texto"], OSCURO["--acento-tenue"]) >= 4.5
    assert _contraste(OSCURO["--texto"], OSCURO["--acento-tenue"]) >= 4.5
    assert _contraste(OSCURO["--verde-texto"], OSCURO["--verde-suave"]) >= 4.5
    assert _contraste(OSCURO["--rojo-texto"], OSCURO["--superficie"]) >= 4.5
    assert _contraste(OSCURO["--orden"], OSCURO["--superficie"]) >= 4.5
    # Un gráfico con significado: 3:1 (WCAG 1.4.11).
    assert _contraste(OSCURO["--estrella-apagada"], OSCURO["--superficie"]) >= 3


@pytest.mark.parametrize("tema", [CLARO, OSCURO])
@pytest.mark.parametrize("corona", "abce")
def test_las_zonas_tarifarias_se_leen(corona, tema):
    assert _contraste(tema[f"--corona-{corona}"], tema["--superficie"]) >= 4.5


def test_todas_las_paginas_llevan_el_tema():
    """Una página de privacidad blanca, abierta de noche desde Ajustes, deslumbra."""
    for pagina in FRONTEND.glob("*.html"):
        html = pagina.read_text(encoding="utf-8")
        cabeza = html[:html.index("</head>")]
        assert '<script src="tema.js"></script>' in cabeza, pagina.name
        assert 'href="tema.css"' in cabeza, pagina.name

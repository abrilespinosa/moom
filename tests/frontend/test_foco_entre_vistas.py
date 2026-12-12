"""
Al cambiar de vista el foco pasa al título de la nueva, para que con lector
de pantalla o teclado se note el cambio (crítica de diseño 2026-12-04).
"""

import pytest

pytestmark = pytest.mark.navegador


def test_abrir_una_parada_lleva_el_foco_a_su_nombre(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        pulsarResultado();
        await esperarA(() => document.activeElement?.id === "nombre-parada-actual");

        responder({
          foco: document.activeElement.id,
          etiqueta: document.activeElement.tagName,
          texto: document.activeElement.textContent,
        });
    """)

    assert resultado["foco"] == "nombre-parada-actual"
    assert resultado["etiqueta"] == "H2"
    assert "Cibeles" in resultado["texto"]


def test_abrir_planos_lleva_el_foco_a_su_titulo(render):
    """
    Sin entrada en TITULO_DE_VISTA, el foco se quedaba en el botón de Ajustes,
    que ya no se ve.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        document.getElementById("boton-ajustes").click();
        await esperarA(() => vistaVisible() === "vista-ajustes");
        document.getElementById("boton-informacion").click();
        await esperarA(() => document.activeElement?.id === "titulo-informacion");

        responder({
          foco: document.activeElement.id,
          etiqueta: document.activeElement.tagName,
        });
    """)

    assert resultado == {"foco": "titulo-informacion", "etiqueta": "H2"}

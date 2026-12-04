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

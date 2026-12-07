"""
El chip de BiciMAD: con él puesto el mapa enseña solo las estaciones de
bicis, y ninguna parada ni línea pasa el filtro.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_el_chip_de_bicimad_deja_solo_las_bicis(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && TODAS_LAS_LINEAS.length > 0);
        const antes = bicimadDebeVerse();
        document.querySelector('[data-filtro="BICIMAD"]').click();
        responder({
          antes,
          conChip: bicimadDebeVerse(),
          paradas: TODAS_LAS_PARADAS.filter(pasaElFiltroDeModo).length,
          lineas: TODAS_LAS_LINEAS.filter(pasaElFiltroDeModo).length,
        });
    """)

    assert resultado == {"antes": True, "conChip": True, "paradas": 0, "lineas": 0}


def test_con_seis_chips_ninguna_etiqueta_se_corta_en_un_movil(render):
    """
    Con seis chips de ancho igual, «Interurbano» se cortaba a 390px. Chrome no
    baja de 500px de ventana, así que se estrecha la fila a mano: 358 es el
    ancho que le queda en un iPhone de 390 (16px de margen a cada lado).
    """
    resultado = render("""
        const fila = document.querySelector(".fila-filtros");
        fila.style.width = "358px";
        await new Promise((r) => setTimeout(r, 50));
        responder([...document.querySelectorAll("#filtros-fuente .filtro-etiqueta")]
          .filter((e) => e.scrollWidth > e.clientWidth)
          .map((e) => e.textContent));
    """, ventana=(500, 800))

    assert resultado == []

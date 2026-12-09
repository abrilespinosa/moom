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


def test_con_el_chip_el_panel_lista_las_estaciones_mas_cercanas(render):
    """
    Con el chip puesto el panel salía vacío (reportado el 2026-12-08). Ahora
    lista las estaciones por cercanía, con bicis y anclajes libres, y al
    pulsar una la abre en el mapa con su globo.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        document.querySelector('[data-filtro="BICIMAD"]').click();
        const fichas = () => [...document.querySelectorAll("#lista-resultados li:not(.grupo-resultados)")];
        await esperarA(() => fichas().length === 3);
        const leidas = fichas().map((li) => [
          li.querySelector(".titulo").textContent,
          li.querySelector(".disponibilidad-bicimad").textContent,
        ]);
        fichas()[0].querySelector("button").click();
        responder({
          encabezado: document.querySelector("#lista-resultados .grupo-resultados").textContent,
          leidas,
          globoAbierto: !!marcadoresBicimad.get("1")._globoAbierto,
          centro: mapa._centro,
        });
    """)

    assert resultado["encabezado"].startswith("Cerca del centro del mapa · Actualizado")
    assert [nombre for nombre, _ in resultado["leidas"]] == ["Sol", "Ópera", "Lejos"]
    assert resultado["leidas"][1][1] == "Fuera de servicio"
    assert resultado["globoAbierto"] is True
    assert resultado["centro"] == [40.4168, -3.7036]


def test_virtual_llena_y_sin_dato_propio_se_distinguen(render):
    """
    Lo visto en el feed real el 2026-12-09: la virtual salía como «0 bicis · 0
    anclajes» (vacía y llena a la vez), una base llena parecía no admitir la
    bici, y una estación con horas sin dato propio enseñaba sus números viejos
    como buenos.
    """
    resultado = render("""
        const base = { bicis: 5, anclajes: 3, alquila: true, devuelve: true, virtual: false, reportado: null };
        const ahora = Date.now() / 1000;
        responder({
          normal: disponibilidadBicimad(base),
          virtual: disponibilidadBicimad({ ...base, bicis: 0, anclajes: 0, virtual: true }),
          llena: disponibilidadBicimad({ ...base, anclajes: 0 }),
          llenaSinDevolver: disponibilidadBicimad({ ...base, anclajes: 0, devuelve: false }),
          vieja: disponibilidadBicimad({ ...base, reportado: ahora - 2.5 * 3600 }),
          reciente: disponibilidadBicimad({ ...base, reportado: ahora - 600 }),
        });
    """)

    assert resultado["normal"] == ["5 bicis · 3 anclajes libres"]
    assert resultado["virtual"] == ["Estación virtual, sin anclajes"]
    assert resultado["llena"] == ["5 bicis · 0 anclajes libres", "Llena: puedes dejar la bici junto a la estación"]
    # Si no admite devoluciones, decir que se puede dejar al lado sería mentir.
    assert resultado["llenaSinDevolver"] == ["5 bicis · 0 anclajes libres", "No admite devoluciones"]
    assert resultado["vieja"][-1] == "Sin dato de la estación desde hace 2 h"
    assert resultado["reciente"] == resultado["normal"]


def test_si_bicimad_deja_de_responder_la_lista_lo_dice(render):
    """
    Con datos ya cargados, un fallo dejaba la lista igual: números viejos sin
    aviso. Ahora el encabezado dice que no responde y de cuándo son.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        document.querySelector('[data-filtro="BICIMAD"]').click();
        const encabezado = () => document.querySelector("#lista-resultados .grupo-resultados").textContent;
        await esperarA(() => marcadoresBicimad.size === 3);
        bicimadFallo = true;
        bicimadActualizado = Date.now() / 1000 - 5 * 60;
        actualizarResultadosBusqueda();
        responder(encabezado());
    """)

    assert resultado == "Cerca del centro del mapa · BiciMAD no responde ahora mismo · Actualizado hace 5 min"

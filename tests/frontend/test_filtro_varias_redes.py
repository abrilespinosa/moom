"""
Varias redes a la vez en los chips (decisión de Abril, 2026-12-10): cada
toque enciende o apaga una red, «Todos» lo limpia y, con BiciMAD junto a
otras redes, sus estaciones se mezclan con las paradas en la lista.
"""

import pytest

pytestmark = pytest.mark.navegador

ESTADO_DE_LOS_CHIPS = """
    const chips = () => Object.fromEntries([...document.querySelectorAll("#filtros-fuente .filtro-boton")]
        .filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => [b.dataset.filtro, true]));
    const pulsar = (red) => document.querySelector(`.filtro-boton[data-filtro="${red}"]`).click();
    const redesQuePasan = () => [...new Set(TODAS_LAS_PARADAS.filter(pasaElFiltroDeModo).map((p) => p.fuente))].sort();
"""


def test_cada_toque_enciende_o_apaga_una_red(render):
    resultado = render(ESTADO_DE_LOS_CHIPS + """
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        pulsar("METRO"); pulsar("CERCANIAS");
        const dos = { chips: chips(), redes: redesQuePasan() };
        pulsar("METRO");
        const una = { chips: chips(), redes: redesQuePasan() };
        pulsar("CERCANIAS");
        const ninguna = chips();
        ["EMT", "CRTM", "METRO", "CERCANIAS", "BICIMAD"].forEach(pulsar);
        const todas = chips();
        pulsar("EMT"); pulsar("todos");
        responder({ dos, una, ninguna, todas, trasTodos: chips() });
    """)

    assert resultado["dos"] == {"chips": {"METRO": True, "CERCANIAS": True}, "redes": ["CERCANIAS", "METRO"]}
    assert resultado["una"] == {"chips": {"CERCANIAS": True}, "redes": ["CERCANIAS"]}
    # Quitar la última, marcarlas todas o pulsar «Todos» es volver a «Todos».
    assert resultado["ninguna"] == {"todos": True}
    assert resultado["todas"] == {"todos": True}
    assert resultado["trasTodos"] == {"todos": True}


FICHAS = """
    const fichas = () => [...document.querySelectorAll("#lista-resultados li:not(.grupo-resultados) .titulo")]
        .map((e) => e.textContent);
"""


def test_con_bicimad_y_metro_cerca_de_ti_mezcla_por_distancia(render):
    """
    Desde un punto entre la bici «Sol» y las estaciones de Chueca y Tirso de
    Molina, el orden por distancia intercala bicis y Metro: si las bicis se
    pusieran al final o al principio, no saldría este orden.
    """
    resultado = render(ESTADO_DE_LOS_CHIPS + FICHAS + """
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        ubicacionUsuario = { lat: 40.4180, lon: -3.7010 };
        pulsar("METRO"); pulsar("BICIMAD");
        await esperarA(() => fichas().includes("Sol"));
        responder({
          fichas: fichas(),
          encabezado: document.querySelector("#lista-resultados .grupo-resultados").textContent,
        });
    """)

    assert resultado["fichas"] == ["Sol", "Chueca", "Tirso de Molina", "Ópera", "Lavapies", "Lejos", "Alsacia"]
    assert resultado["encabezado"].startswith("Cerca de ti · Actualizado")


def test_al_buscar_salen_tambien_las_estaciones_de_bici(render):
    resultado = render(ESTADO_DE_LOS_CHIPS + FICHAS + """
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        pulsar("METRO");
        escribirEnBuscador("pera");
        await new Promise((r) => setTimeout(r, 100));
        const soloMetro = fichas();
        pulsar("BICIMAD");
        await esperarA(() => fichas().includes("Ópera"));
        responder({
          soloMetro,
          conBicis: fichas(),
          grupo: document.querySelector("#lista-resultados .grupo-resultados").textContent,
        });
    """)

    assert resultado["soloMetro"] == []
    assert resultado["conBicis"] == ["Ópera"]
    assert resultado["grupo"] == "Paradas"

"""
Metro Ligero en el navegador.

Viaja como fuente "METRO" con "ligero": true (ver redDe() en app.js), así que
hereda todo lo de Metro. Lo que se prueba aquí es lo que NO debe heredar o
debe verse distinto: su tesela y su nombre de red. Y que entre en el
planificador, que desde 2026-12-08 es multimodal. La estación se crea en el propio
guion para no cambiar los datos de mentira que comparten los demás tests.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_se_ve_como_metro_ligero_y_entra_en_el_planificador(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);

        const ligero = {
            id: "est_10_21", codAnden: "10_21", nombre: "Avenida de Europa",
            lat: 40.43, lon: -3.80, fuente: "METRO", ligero: true,
        };
        const metro = TODAS_LAS_PARADAS.find((p) => p.id === "est_4_323");
        TODAS_LAS_PARADAS.push(ligero);

        const fichaLigero = crearResultadoDeParada(ligero);
        const fichaMetro = crearResultadoDeParada(metro);

        redesActivas.add("METRO");
        const pasaElFiltroMetro = pasaElFiltroDeModo(ligero);
        redesActivas.clear();

        responder({
            icono: fichaLigero.querySelector("img").getAttribute("src"),
            etiqueta: fichaLigero.querySelector("button").getAttribute("aria-label"),
            iconoDelMapa: iconoNormalPara(ligero) === ICONOS.METRO_LIGERO.normal,
            rutaLigero: !!fichaLigero.querySelector(".boton-ruta"),
            rutaMetro: !!fichaMetro.querySelector(".boton-ruta"),
            enElPlanificador: estacionesPlanificables().some((p) => p.id === ligero.id),
            pasaElFiltroMetro,
        });
    """)

    assert resultado["icono"].endswith("tesela-metro-ligero.svg")
    assert "Metro Ligero" in resultado["etiqueta"]
    assert resultado["iconoDelMapa"]
    # Desde el planificador multimodal (2026-12-08) Metro Ligero entra: botón
    # de ruta y estación elegible, igual que Metro.
    assert resultado["rutaMetro"] and resultado["rutaLigero"]
    assert resultado["enElPlanificador"]
    # Decisión de la autora: sin chip propio, sale con el de Metro.
    assert resultado["pasaElFiltroMetro"]


def test_los_tiempos_de_horario_se_dicen(render):
    """La ML1 sale del horario cuando el CRTM no da sus tiempos."""
    resultado = render("""
        const tarjeta = (programado) =>
            crearTarjetaLlegada({ etiqueta: "ML1", destino: "Las Tablas", tiempos: [300], programado }).textContent;
        responder({ horario: tarjeta(true), enVivo: tarjeta(undefined) });
    """)

    assert "Según horario" in resultado["horario"]
    assert "Según horario" not in resultado["enVivo"]

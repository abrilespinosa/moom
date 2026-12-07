"""
Metro Ligero en el navegador.

Viaja como fuente "METRO" con "ligero": true (ver redDe() en app.js), así que
hereda todo lo de Metro. Lo que se prueba aquí es lo que NO debe heredar o
debe verse distinto: su tesela y su nombre de red, y que no entre en el
planificador, cuyo grafo es solo de Metro. La estación se crea en el propio
guion para no cambiar los datos de mentira que comparten los demás tests.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_se_ve_como_metro_ligero_y_no_entra_en_el_planificador(render):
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

        filtroActivo = "METRO";
        const pasaElFiltroMetro = pasaElFiltroDeModo(ligero);
        filtroActivo = "todos";

        responder({
            icono: fichaLigero.querySelector("img").getAttribute("src"),
            etiqueta: fichaLigero.querySelector("button").getAttribute("aria-label"),
            iconoDelMapa: iconoNormalPara(ligero) === ICONOS.METRO_LIGERO.normal,
            rutaLigero: !!fichaLigero.querySelector(".boton-ruta"),
            rutaMetro: !!fichaMetro.querySelector(".boton-ruta"),
            enElPlanificador: estacionesDeMetro().some((p) => p.id === ligero.id),
            pasaElFiltroMetro,
        });
    """)

    assert resultado["icono"].endswith("tesela-metro-ligero.svg")
    assert "Metro Ligero" in resultado["etiqueta"]
    assert resultado["iconoDelMapa"]
    # El planificador: ni botón de ruta ni estación elegible. La de Metro sí,
    # para que el test no pase por no pintar el botón nunca.
    assert resultado["rutaMetro"] and not resultado["rutaLigero"]
    assert not resultado["enElPlanificador"]
    # Decisión de la autora: sin chip propio, sale con el de Metro.
    assert resultado["pasaElFiltroMetro"]

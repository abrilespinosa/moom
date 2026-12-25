"""De lejos, Madrid con su mapa y el resto de España en gris (js/provincias.js)."""

import pytest

pytestmark = pytest.mark.navegador


def test_el_gris_sale_de_lejos_y_se_quita_de_cerca(render):
    resultado = render("""
        const nombres = () => nombresDelMapa.filter(({ marcador }) => mapa.hasLayer(marcador))
          .map(({ marcador }) => marcador._icono?.html.textContent ?? "?");
        const a = async (zoom) => {
          mapa._zoom = zoom;
          await actualizarProvincias();
          return { gris: mapa.hasLayer(capaProvincias), lisa: document.getElementById("mapa").classList.contains("provincias-lisas"), nombres: nombres() };
        };
        await actualizarProvincias();
        const cerca = provinciasPedidas === null;
        const lejos = await a(6), madrid = await a(8), cerquita = await a(11);
        await a(6);
        // Elegir una parada salta de golpe.
        const calle = await a(17);
        const clases = capaProvincias._dentro.map((c) => c._opciones.className);
        responder({ cerca, lejos, madrid, cerquita, calle,
          cerradas: clases.filter((c) => c === "provincia-cerrada").length,
          abiertas: clases.filter((c) => c === "provincia-abierta").length,
          huecos: capaProvincias._dentro[0]._puntos.length > 1 });
    """)

    # De cerca no se baja nada: son 164 KB que la mayoría no va a usar.
    assert resultado["cerca"]
    assert (resultado["cerradas"], resultado["abiertas"], resultado["huecos"]) == (51, 1, True)
    # Con España entera, un solo nombre; al acercarse, los que caben.
    assert resultado["lejos"] == {"gris": True, "lisa": True, "nombres": ["Madrid"]}
    assert resultado["madrid"]["gris"] and not resultado["madrid"]["lisa"]
    assert "Aranjuez" in resultado["madrid"]["nombres"]
    assert resultado["cerquita"] == resultado["calle"] == {"gris": False, "lisa": False, "nombres": []}


def test_de_lejos_las_teselas_van_sin_letras(render):
    """Con ellas, el gris cortaba los nombres del borde: «adrid», «Torrela»."""
    urls = render("responder(teselasDelMapa.map((t) => t._url));")
    assert "/voyager/" in urls[0] and "/voyager_nolabels/" in urls[1]


def test_si_no_llegan_los_contornos_el_mapa_sigue(render):
    resultado = render("""
        const deVerdad = pedirJson;
        pedirJson = () => Promise.reject(new Error("sin red"));
        mapa._zoom = 6;
        await actualizarProvincias();
        const sinRed = capaProvincias === null;
        pedirJson = deVerdad;
        await actualizarProvincias();
        responder({ sinRed, luego: mapa.hasLayer(capaProvincias) });
    """)
    assert resultado == {"sinRed": True, "luego": True}

"""
Pulsar una llegada de autobús dibuja en el mapa su ruta por las calles, en
el sentido en que viene, y volver a pulsarla la quita.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_pulsar_una_llegada_dibuja_su_ruta_en_su_sentido(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && TODAS_LAS_LINEAS.length > 0);

        // El recorrido llega con el sentido equivocado primero: si app.js
        // cogiera el primero sin mirar, dibujaría la vuelta.
        const pedirJsonDeVerdad = pedirJson;
        pedirJson = async (url) => {
          const datos = await pedirJsonDeVerdad(url);
          return url.endsWith("/linea/EMT-027")
            ? { ...datos, sentidos: [...datos.sentidos].reverse() }
            : datos;
        };

        seleccionarParada(PARADAS_POR_ID.get("72"));
        await esperarA(() => document.querySelector(".boton-llegada"));

        const boton = () => document.querySelector(".boton-llegada");
        boton().click();
        await esperarA(() => capasRutaDeLlegada.length > 0);

        const linea = capasRutaDeLlegada.find((c) => c._puntos);
        const dibujada = {
          puntos: linea._puntos,
          pulsada: boton().getAttribute("aria-pressed"),
        };

        boton().click();
        await esperarA(() => capasRutaDeLlegada.length === 0);

        responder({
          ...dibujada,
          trasQuitarla: boton().getAttribute("aria-pressed"),
        });
    """)

    # Es la forma del sentido 0 (hacia Embajadores, el que pasa por la 72).
    assert resultado["puntos"][0] == [40.41926, -3.69333]
    assert len(resultado["puntos"]) == 3
    assert resultado["pulsada"] == "true"
    assert resultado["trasQuitarla"] == "false"

"""
El globo que sale al pulsar un autobús del mapa dice cuánto falta en
minutos, como las tarjetas del panel, y no en segundos («Llega en 1530
segundos», reportado en uso real).
"""

import pytest

pytestmark = pytest.mark.navegador


def test_el_globo_del_autobus_habla_en_minutos(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        seleccionarParada(PARADAS_POR_ID.get("72"));
        await esperarA(() => marcadoresActuales.length === 2);

        responder(marcadoresActuales.map((m) => m._globo.textContent));
    """)

    # Las llegadas de mentira son de 120 y 600 segundos.
    assert resultado == [
        "Línea 27 → EMBAJADORESLlega en 2 min",
        "Línea 27 → EMBAJADORESLlega en 10 min",
    ]


def test_los_urbanos_de_fuenlabrada_salen_en_el_mapa_en_verde(render):
    """Van por la rama del interurbano, que no pinta autobuses: su GPS sí se mueve."""
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        const pedirDeVerdad = pedirJson;
        pedirJson = (url) => url.endsWith("/parada/par_8_06002")
          ? Promise.resolve({
              llegadas: [{ codLine: "9__4__058_", linea: "4", destino: "Loranca", tiempos: [new Date(Date.now() + 130000).toISOString()], programado: false }],
              autobuses: [{ line: "4", destination: "Loranca", estimateArrive: 130, lat: 40.29, lon: -3.8 }],
            })
          : pedirDeVerdad(url);
        seleccionarParada(PARADAS_POR_ID.get("par_8_06002"));
        await esperarA(() => marcadoresActuales.length === 1);
        responder({
          globo: marcadoresActuales[0]._globo.textContent,
          verde: marcadoresActuales[0]._icono.html.includes("8EBF42"),
          tarjetas: listaLlegadas.querySelectorAll(".tarjeta-bus").length,
        });
    """)
    assert resultado == {"globo": "Línea 4 → LorancaLlega en 2 min", "verde": True, "tarjetas": 1}

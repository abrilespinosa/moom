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

"""Claro, oscuro o lo que diga el sistema (tema.js)."""

import pytest

pytestmark = pytest.mark.navegador


def test_elegir_oscuro_cambia_colores_y_mapa_y_se_recuerda(render):
    resultado = render("""
        const fondo = () => getComputedStyle(document.body).backgroundColor;
        const elegir = (valor) => {
          selectorTema.value = valor;
          selectorTema.dispatchEvent(new Event("change"));
          return { fondo: fondo(), mapa: teselasDelMapa[0]._url.match(/rastertiles\\/(\\w+)/)[1],
            guardado: localStorage.getItem("moom:tema") };
        };
        const alAbrir = selectorTema.value;
        responder({ alAbrir, oscuro: elegir("oscuro"), claro: elegir("claro"), auto: elegir("auto") });
    """)

    assert resultado["alAbrir"] == "auto"
    assert resultado["oscuro"] == {"fondo": "rgb(20, 23, 28)", "mapa": "dark_all", "guardado": "oscuro"}
    assert resultado["claro"] == {"fondo": "rgb(250, 249, 247)", "mapa": "voyager", "guardado": "claro"}
    # Automático no deja nada guardado: vuelve a mandar el sistema.
    assert resultado["auto"]["guardado"] is None


def test_en_automatico_manda_el_sistema(render):
    resultado = render("""
        const real = SISTEMA_EN_OSCURO.matches;
        aplicarTema();
        responder({ real, oscuro: enOscuro() });
    """)

    assert resultado["real"] == resultado["oscuro"]

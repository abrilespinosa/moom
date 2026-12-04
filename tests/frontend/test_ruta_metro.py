"""
El planificador de Metro: «Cómo llegar en Metro».

El cálculo se prueba en tests/test_planificador_metro.py; aquí, lo que solo
se ve en el navegador: la vista, la ruta dibujada en el mapa y que se borre
al salir, y la entrada desde la ficha de una estación.
"""

import pytest

pytestmark = pytest.mark.navegador

# Las líneas de la ruta que siguen puestas en el mapa. En el Leaflet de
# mentira, una polilínea es la capa que guarda _puntos.
LINEAS_EN_MAPA = "[...mapa._capas].filter((c) => c._puntos).length"


def test_calcula_dibuja_y_borra_la_ruta_al_volver(render):
    resultado = render(f"""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && Object.keys(COLORES_LINEAS_METRO).length > 0);

        document.getElementById("boton-ruta-metro").click();
        await esperarA(() => vistaVisible() === "vista-ruta-metro");
        const alAbrir = document.activeElement.id;

        const escribir = (id, texto) => {{
            const campo = document.getElementById(id);
            campo.value = texto;
            campo.dispatchEvent(new Event("input", {{ bubbles: true }}));
        }};
        escribir("ruta-origen", "Alsacia");
        escribir("ruta-destino", "Chueca");
        await esperarA(() => document.querySelector(".ruta-minutos"));

        const primera = {{
            minutos: document.querySelector(".ruta-minutos").textContent,
            tramos: document.querySelectorAll(".ruta-paso").length,
            transbordos: document.querySelectorAll(".ruta-transbordo").length,
            avisoL3: !!document.querySelector(".ruta-nota-aviso"),
            direccion: document.querySelector(".ruta-paso small").textContent,
            lineasEnMapa: {LINEAS_EN_MAPA},
            encuadrada: !!mapa._encuadre,
            direccionUrl: location.hash,
        }};

        document.querySelectorAll(".ruta-alternativa")[1].click();
        const segunda = {{
            minutos: document.querySelector(".ruta-minutos").textContent,
            pulsada: document.querySelectorAll(".ruta-alternativa")[1].getAttribute("aria-pressed"),
            avisoL3: !!document.querySelector(".ruta-nota-aviso"),
            lineasEnMapa: {LINEAS_EN_MAPA},
        }};

        document.getElementById("boton-volver-ruta").click();
        responder({{
            alAbrir, primera, segunda,
            vistaTrasVolver: vistaVisible(),
            lineasTrasVolver: {LINEAS_EN_MAPA},
        }});
    """)

    assert resultado["alAbrir"] == "ruta-origen", "el foco tiene que ir al primer campo vacío"

    primera = resultado["primera"]
    assert primera["minutos"] == "23"
    assert (primera["tramos"], primera["transbordos"]) == (2, 1)
    assert primera["avisoL3"], "una ruta por la L3 tiene que decir que es estimada"
    assert "Cuatro Caminos" in primera["direccion"]
    assert primera["lineasEnMapa"] == 2 and primera["encuadrada"]
    assert primera["direccionUrl"] == "#/como-llegar/est_4_323/est_4_77"

    segunda = resultado["segunda"]
    assert segunda["minutos"] == "27" and segunda["pulsada"] == "true"
    assert not segunda["avisoL3"], "la alternativa no usa la L3"
    assert segunda["lineasEnMapa"] == 1, "la ruta anterior tiene que borrarse del mapa"

    assert resultado["vistaTrasVolver"] == "vista-busqueda"
    assert resultado["lineasTrasVolver"] == 0, "al salir no pueden quedar rayas en el mapa"


def test_desde_una_estacion_se_abre_con_el_origen_puesto(render):
    """
    El botón sale en Metro y no en autobús, y al pulsarlo el origen ya está
    puesto y el foco espera en el destino. Se mide si se VE el botón (caja con
    tamaño), no su atributo hidden, que el propio código acaba de escribir.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        const boton = document.getElementById("boton-ir-desde");
        const seVe = () => boton.getBoundingClientRect().height > 0;

        seleccionarParada(PARADAS_POR_ID.get("72"));
        await esperarA(() => vistaVisible() === "vista-llegadas");
        const enBus = seVe();

        seleccionarParada(PARADAS_POR_ID.get("est_4_323"));
        await esperarA(() => seVe());
        const enMetro = seVe();

        boton.click();
        await esperarA(() => vistaVisible() === "vista-ruta-metro" && document.getElementById("ruta-origen").value);

        responder({
            enBus, enMetro,
            origen: document.getElementById("ruta-origen").value,
            foco: document.activeElement.id,
            siguePidiendoLlegadas: STOP_ID_METRO !== null,
        });
    """)

    assert not resultado["enBus"], "en una parada de autobús no hay ruta de Metro que pedir"
    assert resultado["enMetro"]
    assert resultado["origen"] == "Alsacia"
    assert resultado["foco"] == "ruta-destino"
    assert not resultado["siguePidiendoLlegadas"], "la estación se suelta al entrar al planificador"

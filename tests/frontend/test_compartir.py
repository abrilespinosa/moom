"""Compartir una parada: el menú del sistema y, si no lo hay, el portapapeles."""

import pytest

pytestmark = pytest.mark.navegador

ABRIR = """
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        location.hash = "#/parada/72";
        await esperarA(() => vistaVisible() === "vista-llegadas");
        const b = document.getElementById("boton-compartir");
        const poner = (nombre, valor) => Object.defineProperty(navigator, nombre, { value: valor, configurable: true });
"""


def test_con_menu_del_sistema_se_comparte_la_direccion_de_la_parada(render):
    resultado = render(ABRIR + """
        let compartido = null;
        poner("share", async (datos) => { compartido = datos; });
        b.click();
        await esperarA(() => compartido);
        responder({ compartido, nombre: document.getElementById("nombre-parada-actual").textContent });
    """)

    assert resultado["compartido"]["url"].endswith("#/parada/72")
    assert resultado["compartido"]["title"] == resultado["nombre"] != ""


def test_sin_menu_se_copia_y_lo_dice_hasta_abrir_otra_parada(render):
    resultado = render(ABRIR + """
        let copiado = null;
        poner("share", undefined);
        poner("clipboard", { writeText: async (texto) => { copiado = texto; } });
        b.click();
        await esperarA(() => b.textContent === "Enlace copiado");
        seleccionarParada(PARADAS_POR_ID.get("est_4_323"));
        responder({ copiado, despues: b.textContent });
    """)

    assert resultado["copiado"].endswith("#/parada/72")
    assert resultado["despues"] == "Compartir parada"


def test_la_ruta_se_comparte_salvo_con_un_portal(render):
    """Un portal suele ser tu casa: ni va en el enlace ni sale el botón."""
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        const b = document.getElementById("boton-compartir-ruta");
        const seVe = () => b.getBoundingClientRect().height > 0;
        let compartido = null;
        Object.defineProperty(navigator, "share", { value: async (d) => { compartido = d; }, configurable: true });

        const estacion = (id) => ({ tipo: "estacion", parada: PARADAS_POR_ID.get(id) });
        const abrir = async (origen, destino) => {
            await abrirRutaMetro({ origen, destino });
            await esperarA(() => document.querySelector(".ruta-tarjeta"));
            return seVe();
        };
        const origen = estacion("est_4_323"), destino = estacion("cer_18001");
        const entreEstaciones = await abrir(origen, destino);
        b.click();
        await esperarA(() => compartido);

        const conPortal = await abrir(
            { tipo: "lugar", portal: true, nombre: "Calle Falsa 1", lat: 40.4168, lon: -3.7036, zona: null }, destino);
        await abrirRutaMetro({ origen });
        responder({ entreEstaciones, conPortal, sinDestino: seVe(), compartido });
    """)

    assert resultado["entreEstaciones"]
    assert resultado["compartido"]["url"].endswith("#/como-llegar/est_4_323/cer_18001")
    assert resultado["compartido"]["title"] == "Alsacia – Recoletos (Cercanías)"
    assert not resultado["conPortal"] and not resultado["sinDestino"]

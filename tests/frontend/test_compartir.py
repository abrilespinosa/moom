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

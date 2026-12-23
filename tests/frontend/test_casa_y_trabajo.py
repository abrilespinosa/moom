"""Casa y Trabajo en los campos del planificador (moom:sitios)."""

import pytest

pytestmark = pytest.mark.navegador

ABRIR = """
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        localStorage.removeItem("moom:sitios");
        location.hash = "#/como-llegar";
        await esperarA(() => vistaVisibleAhora() === "rutaMetro");
        const lista = () => [...document.querySelectorAll(".ruta-sugerencias button")];
        const boton = (texto) => lista().find((b) => b.textContent.includes(texto));
"""


def test_se_anade_casa_y_luego_sale_la_primera(render):
    resultado = render(ABRIR + """
        inputRutaDestino.focus();
        pintarSugerencias(inputRutaDestino);
        const antes = lista().map((b) => b.textContent);
        boton("Añadir casa").click();
        const pide = inputRutaDestino.placeholder;
        const portal = { tipo: "lugar", portal: true, nombre: "Calle Falsa 1", lat: 40.4, lon: -3.7, zona: null };
        elegirExtremo(inputRutaDestino, portal);
        const guardado = JSON.parse(localStorage.getItem("moom:sitios"));
        inputRutaDestino.value = "";
        pintarSugerencias(inputRutaDestino);
        responder({ antes, pide, guardado, despues: lista().map((b) => b.textContent),
          recientes: localStorage.getItem("moom:rutas-recientes") ?? "", restaurado: inputRutaDestino.placeholder });
    """)

    assert resultado["antes"][:2] == ["Añadir casa", "Añadir trabajo"]
    assert resultado["pide"] == "Añadir casa"
    assert resultado["guardado"]["casa"]["lat"] == 40.4
    assert "trabajo" not in resultado["guardado"]
    assert resultado["despues"][0].startswith("Casa") and "Calle Falsa 1" in resultado["despues"][0]
    assert resultado["restaurado"] != "Añadir casa"
    # Que Casa se guarde no puede colar el portal en las rutas recientes.
    assert "Falsa" not in resultado["recientes"]


def test_cerrar_sin_elegir_no_guarda_lo_siguiente(render):
    """Si no, la próxima dirección elegida se guardaría como tu casa."""
    resultado = render(ABRIR + """
        pintarSugerencias(inputRutaDestino);
        boton("Añadir casa").click();
        cerrarSugerencias();
        elegirExtremo(inputRutaDestino, { tipo: "lugar", nombre: "Sitio", lat: 40.4, lon: -3.7, zona: null });
        responder({ guardado: localStorage.getItem("moom:sitios") });
    """)

    assert resultado["guardado"] is None


def test_se_borra_en_ajustes(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        guardarSitio("casa", { tipo: "lugar", nombre: "Sitio", lat: 40.4, lon: -3.7 });
        botonAjustes.click();
        const visible = (id) => document.getElementById(id).getBoundingClientRect().height > 0;
        const antes = [visible("borrar-casa"), visible("borrar-trabajo")];
        document.getElementById("borrar-casa").click();
        responder({ antes, despues: visible("borrar-casa"), guardado: localStorage.getItem("moom:sitios") });
    """)

    assert resultado == {"antes": [True, False], "despues": False, "guardado": None}

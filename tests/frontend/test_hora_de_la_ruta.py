"""«Salir a las…» y «Llegar antes de…» en el planificador."""

import pytest

pytestmark = pytest.mark.navegador

ELEGIR_RUTA = """
    await esperarA(() => TODAS_LAS_PARADAS.length > 0);
    document.getElementById("boton-como-llegar").click();
    await esperarA(() => vistaVisible() === "vista-ruta-metro");
    const pedidas = () => performance.getEntriesByType("resource").map((e) => new URL(e.name)).filter((u) => u.pathname.endsWith("/ruta"));
    for (const [id, texto] of [["ruta-origen", "Alsacia"], ["ruta-destino", "Recoletos (Cercanías)"]]) {
        const campo = document.getElementById(id);
        campo.value = texto;
        campo.dispatchEvent(new Event("input", { bubbles: true }));
    }
    await esperarA(() => pedidas().length > 0);
    const cambiar = (nodo, valor) => { nodo.value = valor; nodo.dispatchEvent(new Event("change")); };
"""


def test_salir_ahora_no_manda_hora_y_llegar_antes_si(render):
    resultado = render(ELEGIR_RUTA + """
        const alPrincipio = {
            para: pedidas()[0].searchParams.get("para"),
            campoVisible: inputHoraRuta.getBoundingClientRect().height > 0,
        };
        cambiar(selectorModoHora, "llegar");
        const elegida = limitesDeHora().hasta.slice(0, 11) + "08:30"; // mañana
        cambiar(inputHoraRuta, elegida);
        await esperarA(() => pedidas().some((u) => u.searchParams.get("para") === elegida));
        const ultima = pedidas().find((u) => u.searchParams.get("para") === elegida).searchParams;
        responder({
            alPrincipio,
            campoVisible: inputHoraRuta.getBoundingClientRect().height > 0,
            llegar: ultima.get("llegar"),
        });
    """)
    assert resultado["alPrincipio"] == {"para": None, "campoVisible": False}
    assert resultado["campoVisible"] is True
    assert resultado["llegar"] == "true"


def test_una_hora_fuera_de_hoy_y_manana_se_lleva_al_limite(render):
    resultado = render("""
        selectorModoHora.value = "salir";
        inputHoraRuta.value = "2020-01-01T08:00";
        const pasada = horaElegida() === limitesDeHora().desde;
        inputHoraRuta.value = "2099-01-01T08:00";
        const lejana = horaElegida() === limitesDeHora().hasta;
        inputHoraRuta.value = limitesDeHora().hasta.slice(0, 11) + "08:30";
        responder({ pasada, lejana, segundos: segundosDeSalida() });
    """)
    assert resultado == {"pasada": True, "lejana": True, "segundos": 8 * 3600 + 30 * 60}


def test_el_filtro_de_accesibles_del_mapa_vale_en_la_ruta(render):
    resultado = render(ELEGIR_RUTA + """
        const antes = pedidas()[0].searchParams.get("accesible");
        botonAccesibles.click();
        await esperarA(() => pedidas().some((u) => u.searchParams.get("accesible") === "true"));
        await esperarA(() => resultadoRuta.textContent.includes("Solo estaciones accesibles"));
        responder({ antes });
    """)
    assert resultado == {"antes": None}


def test_se_puede_escribir_la_hora_sin_que_el_campo_se_corrija_a_medias(render):
    """Al teclear «18:30», el 1 vale por las 01:xx, que ya pasó: si el campo se
    corrige ahí, se borra lo escrito."""
    resultado = render(ELEGIR_RUTA + """
        cambiar(selectorModoHora, "salir");
        await esperarA(() => pedidas().some((u) => u.searchParams.has("para")));
        const antes = pedidas().length;
        inputHoraRuta.focus();
        const aMedias = "2020-01-01T01:30";
        for (let i = 0; i < 4; i++) cambiar(inputHoraRuta, aMedias);
        const enElMomento = pedidas().length - antes;
        await esperarA(() => pedidas().length > antes);
        const escribiendo = inputHoraRuta.value === aMedias;
        inputHoraRuta.blur();
        inputHoraRuta.dispatchEvent(new Event("blur"));
        responder({ enElMomento, escribiendo, alSalir: inputHoraRuta.value === limitesDeHora().desde });
    """)
    assert resultado == {"enElMomento": 0, "escribiendo": True, "alSalir": True}


def test_en_el_movil_el_planificador_lleva_su_boton_de_accesibles(render):
    resultado = render(ELEGIR_RUTA + """
        const boton = document.getElementById("ruta-accesibles");
        const caja = boton.getBoundingClientRect();
        const encima = document.elementFromPoint(caja.x + caja.width / 2, caja.y + caja.height / 2);
        const sePulsa = boton.contains(encima);
        const mapaALaVista = botonAccesibles.getBoundingClientRect().height > 0;
        boton.click();
        await esperarA(() => pedidas().some((u) => u.searchParams.get("accesible") === "true"));
        const estados = [boton, botonAccesibles].map((b) => b.getAttribute("aria-pressed"));
        boton.click();
        responder({ sePulsa, alto: caja.height, mapaALaVista, estados, apagado: botonAccesibles.getAttribute("aria-pressed") });
    """, ventana=(500, 800))
    assert resultado == {
        "sePulsa": True, "alto": 44, "mapaALaVista": False, "estados": ["true", "true"], "apagado": "false",
    }

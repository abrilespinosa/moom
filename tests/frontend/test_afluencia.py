"""
Afluencia (beta) en la vista de una línea de la EMT.

Orden de arriba abajo: aviso de la EMT, nota de cortes, titular con el
nivel, día, barras, sugerencia y nota. Los datos de mentira suben de 10 a
100 viajeros por autobús con umbrales 40 y 70 (conftest.AFLUENCIA_27).
"""

import pytest

pytestmark = pytest.mark.navegador

# Abre la 27, sustituye su respuesta de hoy por `datos` y despliega el bloque.
ABRIR = """
    await esperarA(() => TODAS_LAS_LINEAS.length > 0);
    escribirEnBuscador("27");
    await esperarA(() => resultados().length > 0);
    pulsarResultado();
    await esperarA(() => vistaVisible() === "vista-linea");
    const hoy = ahoraEnMadrid().fecha;
    if (typeof datos !== "undefined") {
      afluenciaCacheada.set(`EMT-027|${hoy}`, { ...datos, fecha: hoy });
    }
    const bloque = document.getElementById("afluencia-linea");
    bloque.open = true;
    await esperarA(() => document.querySelector(".afluencia-titular"));
    const texto = (sel) => document.querySelector(sel)?.textContent ?? null;
    const barra = (h) => [...document.querySelectorAll(".afluencia-barras button")][h];
"""


def test_desplegar_pinta_una_barra_por_hora_y_marca_la_actual(render):
    resultado = render(ABRIR + """
        const barras = [...document.querySelectorAll(".afluencia-barras button")];
        responder({
          visible: bloque.getBoundingClientRect().height > 0,
          barras: barras.length,
          elegidas: barras.filter((b) => b.classList.contains("elegida")).length,
          titular: texto(".afluencia-titular"),
          niveles: document.querySelectorAll(".afluencia-leyenda span").length,
          aviso: texto(".afluencia-aviso"),
        });
    """)

    assert resultado["visible"]
    assert resultado["barras"] == 31
    assert resultado["elegidas"] == 1
    assert "suele ir" in resultado["titular"]
    assert resultado["niveles"] == 3
    assert resultado["aviso"] is None


def test_tocar_una_barra_cambia_la_hora_y_propone_otra_mas_tranquila(render):
    resultado = render(ABRIR + """
        barra(5).click();
        const temprano = { titular: texto(".afluencia-titular"), sugerencia: texto(".afluencia-sugerencia") };
        barra(21).click();
        responder({
          temprano,
          titular: texto(".afluencia-titular"),
          sugerencia: texto(".afluencia-sugerencia"),
          elegida: barra(21).getAttribute("aria-pressed"),
        });
    """)

    # 5h: 25 por autobús, por debajo de 40. Es lo más bajo: nada que sugerir.
    assert resultado["temprano"]["titular"] == "A las 5:00 suele ir tranquila"
    assert resultado["temprano"]["sugerencia"] is None
    # 21h: 73, concurrida. A las 20h son 70, normal: la más cercana y más baja.
    assert resultado["titular"] == "A las 21:00 suele ir concurrida"
    assert resultado["sugerencia"] == "A las 20:00 suele ir más tranquila."
    assert resultado["elegida"] == "true"


def test_un_dia_de_cortes_avisa_antes_que_el_nivel(render):
    resultado = render(
        "const datos = { ...%s, perfil: 'evento', evento: { clave: 'orgullo', cortes: true } };"
        % _afluencia_js()
        + ABRIR
        + """
        responder({
          primero: document.getElementById("contenido-afluencia").firstElementChild.className,
          aviso: texto(".afluencia-aviso"),
          nota: texto(".afluencia-nota"),
        });
    """
    )

    assert resultado["primero"] == "afluencia-aviso"
    assert resultado["aviso"].startswith("Orgullo, día de la manifestación:")
    assert "ese mismo día en otros años" in resultado["nota"]


def test_un_aviso_de_la_emt_en_curso_gana_a_la_nota_de_cortes(render):
    resultado = render(
        "const datos = { ...%s, perfil: 'evento', evento: { clave: 'orgullo', cortes: true } };"
        % _afluencia_js()
        + """
        await esperarA(() => incidenciasCargadas);
        incidenciasCargadas.incidencias.push({
          titulo: "Desvío por el Orgullo", descripcion: "La línea 27 se desvía por Atocha.",
          estado: "en_curso",
        });
        """
        + ABRIR
        + """
        const avisos = [...document.querySelectorAll(".afluencia-aviso")].map((p) => p.textContent);
        document.querySelector(".afluencia-enlace").click();
        responder({ avisos, vista: vistaVisible() });
    """
    )

    assert len(resultado["avisos"]) == 1
    assert "avisos de la EMT" in resultado["avisos"][0]
    assert resultado["vista"] == "vista-incidencias"


def _afluencia_js():
    import json

    from tests.frontend.conftest import AFLUENCIA_27

    return json.dumps(AFLUENCIA_27)


def test_desde_una_parada_se_despliega_bajo_su_tarjeta_y_sobrevive_al_refresco(render):
    """
    El botón de cada llegada de la EMT despliega la afluencia de su línea
    debajo de esa tarjeta. Las tarjetas se rehacen cada 10 s: si la caja se
    rehiciera con ellas, se cerraría o perdería el día elegido.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && TODAS_LAS_LINEAS.length > 0);
        seleccionarParada(PARADAS_POR_ID.get("72"));
        await esperarA(() => document.querySelector(".boton-afluencia"));

        const boton = () => document.querySelector(".boton-afluencia");
        boton().click();
        await esperarA(() => document.querySelector(".caja-afluencia .afluencia-titular"));
        const caja = document.querySelector(".caja-afluencia");
        caja.querySelectorAll(".afluencia-barras button")[5].click();
        const titular = caja.querySelector(".afluencia-titular").textContent;

        await actualizarAutobuses();
        const tras = {
          misma: document.querySelector(".caja-afluencia") === caja,
          enSuTarjeta: caja.closest(".tarjeta-bus") !== null,
          titularTras: caja.querySelector(".afluencia-titular").textContent,
          alto: caja.getBoundingClientRect().height,
          abierto: boton().getAttribute("aria-expanded"),
        };

        boton().click();
        responder({
          titular,
          ...tras,
          trasCerrar: document.querySelectorAll(".caja-afluencia").length,
        });
    """)

    assert resultado["misma"] and resultado["enSuTarjeta"]
    assert resultado["alto"] > 0
    assert resultado["abierto"] == "true"
    # La hora elegida (las 5) sigue elegida tras el refresco.
    assert "5" in resultado["titular"]
    assert resultado["titularTras"] == resultado["titular"]
    assert resultado["trasCerrar"] == 0


def test_el_refresco_no_cierra_el_calendario_de_la_afluencia(render):
    """
    En el móvil el selector de fecha se cierra si el campo pierde el foco, y
    el refresco de 10 s rehacía las tarjetas y se lo quitaba: no daba tiempo a
    elegir otro día.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && TODAS_LAS_LINEAS.length > 0);
        seleccionarParada(PARADAS_POR_ID.get("72"));
        await esperarA(() => document.querySelector(".boton-afluencia"));
        document.querySelector(".boton-afluencia").click();
        await esperarA(() => document.querySelector(".caja-afluencia .afluencia-titular"));
        const campo = document.querySelector(".caja-afluencia input");
        campo.focus();
        await actualizarAutobuses();
        responder({ conFoco: document.activeElement === campo });
    """)

    assert resultado["conFoco"]

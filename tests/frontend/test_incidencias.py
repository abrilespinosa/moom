"""
Los avisos de servicio de la EMT.

Lo que más importa aquí no es que se pinten, es QUÉ se cuenta: la API devuelve
un arrastre de semanas —el día que se construyó esto, 20 de 21 ya habían
pasado— así que un contador de "21 avisos" sería ruido puro.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_el_boton_no_cuenta_los_avisos_ya_terminados(render):
    """
    Cuenta lo que está pasando y lo que va a pasar; lo terminado, no.

    Empezó contando solo los EN CURSO, y el primer día en producción eso dejó
    inalcanzable una manifestación programada que afectaba a 21 líneas: sin
    botón no había forma de abrir la lista donde estaba.
    """
    resultado = render("""
        await esperarA(() => !document.getElementById("boton-incidencias").hidden);
        const b = document.getElementById("boton-incidencias");
        responder({ oculto: b.hidden, texto: b.textContent.trim() });
    """)

    assert resultado["oculto"] is False
    # De los tres avisos de mentira de la EMT, uno está en curso y otro
    # programado; más el de línea de Renfe, en curso. El ascensor de Renfe no
    # cuenta: solo sale en la ficha de su estación.
    assert "3 avisos" in resultado["texto"]
    # El tercero de la EMT ya terminó y no se cuenta.
    assert "4" not in resultado["texto"]


def test_al_pulsarlo_se_ven_los_tres_estados(render):
    resultado = render("""
        await esperarA(() => !document.getElementById("boton-incidencias").hidden);
        document.getElementById("boton-incidencias").click();
        await esperarA(() => vistaVisible() === "vista-incidencias");

        responder({
          vista: vistaVisible(),
          titulo: document.getElementById("titulo-incidencias").textContent.trim(),
          estados: [...document.querySelectorAll(".incidencia-estado")]
                     .map((e) => e.textContent.trim()),
        });
    """)

    assert resultado["vista"] == "vista-incidencias"
    assert resultado["titulo"] == "2 avisos en curso · 1 programado"
    # Los terminados se enseñan igual: saber que ya acabó también informa.
    assert resultado["estados"] == ["En curso", "En curso", "Programada", "Ya terminada"]


def test_volver_regresa_a_donde_se_estaba(render):
    """
    Mismo criterio que el botón Volver de las llegadas: si entraste mirando una
    parada, no te devuelve al buscador y te hace buscarla otra vez.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        pulsarResultado();
        await esperarA(() => vistaVisible() === "vista-llegadas");

        await esperarA(() => !document.getElementById("boton-incidencias").hidden);
        document.getElementById("boton-incidencias").click();
        await esperarA(() => vistaVisible() === "vista-incidencias");

        document.getElementById("boton-volver-incidencias").click();
        responder(vistaVisible());
    """)

    assert resultado == "vista-llegadas"


def test_sin_avisos_en_curso_el_boton_no_se_ve(render):
    """
    Que app.js le ponga hidden no basta: la regla de style.css selecciona por
    id y eso pesa más que el [hidden] del navegador, así que display: flex
    ganaba y el botón salía igual.

    Llegó a producción tal cual: una caja naranja vacía que llevaba a una
    lista de avisos ya terminados, que es justo lo que el diseño quería
    evitar. El test anterior no podía verlo porque leía b.hidden —la
    propiedad que se acababa de escribir— en vez de mirar si se dibujaba.

    Por eso aquí se mide el elemento, no se le pregunta.
    """
    resultado = render(
        """
        const b = document.getElementById("boton-incidencias");
        b.hidden = true;
        responder({
          alto: b.getBoundingClientRect().height,
          display: getComputedStyle(b).display,
        });
        """
    )

    assert resultado["display"] == "none"
    assert resultado["alto"] == 0


def test_volver_la_primera_vez_no_deja_una_ficha_vacia(render):
    """
    Reportado en uso real: pulsar Avisos y luego Volver, RECIÉN CARGADA la
    página, dejaba una ficha de llegadas vacía. La segunda vez ya funcionaba.

    La causa era que vistaVisibleAhora() leía elemento.style.display, o sea el
    atributo EN LÍNEA, que está vacío hasta que mostrarVista() lo escribe por
    primera vez. Las vistas arrancan ocultas desde style.css, así que
    "" !== "none" daba verdadero y contestaba "llegadas" sin que hubiera
    ninguna parada abierta.

    Por eso el test NO navega antes: en cuanto se abre cualquier vista, el
    fallo desaparece. Ir directo desde la carga es la única forma de verlo.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        await esperarA(() => !document.getElementById("boton-incidencias").hidden);

        // Sin pasar por ninguna otra vista, que es cuando fallaba.
        document.getElementById("boton-incidencias").click();
        await esperarA(() => vistaVisible() === "vista-incidencias");

        document.getElementById("boton-volver-incidencias").click();
        responder(vistaVisible());
    """)

    assert resultado == "vista-busqueda"


def test_pulsar_planos_estando_ya_en_planos_no_atasca_el_volver(render):
    """
    El botón vive en el pie, así que se puede pulsar estando ya en esa vista.
    Sin guarda, vistaAntesDeInformacion pasaba a valer "informacion" y Volver
    dejaba de hacer nada: sin historial de navegador, la única salida era
    recargar la página.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);

        document.getElementById("boton-informacion").click();
        await esperarA(() => vistaVisible() === "vista-informacion");

        // Otra vez, desde dentro de la propia vista.
        document.getElementById("boton-informacion").click();
        document.getElementById("boton-volver-informacion").click();

        responder(vistaVisible());
    """)

    assert resultado == "vista-busqueda"


def test_los_avisos_de_linea_de_renfe_van_con_los_de_la_emt(render):
    """
    Opción C, elegida por la autora el 2026-12-09: los de línea de Renfe en la
    vista de avisos, con su red delante; los de estación (ascensores), no.
    """
    resultado = render("""
        await esperarA(() => !document.getElementById("boton-incidencias").hidden);
        document.getElementById("boton-incidencias").click();
        await esperarA(() => vistaVisible() === "vista-incidencias");
        responder({
          titulos: [...document.querySelectorAll(".incidencia-titulo")].map((e) => e.textContent),
          texto: document.getElementById("vista-incidencias").textContent,
        });
    """)

    assert "Cercanías C3" in resultado["titulos"]
    assert "Avería entre Atocha y Villaverde Alto." in resultado["texto"]
    assert "Ascensor" not in resultado["texto"]


def test_el_boton_va_en_ambar_si_el_aviso_de_renfe_toca_tu_linea(render):
    """
    Y por red: la C3 de Cercanías no es una línea C3 de la EMT, así que tener
    de favorita una de la EMT con ese número no lo pone en ámbar.
    """
    resultado = render("""
        // LINEAS_POR_ID se rehace al llegar /lineas: antes se perdería lo de abajo.
        await esperarA(() => TODAS_LAS_LINEAS.length > 0);
        await esperarA(() => !document.getElementById("boton-incidencias").hidden);
        const b = document.getElementById("boton-incidencias");
        LINEAS_POR_ID.set("EMT-C3", { id: "EMT-C3", numero: "C3", fuente: "EMT" });
        LINEAS_POR_ID.set("CERCANIAS-C3", { id: "CERCANIAS-C3", numero: "C3", fuente: "CERCANIAS" });

        FAVORITOS.lineas.add("EMT-C3");
        pintarBotonIncidencias();
        const conLaDeEmt = b.classList.contains("te-afecta");

        FAVORITOS.lineas.add("CERCANIAS-C3");
        pintarBotonIncidencias();
        responder({ conLaDeEmt, conLaDeCercanias: b.classList.contains("te-afecta"), texto: b.textContent });
    """)

    assert resultado["conLaDeEmt"] is False
    assert resultado["conLaDeCercanias"] is True
    assert resultado["texto"] == "1 aviso en tus líneas · C3"


def test_un_corte_de_metro_avisa_a_quien_usa_esa_linea(render):
    """Los del CRTM (Metro e interurbanos) solo traen título y enlace."""
    resultado = render("""
        await esperarA(() => TODAS_LAS_LINEAS.length > 0);
        await esperarA(() => !document.getElementById("boton-incidencias").hidden);
        const original = pedirJson;
        pedirJson = (url) => url.endsWith("/crtm/avisos")
          ? Promise.resolve({ avisos: [{ titulo: "Suspensión L10", red: "METRO", lineas: ["10"], estado: "en_curso",
              masInfo: "https://www.crtm.es/x/" }] })
          : original(url);
        LINEAS_POR_ID.set("METRO-10", { id: "METRO-10", numero: "10", fuente: "METRO" });
        FAVORITOS.lineas.add("METRO-10");
        await cargarIncidencias();
        const b = document.getElementById("boton-incidencias");
        const texto = b.textContent;
        b.click();
        await esperarA(() => vistaVisible() === "vista-incidencias");
        const ficha = [...document.querySelectorAll(".incidencia")].find((i) => i.textContent.includes("Suspensión L10"));
        responder({ texto, enlace: ficha.querySelector("a").href, etiqueta: ficha.querySelector("a").textContent });
    """)

    assert resultado["texto"] == "1 aviso en tus líneas · 10"
    assert resultado["enlace"] == "https://www.crtm.es/x/"
    assert "PDF" not in resultado["etiqueta"]

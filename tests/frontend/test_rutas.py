"""
Cada vista tiene su dirección.

Sin esto la barra de direcciones decía lo mismo en las cinco vistas, y de ahí
salían cuatro cosas a la vez: no se podía guardar una parada en marcadores ni
en la pantalla de inicio, no se podía compartir, recargar volvía al principio,
y el gesto de atrás del móvil sacaba de la aplicación entera porque no había
historial que recorrer.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_abrir_una_parada_escribe_su_direccion(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        pulsarResultado();
        await esperarA(() => vistaVisible() === "vista-llegadas");

        responder(location.hash);
    """)

    assert resultado == "#/parada/72"


def test_una_direccion_de_parada_abre_esa_parada(render):
    """
    El camino que importa: alguien pega el enlace o abre su marcador.

    Entra por seleccionarParada() y no pintando a mano, para no saltarse la
    limpieza de marcadores ni las protecciones contra respuestas que llegan
    tarde.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);

        location.hash = "#/parada/est_4_323";
        await esperarA(() => vistaVisible() === "vista-llegadas");

        responder({
          vista: vistaVisible(),
          nombre: document.getElementById("nombre-parada-actual").textContent,
        });
    """)

    assert resultado["vista"] == "vista-llegadas"
    assert "Alsacia" in resultado["nombre"]


def test_volver_devuelve_la_direccion_al_buscador(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        pulsarResultado();
        await esperarA(() => vistaVisible() === "vista-llegadas");

        document.getElementById("boton-volver").click();
        await esperarA(() => vistaVisible() === "vista-busqueda");

        responder(location.hash);
    """)

    assert resultado in ("#/", "")


def test_una_parada_que_ya_no_existe_no_rompe_nada(render):
    """
    Un volcado GTFS nuevo puede renumerar una parada, así que un enlace
    guardado hace meses puede apuntar a algo que ya no está. Eso no es culpa
    de quien lo guardó: se abre el buscador y ya, sin error en pantalla.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);

        location.hash = "#/parada/no-existe-esta-parada";
        await esperarA(() => vistaVisible() === "vista-busqueda", 4000);

        responder({
          vista: vistaVisible(),
          aviso: document.getElementById("aviso-conexion").hidden,
        });
    """)

    assert resultado["vista"] == "vista-busqueda"
    assert resultado["aviso"] is True, "no debe salir el aviso de conexión"


def test_volver_de_ajustes_y_planos_conserva_la_direccion_de_la_parada(render):
    """
    Los Volver de Ajustes y Planos escribían siempre «#/», así que al regresar
    a la parada la URL dejaba de ser la suya y recargar te sacaba de ella.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        pulsarResultado();
        await esperarA(() => vistaVisible() === "vista-llegadas");
        const deLaParada = location.hash;

        document.getElementById("boton-ajustes").click();
        await esperarA(() => vistaVisible() === "vista-ajustes");
        document.getElementById("boton-informacion").click();
        await esperarA(() => vistaVisible() === "vista-informacion");
        document.getElementById("boton-volver-informacion").click();
        await esperarA(() => vistaVisible() === "vista-ajustes");
        const trasPlanos = location.hash;
        document.getElementById("boton-volver-ajustes").click();
        await esperarA(() => vistaVisible() === "vista-llegadas");

        responder({ deLaParada, trasPlanos, alVolver: location.hash });
    """)

    assert resultado["deLaParada"].startswith("#/parada/")
    assert resultado["trasPlanos"] == "#/ajustes"
    assert resultado["alVolver"] == resultado["deLaParada"]


# Como llegan los datos con la red lenta: primero las paradas de alrededor
# (o ninguna), y al rato el resto. `faltan` es lo que tarda; `enlace`, lo que
# se abre mientras. Devuelve también si la vista se abrió antes de tiempo.
CON_DATOS_LENTOS = """
    await esperarA(() => callejeroCompleto && LINEAS_POR_ID.size > 0 && incidenciasCargadas);
    const errores = [];
    addEventListener("unhandledrejection", (e) => errores.push(String(e.reason)));
    const [paradas, lineas, avisos] = [PARADAS_POR_ID, LINEAS_POR_ID, incidenciasCargadas];
    PARADAS_POR_ID = new Map([["est_4_323", paradas.get("est_4_323")]]);
    callejeroCompleto = false;
    LINEAS_POR_ID = new Map();
    incidenciasCargadas = null;
    const llegaTodo = () => {
      [PARADAS_POR_ID, LINEAS_POR_ID, incidenciasCargadas] = [paradas, lineas, avisos];
      callejeroCompleto = true;
    };
    const pausa = (ms) => new Promise((listo) => setTimeout(listo, ms));
"""


@pytest.mark.parametrize("enlace, vista", [
    ("#/parada/72", "vista-llegadas"), ("#/linea/EMT-027", "vista-linea"), ("#/avisos", "vista-incidencias"),
])
def test_un_enlace_espera_a_sus_datos(render, enlace, vista):
    """Con los datos a medias se rendía y abría el buscador."""
    resultado = render(CON_DATOS_LENTOS + f"""
        location.hash = "{enlace}";
        await pausa(1000);
        llegaTodo();
        await esperarA(() => vistaVisible() === "{vista}", 3000);
        responder({{ vista: vistaVisible(), errores }});
    """)
    assert resultado == {"vista": vista, "errores": []}


def test_si_te_vas_mientras_carga_el_enlace_ya_no_manda(render):
    resultado = render(CON_DATOS_LENTOS + """
        location.hash = "#/parada/72";
        await pausa(500);
        location.hash = "#/ajustes";
        await pausa(500);
        llegaTodo();
        await pausa(1000);
        responder(vistaVisible());
    """)
    assert resultado == "vista-ajustes"


def test_un_enlace_mal_codificado_abre_el_buscador(render):
    resultado = render(CON_DATOS_LENTOS + """
        llegaTodo();
        location.hash = "#/ajustes";
        await esperarA(() => vistaVisible() === "vista-ajustes");
        location.hash = "#/parada/%E0%A4%A";
        await esperarA(() => vistaVisible() === "vista-busqueda", 3000);
        responder({ vista: vistaVisible(), errores });
    """)
    assert resultado == {"vista": "vista-busqueda", "errores": []}

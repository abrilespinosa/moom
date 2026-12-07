"""
Qué pasa cuando el backend falla, y los favoritos.

Los dos son casos que no se ven abriendo la página un momento: uno solo
aparece cuando algo va mal, y el otro solo después de haber usado la
aplicación antes.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_un_fallo_del_backend_se_avisa_en_el_panel(render):
    """
    El backend de mentira solo conoce la parada 72. Al pedir la 270 responde
    404, y ahí está lo importante: fetch NO lanza excepción ante un 4xx o 5xx,
    solo si la petición no llega a completarse. Sin la comprobación de
    pedirJson(), ese 404 seguía su camino y se leía como una respuesta vacía
    legítima ("no hay autobuses ahora mismo"), que es lo contrario de lo que
    ha pasado.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("atocha");
        await esperarA(() => resultados().length > 0);

        pulsarResultado();

        const aviso = document.getElementById("aviso-conexion");
        await esperarA(() => !aviso.hidden);

        responder({ visible: !aviso.hidden, texto: aviso.textContent.trim() });
    """)

    assert resultado["visible"], "el aviso de conexión debería aparecer"
    assert resultado["texto"], "el aviso no puede salir vacío"


def test_sin_fallos_el_aviso_no_aparece(render):
    """
    La otra mitad: un aviso que estuviera siempre visible no avisaría de nada.
    La parada 72 sí la conoce el backend de mentira.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        pulsarResultado();
        await esperarA(() => vistaVisible() === "vista-llegadas");
        await esperarA(() => document.querySelectorAll("#lista-llegadas li").length > 0);

        responder({
          avisoOculto: document.getElementById("aviso-conexion").hidden,
          llegadas: document.querySelectorAll("#lista-llegadas li").length,
        });
    """)

    assert resultado["avisoOculto"] is True
    assert resultado["llegadas"] > 0


def test_una_parada_marcada_como_favorita_se_guarda_y_se_relee(render):
    """
    Se guardan SOLO ids, porque los nombres y las coordenadas cambian con cada
    volcado GTFS. Este test fija las dos mitades: que la estrella escribe en
    localStorage, y que con el buscador vacío eso se vuelve a pintar.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        resultados()[0].querySelector(".boton-favorito").click();

        // Con el buscador vacío, la lista pasa a enseñar los favoritos.
        escribirEnBuscador("");
        await esperarA(() => resultados().length > 0);

        responder({
          guardado: JSON.parse(localStorage.getItem("moom:favoritos")),
          enPantalla: [...document.querySelectorAll("#lista-resultados li")]
                        .map((li) => li.textContent.trim()),
        });
    """)

    assert resultado["guardado"]["paradas"] == ["72"], resultado["guardado"]
    assert any("Favoritos" in texto for texto in resultado["enPantalla"])
    assert any("Cibeles" in texto for texto in resultado["enPantalla"])


def test_un_favorito_que_ya_no_existe_se_omite_sin_romper_nada(render):
    """
    Los ids que desaparecen de un volcado a otro no se borran de localStorage
    a propósito (podrían volver), así que hay que saber ignorarlos al pintar.
    Sin esto, un id viejo dejaba la lista de favoritos entera sin dibujar.
    """
    resultado = render("""
        // Primero las paradas: los favoritos se resuelven contra
        // PARADAS_POR_ID, y si todavía está vacío se descartan los dos ids y
        // el test no probaría nada.
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);

        localStorage.setItem(
          "moom:favoritos",
          JSON.stringify({ paradas: ["72", "parada-que-ya-no-existe"], lineas: [] })
        );
        cargarFavoritos();
        actualizarResultadosBusqueda();
        await esperarA(() => resultados().length > 0);

        responder([...document.querySelectorAll("#lista-resultados li")]
                    .map((li) => li.textContent.trim()));
    """)

    assert any("Cibeles" in texto for texto in resultado), resultado
    assert not any("ya-no-existe" in texto for texto in resultado), resultado


def test_marcar_favorito_desde_la_parada_y_volver_lo_muestra(render):
    """
    Reportado en uso real: se guardaba una parada en favoritos desde su propia
    ficha, se pulsaba Volver, y no aparecía en la lista hasta recargar.

    Eran dos fallos a la vez. El botón Volver no repintaba nunca, y la
    estrella solo repintaba si `vistaBusqueda.style.display !== "none"` —el
    estilo EN LÍNEA otra vez—, que estando en la vista de llegadas es falso.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        pulsarResultado();
        await esperarA(() => vistaVisible() === "vista-llegadas");

        // La estrella de la ficha de la parada, no la de la lista.
        document.getElementById("boton-favorito-parada").click();

        document.getElementById("boton-volver").click();
        await esperarA(() => vistaVisible() === "vista-busqueda");

        // Se mira el ENCABEZADO del grupo, no si "Cibeles" está en la lista.
        // Consultar una parada la mete además en Recientes, así que el nombre
        // aparece igual aunque los favoritos no se hayan repintado: buscarlo
        // hacía que el test pasara con el fallo puesto.
        responder({
          guardado: JSON.parse(localStorage.getItem("moom:favoritos")).paradas,
          grupos: [...document.querySelectorAll("#lista-resultados li.grupo-resultados")]
                    .map((li) => li.textContent.trim()),
        });
    """)

    assert "72" in resultado["guardado"], "no llegó a guardarse"
    assert "Favoritos" in resultado["grupos"], (
        f"guardada pero el grupo no se pintó al volver: {resultado['grupos']}"
    )


def test_una_linea_favorita_sube_arriba_dentro_de_su_parada(render):
    """
    La estrella de una tarjeta de llegada marca esa línea EN ESA PARADA, y sus
    llegadas salen las primeras aunque tarden más que las demás.

    Las llegadas se pintan a mano con pintarLlegadasAgrupadas: el backend de
    mentira solo trae la 27, y con una sola línea el orden no distingue nada.
    La 5 llega antes, así que sin la reordenación la 27 quedaría segunda.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        pulsarResultado();
        await esperarA(() => vistaVisible() === "vista-llegadas");

        const en = (s) => new Date(Date.now() + s * 1000).toISOString();
        const grupos = [
          { linea: "5", codLine: "x5", destino: "Callao", tiempos: [en(60)] },
          { linea: "27", codLine: "x27", destino: "Embajadores", tiempos: [en(300)] },
        ];
        const orden = () => [...document.querySelectorAll("#lista-llegadas > li")]
                              .map((li) => li.dataset.linea);

        pintarLlegadasAgrupadas(grupos, "vacío", null);
        const antes = orden();

        document.querySelector('#lista-llegadas > li[data-linea="27"] .estrella-llegada').click();
        const alPulsar = orden();

        // El siguiente refresco tiene que respetarla también.
        pintarLlegadasAgrupadas(grupos, "vacío", null);

        responder({
          antes, alPulsar, trasRefresco: orden(),
          guardado: JSON.parse(localStorage.getItem("moom:favoritos")).lineasEnParada,
        });
    """)

    assert resultado["antes"] == ["5", "27"], resultado
    assert resultado["alPulsar"] == ["27", "5"], resultado
    assert resultado["trasRefresco"] == ["27", "5"], resultado
    assert resultado["guardado"] == ["72|27"], resultado

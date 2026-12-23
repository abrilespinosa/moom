"""
La hoja inferior del móvil. Cada test fija una ventana de teléfono en
vertical (MOVIL): sin ella, en el Linux de CI Chrome abre a 800×600, que ya es
escritorio, y la banda deja de ser un tirador. Pasó en el primer PR.
"""

import pytest

pytestmark = pytest.mark.navegador

# 500 y no 390: Chrome en macOS no baja de 500px de ancho (ver CLAUDE.md).
MOVIL = (500, 800)

GESTO = """
    const cabecera = document.getElementById("panel-header");
    const r = cabecera.getBoundingClientRect();
    const x = r.left + 60, y = r.top + 10;
    const puntero = (tipo, dy, objetivo = cabecera) => objetivo.dispatchEvent(
      new PointerEvent(tipo, { bubbles: true, pointerId: 1, clientX: x, clientY: y + dy })
    );
    // setPointerCapture exige un puntero activo de verdad; uno sintético no lo es.
    cabecera.setPointerCapture = () => {};
    cabecera.releasePointerCapture = () => {};
    // Los gestos sintéticos van seguidos, sin un fotograma entre medias: con la
    // transición puesta, el siguiente agarraría la hoja donde se VE (aún en el
    // sitio de antes), que es lo correcto para un dedo pero no lo que se prueba.
    panel.style.transition = "none";
"""


def test_arrastrar_despliega_y_el_click_de_despues_no_lo_deshace(render):
    resultado = render(GESTO + """
        const inicial = posicionHoja;
        puntero("pointerdown", 0);
        puntero("pointermove", -150);
        puntero("pointerup", -150);
        cabecera.click();  // el click que el navegador manda tras soltar
        const trasSubir = posicionHoja;

        puntero("pointerdown", 0);
        puntero("pointermove", 150);
        puntero("pointerup", 150);
        // Esta vez sin click: el toque siguiente tiene que seguir alternando.
        const trasBajar = posicionHoja;
        puntero("pointerdown", 0);
        puntero("pointerup", 0);
        cabecera.click();
        responder({ inicial, trasSubir, trasBajar, trasToque: posicionHoja });
    """, ventana=MOVIL)

    assert resultado == {
        "inicial": "recogida", "trasSubir": "desplegada", "trasBajar": "recogida",
        "trasToque": "desplegada",
    }


def test_tocar_el_engranaje_no_mueve_la_hoja(render):
    resultado = render(GESTO + """
        const selector = document.getElementById("boton-ajustes");
        puntero("pointerdown", 0, selector);
        puntero("pointerup", 0, selector);
        selector.click();
        responder({ desplegada: posicionHoja, arrastrando: panel.classList.contains("arrastrando") });
    """, ventana=MOVIL)

    assert resultado == {"desplegada": "recogida", "arrastrando": False}


def test_un_gesto_cancelado_no_deja_la_hoja_a_medias(render):
    resultado = render(GESTO + """
        puntero("pointerdown", 0);
        puntero("pointermove", -100);
        puntero("pointercancel", -100);
        const tras = { arrastrando: panel.classList.contains("arrastrando"), desplegada: posicionHoja };
        cabecera.click();
        responder({ ...tras, trasToque: posicionHoja });
    """, ventana=MOVIL)

    assert resultado == {"arrastrando": False, "desplegada": "recogida", "trasToque": "desplegada"}


def test_con_la_hoja_desplegada_la_banda_se_queda_en_la_raya(render):
    resultado = render(GESTO + """
        const alto = () => Math.round(cabecera.getBoundingClientRect().height);
        const logo = () => document.querySelector("#panel-header h1").getBoundingClientRect().width;
        const recogida = { alto: alto(), logo: logo() };
        fijarEstadoHoja("desplegada");
        const desplegada = { alto: alto(), logo: logo() };
        fijarEstadoHoja("recogida");
        responder({ recogida, desplegada, otraVez: alto() });
    """, ventana=MOVIL)

    assert resultado["desplegada"]["alto"] < resultado["recogida"]["alto"] - 20
    assert resultado["desplegada"]["logo"] <= 1
    assert resultado["otraVez"] == resultado["recogida"]["alto"]


def test_bajar_desde_la_recogida_deja_solo_la_banda_y_un_toque_la_recupera(render):
    """
    La posición mínima: el mapa casi entero y la banda naranja a la vista,
    entera dentro de la pantalla, para poder volver a subirla.
    """
    resultado = render(GESTO + """
        puntero("pointerdown", 0);
        puntero("pointermove", 100);
        puntero("pointerup", 100);
        const tras = posicionHoja;
        panel.style.transition = "none";
        fijarEstadoHoja(posicionHoja);  // recoloca sin animación para medir
        const banda = cabecera.getBoundingClientRect();
        const ubicacion = document.getElementById("boton-ubicacion").getBoundingClientRect();
        const medidas = {
          bandaDentro: banda.top >= 0 && banda.bottom <= innerHeight + 1,
          asomaPoco: innerHeight - banda.top < 120,
          ubicacionEncima: ubicacion.bottom <= banda.top,
        };
        puntero("pointerdown", 0);
        puntero("pointerup", 0);
        cabecera.click();
        responder({ tras, ...medidas, trasToque: posicionHoja });
    """, ventana=MOVIL)

    assert resultado == {
        "tras": "minima", "bandaDentro": True, "asomaPoco": True,
        "ubicacionEncima": True, "trasToque": "recogida",
    }


def test_un_arrastre_largo_desde_arriba_llega_hasta_abajo(render):
    resultado = render(GESTO + """
        fijarEstadoHoja("desplegada");
        puntero("pointerdown", 0);
        puntero("pointermove", 2000);
        puntero("pointerup", 2000);
        responder({ posicion: posicionHoja });
    """, ventana=MOVIL)

    assert resultado == {"posicion": "minima"}


# Toques sintéticos sobre la lista: Chrome sí deja construir Touch y
# TouchEvent, y el manejador solo lee clientX/clientY.
TOQUE = """
    panel.style.transition = "none";  // ver GESTO
    const lista = document.getElementById("vista-busqueda");
    const r = lista.getBoundingClientRect();
    const x = r.left + 60, y = r.top + 40;
    const toque = (tipo, dy, dx = 0) => {
      const t = new Touch({ identifier: 1, target: lista, clientX: x + dx, clientY: y + dy });
      const enCurso = tipo === "touchend" ? [] : [t];
      const ev = new TouchEvent(tipo, {
        bubbles: true, cancelable: true, touches: enCurso, targetTouches: enCurso, changedTouches: [t],
      });
      lista.dispatchEvent(ev);
      return ev.defaultPrevented;
    };
    const gesto = (dy, dx = 0) => {
      toque("touchstart", 0);
      const cogido = toque("touchmove", dy, dx);
      toque("touchend", dy, dx);
      return cogido;
    };
"""


def test_deslizar_sobre_la_lista_mueve_la_hoja(render):
    resultado = render(TOQUE + """
        const subeHoja = gesto(-150);
        const trasSubir = posicionHoja;
        const scrollDesplegada = gesto(-150);  // desplegada, arriba es scroll
        const trasScroll = posicionHoja;
        const bajaHoja = gesto(150);
        const trasBajar = posicionHoja;
        const horizontal = gesto(-20, -150);  // filas de chips
        responder({ subeHoja, trasSubir, scrollDesplegada, trasScroll, bajaHoja, trasBajar,
                    horizontal, trasHorizontal: posicionHoja });
    """, ventana=MOVIL)

    assert resultado == {
        "subeHoja": True, "trasSubir": "desplegada",
        "scrollDesplegada": False, "trasScroll": "desplegada",
        "bajaHoja": True, "trasBajar": "recogida",
        "horizontal": False, "trasHorizontal": "recogida",
    }


def test_con_la_lista_bajada_deslizar_abajo_es_scroll_y_no_hoja(render):
    resultado = render(TOQUE + """
        fijarEstadoHoja("desplegada");
        panel.scrollTop = 0;
        const relleno = document.createElement("div");
        relleno.style.height = "3000px";
        lista.appendChild(relleno);
        panel.scrollTop = 200;
        const scrollHabia = panel.scrollTop > 0;
        const cogido = gesto(150);
        responder({ scrollHabia, cogido, posicion: posicionHoja });
    """, ventana=MOVIL)

    assert resultado == {"scrollHabia": True, "cogido": False, "posicion": "desplegada"}


def test_el_engranaje_se_ve_con_la_hoja_recogida_y_minima(render):
    """
    Ajustes (idioma, planos, privacidad) se abre desde la banda. Con la hoja
    recogida o en la mínima la banda está entera a la vista, y el engranaje
    con ella; desplegada se reduce a la raya y se oculta, como antes el idioma.
    """
    resultado = render("""
        panel.style.transition = "none";
        const boton = document.getElementById("boton-ajustes");
        const pulsable = () => {
          const b = boton.getBoundingClientRect();
          const enMedio = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
          return b.height >= 44 && boton.contains(enMedio);
        };
        const medidas = {};
        for (const posicion of ["minima", "recogida", "desplegada"]) {
          fijarEstadoHoja(posicion);
          medidas[posicion] = pulsable();
        }
        responder(medidas);
    """, ventana=MOVIL)

    assert resultado == {"minima": True, "recogida": True, "desplegada": False}


def test_con_la_hoja_desplegada_el_boton_de_ubicacion_sigue_a_la_vista(render):
    """
    Iba pegado encima de la hoja recogida, y al desplegarla quedaba tapado
    (reportado el 2026-12-08). En la búsqueda cuelga del buscador; en las
    otras vistas vuelve a flotar sobre el mapa. Desde el 2026-12-09 el de
    accesibilidad va con él.

    Desde el 2026-12-10 (#77) la hoja desplegada SÍ los oculta, en la búsqueda
    también (lo vigila test_con_la_hoja_desplegada_no_hay_botones_del_mapa_encima).
    Este test seguía diciendo True porque el fundido de ocultar no avanzaba en
    headless; con la transición apagada se ve el estado real.
    """
    resultado = render("""
        panel.style.transition = "none";
        // Su fundido al volver a verse no avanza en headless (ver CLAUDE.md).
        document.getElementById("controles-mapa").style.transition = "none";
        // Los dos botones del mapa van juntos: ubicación y accesibilidad.
        const botones = ["boton-ubicacion", "filtro-accesibles"].map((id) => document.getElementById(id));
        const aLaVista = () => botones.every((boton) => {
          const b = boton.getBoundingClientRect();
          const enMedio = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
          return b.height > 0 && boton.contains(enMedio);
        });
        const medidas = {};
        for (const posicion of ["minima", "recogida", "desplegada"]) {
          fijarEstadoHoja(posicion);
          medidas[posicion] = aLaVista();
        }
        mostrarVista("informacion");
        fijarEstadoHoja("recogida");
        medidas.fueraDeLaBusqueda = aLaVista() && document.getElementById("controles-mapa").parentElement === document.body;
        responder(medidas);
    """, ventana=MOVIL)

    assert resultado == {
        "minima": True, "recogida": True, "desplegada": False, "fueraDeLaBusqueda": True,
    }


def test_en_movil_las_entradas_de_ajustes_se_pulsan_bien(render):
    """
    Sustituyen al pie, que medía 44px de alto por entrada: no pueden bajar de
    ahí, que es la zona pulsable mínima.
    """
    resultado = render("""
        // Con Casa y Trabajo guardados, que añaden sus dos filas de borrar.
        guardarSitio("casa", { tipo: "lugar", nombre: "A", lat: 40.4, lon: -3.7 });
        guardarSitio("trabajo", { tipo: "lugar", nombre: "B", lat: 40.4, lon: -3.7 });
        document.getElementById("boton-ajustes").click();
        await esperarA(() => vistaVisible() === "vista-ajustes");
        responder([...document.querySelectorAll("#vista-ajustes .ajuste")]
                    .map((e) => e.getBoundingClientRect().height >= 44));
    """, ventana=MOVIL)

    assert len(resultado) >= 3 and all(resultado)


def test_al_arrancar_y_al_cambiar_de_vista_la_hoja_se_recoloca(render):
    """
    Al volver de unas llegadas (recogida más alta) a otra vista, la hoja
    tiene que bajar a su altura y dejar ver el botón de ubicación.
    """
    resultado = render("""
        panel.style.transition = "none";
        mostrarVista("llegadas");
        fijarEstadoHoja("recogida");  // lo que hace seleccionarParada
        mostrarVista("informacion");
        const ubicacion = document.getElementById("boton-ubicacion").getBoundingClientRect();
        responder({ ubicacionFuera: ubicacion.bottom <= panel.getBoundingClientRect().top });
    """, ventana=MOVIL)

    assert resultado == {"ubicacionFuera": True}


def test_en_movil_las_fichas_se_pulsan_enteras(render):
    """
    El botón de cada ficha medía 38px dentro de una ficha de 62: tocar su
    borde no hacía nada. Y los botones de sentido medían 31px.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_LINEAS.length > 0);
        fijarEstadoHoja("desplegada");
        panel.style.transition = "none";
        escribirEnBuscador("27");
        await esperarA(() => resultados().length > 0);
        const ficha = resultados()[0].getBoundingClientRect();
        const tocado = document.elementFromPoint(ficha.left + 30, ficha.top + 3);
        const bordePulsable = tocado?.closest(".resultado-principal") !== null;
        pulsarResultado(0);
        await esperarA(() => document.querySelector(".boton-sentido"));
        responder({
          bordePulsable,
          sentido: document.querySelector(".boton-sentido").getBoundingClientRect().height >= 44,
        });
    """, ventana=MOVIL)

    assert resultado == {"bordePulsable": True, "sentido": True}


def test_con_la_hoja_desplegada_no_hay_botones_del_mapa_encima(render):
    """
    Desplegada, el borde de la hoja sube hasta el zoom y los botones de
    ubicación y accesibilidad, que se montaban encima del panel (reportado el
    2026-12-10). Se ocultan ahí y vuelven al recogerla. Se mide lo que se ve
    (visibility calculada y si pisan la hoja), no la clase.
    """
    resultado = render("""
        // leaflet_falso.js no dibuja el zoom: uno de mentira en su sitio
        // (arriba a la izquierda), para probar la regla CSS que lo oculta.
        const zoom = Object.assign(document.createElement("div"), { className: "leaflet-control-zoom" });
        Object.assign(zoom.style, { position: "fixed", top: "74px", left: "10px", width: "34px", height: "80px" });
        document.body.append(zoom);
        document.querySelectorAll(".leaflet-control-zoom, #controles-mapa, #panel")
            .forEach((e) => (e.style.transition = "none"));
        const tapa = () => {
            const borde = document.getElementById("panel").getBoundingClientRect().top;
            return [".leaflet-control-zoom", "#controles-mapa"].filter((sel) => {
                const e = document.querySelector(sel);
                return getComputedStyle(e).visibility === "visible" && e.getBoundingClientRect().bottom > borde;
            });
        };
        const visibles = () => [".leaflet-control-zoom", "#controles-mapa"]
            .filter((sel) => getComputedStyle(document.querySelector(sel)).visibility === "visible");
        fijarEstadoHoja("desplegada");
        const desplegada = { encima: tapa(), visibles: visibles() };
        fijarEstadoHoja("recogida");
        responder({ desplegada, recogida: { encima: tapa(), visibles: visibles() } });
    """, ventana=MOVIL)

    assert resultado["desplegada"] == {"encima": [], "visibles": []}
    assert resultado["recogida"] == {"encima": [], "visibles": [".leaflet-control-zoom", "#controles-mapa"]}


# Reloj de mentira para la velocidad del gesto: los eventos sintéticos salen
# todos en el mismo milisegundo.
RELOJ = """
    let ms = 0;
    performance.now = () => ms;
"""


def test_un_golpe_rapido_da_un_paso_y_el_mismo_recorrido_lento_no(render):
    resultado = render(GESTO + RELOJ + """
        const gesto = (duracion) => {
          fijarEstadoHoja("recogida");
          ms += 1000;
          puntero("pointerdown", 0);
          ms += duracion; puntero("pointermove", -40);
          ms += 10; puntero("pointerup", -40);
          return posicionHoja;
        };
        responder({ rapido: gesto(20), lento: gesto(800) });
    """, ventana=MOVIL)

    assert resultado == {"rapido": "desplegada", "lento": "recogida"}


def test_agarrar_la_hoja_en_marcha_no_la_hace_saltar(render):
    """
    Con la transición en curso, el transform en línea ya dice el destino; el
    arrastre tiene que empezar desde donde se ve. En headless las transiciones
    no avanzan, así que lo que se ve es el punto de partida (la recogida).
    """
    resultado = render(GESTO + """
        panel.style.transition = "";
        await esperarA(() => true);
        const recogida = desplazamientoDe("recogida");
        fijarEstadoHoja("desplegada");
        puntero("pointerdown", 0);
        puntero("pointermove", 0);
        const visto = new DOMMatrixReadOnly(panel.style.transform).m42;
        responder({ salto: Math.round(Math.abs(visto - recogida)) });
    """, ventana=MOVIL)

    assert resultado == {"salto": 0}


def test_pasado_el_tope_la_hoja_se_estira_poco_y_vuelve(render):
    resultado = render(GESTO + """
        fijarEstadoHoja("desplegada");
        puntero("pointerdown", 0);
        puntero("pointermove", -300);
        const estirada = new DOMMatrixReadOnly(panel.style.transform).m42;
        puntero("pointerup", -300);
        responder({
          estiraAlgo: estirada < -5,
          pocoYAcotado: estirada >= -ESTIRON_MAXIMO,
          vuelve: new DOMMatrixReadOnly(panel.style.transform).m42,
          posicion: posicionHoja,
        });
    """, ventana=MOVIL)

    assert resultado == {"estiraAlgo": True, "pocoYAcotado": True, "vuelve": 0, "posicion": "desplegada"}


def test_un_segundo_dedo_en_la_banda_no_reinicia_el_arrastre(render):
    resultado = render(GESTO + """
        puntero("pointerdown", 0);
        puntero("pointermove", -50);
        const antes = panel.style.transform;
        puntero("pointerdown", -200);  // otro dedo, más arriba
        puntero("pointermove", -50);
        responder({ igual: panel.style.transform === antes });
    """, ventana=MOVIL)

    assert resultado == {"igual": True}


def test_la_banda_se_reduce_al_llegar_arriba_y_no_al_salir(render):
    resultado = render(GESTO + """
        panel.style.transition = "";
        await esperarA(() => true);
        fijarEstadoHoja("desplegada");
        const alSalir = panel.classList.contains("desplegada");
        await esperarA(() => panel.classList.contains("desplegada"));
        fijarEstadoHoja("recogida");
        responder({ alSalir, alBajarSeQuitaYa: !panel.classList.contains("desplegada") });
    """, ventana=MOVIL)

    assert resultado == {"alSalir": False, "alBajarSeQuitaYa": True}


def test_en_la_minima_los_botones_bajan_con_transform(render):
    resultado = render("""
        panel.style.transition = "none";
        mostrarVista("informacion");
        const controles = document.getElementById("controles-mapa");
        controles.style.transition = "none";
        const bottomCss = getComputedStyle(controles).bottom;
        fijarEstadoHoja("minima");
        const enMinima = {
          bottom: getComputedStyle(controles).bottom === bottomCss,
          baja: new DOMMatrixReadOnly(getComputedStyle(controles).transform).m42 > 0,
        };
        fijarEstadoHoja("recogida");
        responder({ ...enMinima, vuelve: new DOMMatrixReadOnly(getComputedStyle(controles).transform).m42 });
    """, ventana=MOVIL)

    assert resultado == {"bottom": True, "baja": True, "vuelve": 0}

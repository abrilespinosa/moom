"""
El planificador: «Cómo llegar», en Metro, Metro Ligero y Cercanías.

El cálculo se prueba en tests/test_raptor.py y tests/test_ruta.py; aquí, lo
que solo se ve en el navegador: la entrada junto al buscador, las tarjetas
que se despliegan, el aviso mientras llegan las rutas completas y que la
mejor pase arriba, «Sal a la calle» solo cuando toca, la ruta en el mapa y
que se borre al salir, y la entrada desde la ficha de una estación.
"""

import pytest

pytestmark = pytest.mark.navegador

# Las líneas de la ruta que siguen puestas en el mapa. En el Leaflet de
# mentira, una polilínea es la capa que guarda _puntos.
LINEAS_EN_MAPA = "[...mapa._capas].filter((c) => c._puntos).length"


def test_rapidas_primero_luego_la_mejor_arriba_y_se_borra_al_volver(render):
    resultado = render(f"""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);

        document.getElementById("boton-como-llegar").click();
        await esperarA(() => vistaVisible() === "vista-ruta-metro");
        const alAbrir = document.activeElement.id;

        const escribir = (id, texto) => {{
            const campo = document.getElementById(id);
            campo.value = texto;
            campo.dispatchEvent(new Event("input", {{ bubbles: true }}));
        }};
        // Las rápidas, con el aviso de que faltan trenes en vivo. Se miran con
        // un observador y no esperando: con el tiempo virtual de Chrome, las
        // completas llegan antes de la siguiente comprobación de esperarA.
        let rapidas = null;
        new MutationObserver(() => {{
            if (!rapidas && document.querySelector(".ruta-afinando")) {{
                rapidas = {{
                    tarjetas: document.querySelectorAll(".ruta-tarjeta").length,
                    primeraAbierta: document.querySelector(".ruta-tarjeta").classList.contains("abierta"),
                }};
            }}
        }}).observe(resultadoRuta, {{ childList: true, subtree: true }});

        escribir("ruta-origen", "Alsacia");
        escribir("ruta-destino", "Recoletos (Cercanías)");
        await esperarA(() => rapidas);

        // Las completas: la nueva llega antes y pasa arriba, ya desplegada.
        await esperarA(() => !document.querySelector(".ruta-afinando"));
        // En epoch y no el texto de la hora: pasada la medianoche «00:04» va
        // antes que «23:54» al ordenar texto.
        const llegadas = estadoRuta.rutas.map((r) => r.llegada);
        const abierta = document.querySelector(".ruta-tarjeta.abierta");
        const completas = {{
            tarjetas: document.querySelectorAll(".ruta-tarjeta").length,
            laPrimeraEsLaAbierta: abierta === document.querySelector(".ruta-tarjeta"),
            llegadaPrimera: estadoRuta.rutas[0].llegada,
            llegadas,
            // Pasillo sin dato (porLaCalle null): no dice ni calle ni dentro.
            salALaCalle: !!abierta.querySelector(".ruta-sal-a-la-calle"),
            pasillo: abierta.querySelector(".ruta-pasillo small").textContent,
            lineasEnMapa: {LINEAS_EN_MAPA},
            encuadrada: !!mapa._encuadre,
            direccionUrl: location.hash,
        }};

        // La del transbordo: L3 aproximada y por la calle hasta Recoletos.
        document.querySelectorAll(".ruta-cabecera")[1].click();
        const conTransbordo = document.querySelector(".ruta-tarjeta.abierta");
        const transbordo = {{
            esLaSegunda: conTransbordo === document.querySelectorAll(".ruta-tarjeta")[1],
            salALaCalle: conTransbordo.querySelector(".ruta-sal-a-la-calle")?.textContent,
            cambiaDeAnden: conTransbordo.textContent.includes("Tirso de Molina · cambia de andén"),
            enVivo: conTransbordo.querySelectorAll(".ruta-paso .punto-en-vivo").length,
            aproximada: conTransbordo.querySelector(".ruta-llegada").textContent.startsWith("≈"),
            lineasEnMapa: {LINEAS_EN_MAPA},
            // En el móvil (ventana fija abajo), elegirla la lleva al mapa.
            enMapa: document.body.classList.contains("ruta-en-mapa"),
        }};

        // La directa: el pasillo va por dentro. Antes, de vuelta a la lista.
        document.getElementById("boton-otras-rutas").click();
        document.querySelectorAll(".ruta-cabecera")[2].click();
        const porDentro = document.querySelector(".ruta-tarjeta.abierta .ruta-pasillo small").textContent;

        // Desde el mapa, Volver lleva a la lista; el segundo, fuera.
        document.getElementById("boton-volver-ruta").click();
        await esperarA(() => !location.hash.endsWith("/mapa"));
        document.getElementById("boton-volver-ruta").click();
        responder({{
            alAbrir, rapidas, completas, transbordo, porDentro,
            vistaTrasVolver: vistaVisible(),
            lineasTrasVolver: {LINEAS_EN_MAPA},
        }});
    """, ventana=(500, 800))

    assert resultado["alAbrir"] == "ruta-origen", "el foco tiene que ir al primer campo vacío"
    assert resultado["rapidas"] == {"tarjetas": 2, "primeraAbierta": True}

    completas = resultado["completas"]
    assert completas["tarjetas"] == 3 and completas["laPrimeraEsLaAbierta"]
    assert completas["llegadas"] == sorted(completas["llegadas"])
    assert not completas["salALaCalle"], "sin dato no se afirma que haya que salir"
    assert completas["pasillo"].startswith("Andando hasta Recoletos (Cercanías)")
    assert completas["lineasEnMapa"] == 2 and completas["encuadrada"]
    assert completas["direccionUrl"] == "#/como-llegar/est_4_323/cer_18001"

    transbordo = resultado["transbordo"]
    assert transbordo["esLaSegunda"]
    assert transbordo["salALaCalle"].startswith("Sal a la calle")
    assert transbordo["cambiaDeAnden"]
    assert transbordo["enVivo"] == 1, "solo la L2 va en vivo; la L3 es aproximada"
    assert transbordo["aproximada"]
    assert transbordo["lineasEnMapa"] == 3, "la ruta anterior tiene que borrarse del mapa"
    assert transbordo["enMapa"], "en el móvil, elegir una ruta es verla sobre el mapa"

    assert resultado["porDentro"].startswith("Por dentro hasta Recoletos")
    assert resultado["vistaTrasVolver"] == "vista-busqueda"
    assert resultado["lineasTrasVolver"] == 0, "al salir no pueden quedar rayas en el mapa"


def test_elegir_una_ruta_aguanta_la_llegada_de_las_completas(render):
    """
    Si la persona ya ha desplegado otra mientras se afinaban, no se le cambia
    debajo del dedo: sigue abierta la suya aunque la nueva pase arriba.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        // La elección se hace justo al pintarse las rápidas, antes de que
        // lleguen las completas (ver el observador del test anterior).
        let elegida = null;
        new MutationObserver(() => {
            if (!elegida && document.querySelector(".ruta-afinando")) {
                elegida = claveDeRuta(estadoRuta.rutas[1]);
                document.querySelectorAll(".ruta-cabecera")[1].click();
            }
        }).observe(resultadoRuta, { childList: true, subtree: true });
        abrirRutaMetro({ origen: { tipo: "estacion", parada: PARADAS_POR_ID.get("est_4_323") }, destino: { tipo: "estacion", parada: PARADAS_POR_ID.get("cer_18001") } });
        await esperarA(() => elegida && estadoRuta.rutas.length === 3);
        responder({
            sigue: estadoRuta.abierta === elegida,
            primeraCerrada: !document.querySelector(".ruta-tarjeta").classList.contains("abierta"),
        });
    """)

    assert resultado == {"sigue": True, "primeraCerrada": True}


def test_desde_una_estacion_se_abre_con_el_origen_puesto(render):
    """
    El botón sale en Metro y en Cercanías y no en autobús, y al pulsarlo el
    origen ya está puesto y el foco espera en el destino. Se mide si se VE el
    botón (caja con tamaño), no su atributo hidden, que el propio código
    acaba de escribir.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        const boton = document.getElementById("boton-ir-desde");
        const seVe = () => boton.getBoundingClientRect().height > 0;

        seleccionarParada(PARADAS_POR_ID.get("72"));
        await esperarA(() => vistaVisible() === "vista-llegadas");
        const enBus = seVe();

        seleccionarParada(PARADAS_POR_ID.get("cer_18001"));
        await esperarA(() => seVe());
        const enCercanias = seVe();

        seleccionarParada(PARADAS_POR_ID.get("est_4_323"));
        await esperarA(() => seVe());

        boton.click();
        await esperarA(() => vistaVisible() === "vista-ruta-metro" && document.getElementById("ruta-origen").value);

        responder({
            enBus, enCercanias,
            origen: document.getElementById("ruta-origen").value,
            foco: document.activeElement.id,
            siguePidiendoLlegadas: STOP_ID_METRO !== null,
        });
    """)

    assert not resultado["enBus"], "en una parada de autobús no hay ruta en tren que pedir"
    assert resultado["enCercanias"]
    assert resultado["origen"] == "Alsacia"
    assert resultado["foco"] == "ruta-destino"
    assert not resultado["siguePidiendoLlegadas"], "la estación se suelta al entrar al planificador"


def test_cerrar_una_linea_y_tachar_una_estacion(render):
    """
    Abril (2026-12-08): marcar que una línea cierra entera o unas estaciones
    es esencial. Se comprueba lo que viaja al backend, que el resumen plegado
    cuente los cortes y que sin camino lo diga por los cortes.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && TODAS_LAS_LINEAS.length > 0);
        abrirRutaMetro({ origen: { tipo: "estacion", parada: PARADAS_POR_ID.get("est_4_323") }, destino: { tipo: "estacion", parada: PARADAS_POR_ID.get("cer_18001") } });
        await esperarA(() => document.querySelector(".ruta-tarjeta"));
        const pedidas = () => performance.getEntriesByType("resource").map((e) => new URL(e.name))
            .filter((u) => u.pathname.endsWith("/ruta"));

        // Tachar Tirso de Molina con la vía cortada (lo de por defecto).
        document.getElementById("ruta-tachar").value = "Tirso de Molina";
        document.getElementById("ruta-boton-tachar").click();
        await esperarA(() => pedidas().some((u) => u.searchParams.get("tachadas")));
        const conTachada = pedidas().find((u) => u.searchParams.get("tachadas")).searchParams;

        // Cerrar la 2.
        const chip = [...document.querySelectorAll("#ruta-lineas .chip-cerrable")].find((c) => c.textContent === "2");
        chip.click();
        await esperarA(() => document.querySelector(".ruta-mensaje"));
        const conCerrada = pedidas().find((u) => u.searchParams.get("cerradas")).searchParams;

        responder({
            chips: [...document.querySelectorAll("#ruta-lineas .chip-cerrable")].map((c) => c.textContent),
            tachadas: conTachada.get("tachadas"),
            modo: conTachada.get("modo_tachadas"),
            cerradas: conCerrada.get("cerradas"),
            pulsada: document.querySelector("#ruta-lineas .chip-cerrable.cerrada")?.getAttribute("aria-pressed"),
            resumen: document.querySelector("#ruta-ajustes summary").textContent,
            etiquetaTachada: document.querySelector(".ruta-tachada").textContent,
            mensaje: document.querySelector(".ruta-mensaje").textContent,
        });
    """)

    # Solo líneas de tren, no de autobús: la 27 y la 270 de la EMT no salen.
    # La EMT entera, sí, en un solo chip y el primero.
    assert "2" in resultado["chips"] and "27" not in resultado["chips"]
    assert resultado["chips"][0] == "EMT"
    assert resultado["tachadas"] == "est_4_99" and resultado["modo"] == "corte"
    assert resultado["cerradas"] == "METRO-4__2___"
    assert resultado["pulsada"] == "true"
    assert "2" in resultado["resumen"], "plegado, el resumen tiene que decir que hay cortes"
    assert resultado["etiquetaTachada"].startswith("Tirso de Molina")
    assert resultado["mensaje"].startswith("Con estos cortes")


def test_llegar_a_un_lugar_buscado_en_la_lista(render):
    """
    Llegar a un sitio, no a una estación (Abril, 2026-12-09): se escribe en
    el destino, se elige el lugar de la lista (frontend/datos/lugares.json, el
    de verdad) y a /ruta van las estaciones de alrededor con su paseo. La
    espina acaba en el lugar, con un último paso andando.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && TODAS_LAS_LINEAS.length > 0);
        await abrirRutaMetro({ origen: { tipo: "estacion", parada: PARADAS_POR_ID.get("est_4_323") } });
        const destino = document.getElementById("ruta-destino");
        destino.value = "museo prado";
        destino.dispatchEvent(new Event("input"));
        await esperarA(() => [...document.querySelectorAll("#ruta-sugerencias button")]
            .some((b) => b.textContent.startsWith("Museo del Prado")), 10000);
        const sugerencias = [...document.querySelectorAll("#ruta-sugerencias li")].map((li) => li.textContent);
        [...document.querySelectorAll("#ruta-sugerencias button")]
            .find((b) => b.textContent.startsWith("Museo del Prado")).click();

        await esperarA(() => document.querySelector(".ruta-fin"));
        const pedida = performance.getEntriesByType("resource").map((e) => new URL(e.name))
            .find((u) => u.pathname.endsWith("/ruta") && u.searchParams.get("destino").includes(":"));
        const filas = [...document.querySelectorAll(".ruta-pasos > li")].map((li) => li.textContent);
        responder({
            sugerencias,
            listaCerrada: document.getElementById("ruta-sugerencias").hidden,
            campo: destino.value,
            llegadas: pedida.searchParams.get("destino"),
            penultima: filas[filas.length - 2],
            ultima: filas[filas.length - 1],
            direccion: decodeURIComponent(location.hash),
        });
    """)

    assert "Lugares" in resultado["sugerencias"]
    assert any(s.startswith("Museo del Prado") and "Jerónimos" in s for s in resultado["sugerencias"])
    assert resultado["listaCerrada"] and resultado["campo"] == "Museo del Prado"
    llegadas = dict(s.split(":") for s in resultado["llegadas"].split(","))
    assert len(llegadas) > 1 and all(int(s) > 0 for s in llegadas.values())
    # La ruta de mentira acaba en Recoletos, a ~1 km del Prado.
    assert "cer_18001" in llegadas
    assert "Recoletos" in resultado["penultima"] and "Andando hasta Museo del Prado" in resultado["penultima"]
    assert "Museo del Prado" in resultado["ultima"]
    assert resultado["direccion"].startswith("#/como-llegar/est_4_323/l:40.41")


def test_con_numero_de_portal_sale_la_direccion_con_su_nombre_bien_escrito(render):
    """
    Con un número, el texto va a /direcciones (CartoCiudad) y los portales
    salen primero, con el nombre de la calle de OpenStreetMap: con tildes y
    con su «de». La dirección de la página no lleva ni el nombre ni las
    coordenadas del portal, solo su clave en esta pestaña.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && TODAS_LAS_LINEAS.length > 0);
        await abrirRutaMetro({ origen: { tipo: "estacion", parada: PARADAS_POR_ID.get("est_4_323") } });
        const destino = document.getElementById("ruta-destino");
        destino.value = "alcala 120";
        destino.dispatchEvent(new Event("input"));
        await esperarA(() => document.querySelector("#ruta-sugerencias button"), 10000);
        const pedidas = performance.getEntriesByType("resource").map((e) => new URL(e.name))
            .filter((u) => u.pathname.endsWith("/direcciones")).map((u) => u.searchParams.get("q"));
        const primeras = [...document.querySelectorAll("#ruta-sugerencias li")].slice(0, 2).map((li) => li.textContent);
        document.querySelector("#ruta-sugerencias button").click();
        await esperarA(() => document.querySelector(".ruta-fin"));
        const direccion = decodeURIComponent(location.hash);
        const recargado = await extremoDeClave(direccion.split("/").pop());
        responder({ pedidas, primeras, campo: destino.value, direccion, recargado });
    """)

    assert resultado["pedidas"] == ["alcala 120"], "una sola petición, tras la pausa"
    assert resultado["primeras"] == ["Direcciones", "Calle de Alcalá 120Madrid"]
    assert resultado["campo"] == "Calle de Alcalá 120"
    assert resultado["direccion"].endswith("/portal-1")
    assert "Alcal" not in resultado["direccion"] and "40.42" not in resultado["direccion"]
    assert resultado["recargado"]["nombre"] == "Calle de Alcalá 120"


def test_en_safari_tocar_una_sugerencia_no_cierra_la_lista_antes(render):
    """
    Reportado en un iPhone el 2026-12-09: al tocar un sitio de la lista no se
    elegía y había que escribirlo a mano. Safari no da el foco a un <button>
    al tocarlo, así que el campo perdía el foco sin relatedTarget, el
    focusout cerraba la lista y el click caía en una lista ya oculta.

    Chrome sí enfoca el botón y no lo reproduce, así que aquí se imita a
    Safari: si nadie cancela el mousedown, el campo se queda sin foco. Lo que
    se mide es que la lista SIGUE A LA VISTA al llegar el click: un .click()
    de JavaScript funcionaría incluso sobre una lista oculta.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && TODAS_LAS_LINEAS.length > 0);
        await abrirRutaMetro({ origen: { tipo: "estacion", parada: PARADAS_POR_ID.get("est_4_323") } });
        const destino = document.getElementById("ruta-destino");
        destino.focus();
        destino.value = "museo prado";
        destino.dispatchEvent(new Event("input"));
        await esperarA(() => [...document.querySelectorAll("#ruta-sugerencias button")]
            .some((b) => b.textContent.startsWith("Museo del Prado")), 10000);
        const boton = [...document.querySelectorAll("#ruta-sugerencias button")]
            .find((b) => b.textContent.startsWith("Museo del Prado"));

        const toque = new MouseEvent("mousedown", { bubbles: true, cancelable: true });
        boton.dispatchEvent(toque);
        if (!toque.defaultPrevented) destino.blur();
        const visibleAlSoltar = !document.getElementById("ruta-sugerencias").hidden;
        if (visibleAlSoltar) boton.click();

        responder({ visibleAlSoltar, campo: destino.value });
    """)

    assert resultado == {"visibleAlSoltar": True, "campo": "Museo del Prado"}


def test_un_paso_en_autobus_dice_su_parada_y_va_por_sus_calles(render):
    """
    A2: el paso de autobús lleva el número de la marquesina («Parada 72»), y
    un pasillo hasta una parada de autobús, también. D1: el trazo se cambia a
    la forma de la línea, recortada entre la subida y la bajada, en el sentido
    que pasa por las dos en ese orden (el sentido «1» no pasa).
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        const forma = { sentidos: {
          "1": [[40.40736, -3.69175], [40.41926, -3.69333]],
          // Como una circular: pasa por Atocha también ANTES de Cibeles.
          "0": [[40.40736, -3.69175], [40.43, -3.69], [40.41926, -3.69333], [40.4130, -3.6925], [40.40736, -3.69175], [40.40, -3.69]],
        } };
        pedirJson = async (url) => (url.endsWith("/linea/EMT-027/forma") ? forma : { sentidos: {} });

        const ruta = { llegada: 2000, pasos: [
          { tipo: "tren", linea: { id: "EMT-027", numero: "27", color: "0178BC" },
            desde: { id: "72", nombre: "Cibeles" }, hasta: { id: "270", nombre: "Atocha" },
            hacia: "Embajadores", paradas: 3, recorrido: ["72", "270"],
            salida: 1000, llegada: 1500, enVivo: false, aproximado: true },
          { tipo: "pasillo", desde: { id: "270", nombre: "Atocha" }, hasta: { id: "72", nombre: "Cibeles" },
            segundos: 120, llegada: 1620, porLaCalle: null },
        ] };
        const filas = [...espinaDeRuta(ruta).querySelectorAll("li")].map((li) => li.textContent);

        dibujarRutaEnMapa(ruta);
        const trazo = capasRutaMetro.find((c) => c._opciones?.weight === 7);
        await esperarA(() => trazo._puntos.length > 2);
        responder({ filas, puntos: trazo._puntos });
    """)

    assert resultado["filas"][0].startswith("≈ ") and "Parada 72 · Cibeles" in resultado["filas"][0]
    assert "Parada 72 · Cibeles" in resultado["filas"][1], "el pasillo dice a qué poste se va"
    assert resultado["puntos"] == [
        [40.41926, -3.69333], [40.41926, -3.69333], [40.413, -3.6925], [40.40736, -3.69175], [40.40736, -3.69175],
    ]


def test_la_bici_va_entre_las_demas_pero_nunca_la_primera(render):
    """
    Opción B de Abril: las rutas en BiciMAD se mezclan por hora de llegada,
    pero aunque llegue antes que todas no va arriba. Su tramo, en azul
    BiciMAD y recto entre las dos estaciones, que no están en /paradas.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        const metro = (llegada) => ({ llegada, trenes: 1, aproximada: false, paseoInicial: 0, paseoFinal: 0, pasos: [
          { tipo: "tren", linea: { id: "METRO-1", numero: "1", color: "38A3DC" },
            desde: { id: "est_4_1", nombre: "A" }, hasta: { id: "est_4_2", nombre: "B" },
            hacia: "B", paradas: 1, recorrido: ["est_4_1", "est_4_2"], salida: 100, llegada, enVivo: false, aproximado: true }] });
        const bici = { llegada: 500, trenes: 1, aproximada: true, paseoInicial: 0, paseoFinal: 0, pasos: [
          { tipo: "tren", linea: { id: "BICIMAD", numero: "BiciMAD", color: "006CE0", colorTexto: "FFFFFF" },
            desde: { id: "bici_1", nombre: "53 - Metro Lavapiés", lat: 40.409, lon: -3.701 },
            hasta: { id: "bici_2", nombre: "54 - Metro Tribunal", lat: 40.426, lon: -3.701 },
            hacia: "54 - Metro Tribunal", paradas: 1, recorrido: ["bici_1", "bici_2"],
            salida: 0, llegada: 500, enVivo: false, aproximado: true }] };
        estadoRuta.ahora = 0;
        const orden = rutasConBici([metro(900), metro(700)], [bici]).map((r) => r.llegada);
        const sola = rutasConBici([metro(900)], [bici]).map((r) => r.llegada);
        const filas = [...espinaDeRuta(bici).querySelectorAll("li")].map((li) => li.textContent);
        dibujarRutaEnMapa(bici);
        const trazo = capasRutaMetro.find((c) => c._opciones?.weight === 7);
        responder({ orden, sola, filas, puntos: trazo._puntos, color: trazo._opciones.color });
    """)

    assert resultado["orden"] == [700, 500, 900]
    assert resultado["sola"] == [900, 500]
    assert "parada" not in resultado["filas"][0].lower(), "en bici no hay paradas"
    assert resultado["puntos"] == [[40.409, -3.701], [40.426, -3.701]]
    assert resultado["color"].upper() == "#006CE0"


def test_la_tarjeta_cuenta_transbordos_y_no_trenes(render):
    """Con autobús y bici, «1 tren» era falso: se cuentan los transbordos."""
    resultado = render("""
        responder([1, 2, 3].map((n) => t("ruta.duracion", { tiempo: "9 min", n })));
    """)
    assert resultado == ["9 min · directo", "9 min · 1 transbordo", "9 min · 2 transbordos"]


def test_en_el_movil_las_rutas_van_a_pantalla_completa_y_la_elegida_al_mapa(render):
    """
    Decisión de Abril (2026-12-09): comparar rutas pide la pantalla entera, y
    el mapa sirve para seguir la elegida, no para elegir. A pantalla completa
    la hoja no se mueve; con la ruta en el mapa vuelve a ser la hoja de
    siempre y solo enseña el resumen de esa ruta.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        panel.style.transition = "none";
        location.hash = "#/como-llegar/est_4_323/cer_18001";
        await esperarA(() => document.querySelectorAll(".ruta-tarjeta").length === 3);

        const tapaLaPantalla = () => {
          const r = panel.getBoundingClientRect();
          return r.top <= 0 && r.bottom >= innerHeight - 1;
        };
        const visibles = () => [...document.querySelectorAll(".ruta-tarjeta")]
          .filter((t) => t.getBoundingClientRect().height > 0).length;
        const acciones = () => document.getElementById("ruta-acciones-mapa").getBoundingClientRect().height > 0;

        const completa = { tapa: tapaLaPantalla(), tarjetas: visibles(), acciones: acciones() };
        // Arrastrar la banda no hace nada a pantalla completa.
        const cabecera = document.getElementById("panel-header");
        cabecera.click();
        completa.trasToque = tapaLaPantalla();

        document.querySelectorAll(".ruta-cabecera")[1].click();
        const enMapa = {
          tapa: tapaLaPantalla(),
          tarjetas: visibles(),
          laElegida: document.querySelector(".ruta-tarjeta.abierta") === document.querySelectorAll(".ruta-tarjeta")[1],
          pasos: document.querySelector(".ruta-tarjeta.abierta .ruta-pasos").getBoundingClientRect().height,
          campos: document.getElementById("ruta-origen").getBoundingClientRect().height,
          acciones: acciones(),
        };

        document.getElementById("boton-ver-pasos").click();
        const pasos = {
          tapa: tapaLaPantalla(),
          tarjetas: visibles(),
          pasos: document.querySelector(".ruta-tarjeta.abierta .ruta-pasos").getBoundingClientRect().height > 0,
        };

        document.getElementById("boton-volver-ruta").click();
        responder({ completa, enMapa, pasos, alSalir: document.body.classList.contains("ruta-en-mapa") });
    """, ventana=(500, 800))

    assert resultado["completa"] == {"tapa": True, "tarjetas": 3, "acciones": False, "trasToque": True}
    assert resultado["enMapa"] == {
        "tapa": False, "tarjetas": 1, "laElegida": True, "pasos": 0, "campos": 0, "acciones": True,
    }
    assert resultado["pasos"] == {"tapa": True, "tarjetas": 3, "pasos": True}
    assert resultado["alSalir"] is False


def test_en_el_movil_volver_y_atras_desde_el_mapa_vuelven_a_la_lista(render):
    """
    Reportado por Abril (2026-12-11): Volver y el gesto de atrás, con la ruta
    en el mapa, sacaban del planificador y la ruta se perdía. Ahora son un
    paso atrás, a la lista; y «Cómo llegar» reabre la última ruta.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        panel.style.transition = "none";
        location.hash = "#/como-llegar/est_4_323/cer_18001";
        await esperarA(() => document.querySelectorAll(".ruta-tarjeta").length === 3);
        const estado = () => ({
          vista: document.body.dataset.vista,
          mapa: rutaEnMapa(),
          tarjetas: document.querySelectorAll(".ruta-tarjeta").length,
        });

        document.querySelectorAll(".ruta-cabecera")[1].click();
        const enMapa = { ...estado(), hash: location.hash.endsWith("/mapa"),
          // La hoja mide lo que el resumen, no el 46 % de siempre.
          hojaAMedida: getComputedStyle(document.body).getPropertyValue("--hoja-recogida").trim().endsWith("px") };

        history.back();
        await esperarA(() => !rutaEnMapa());
        const trasAtras = estado();

        document.querySelectorAll(".ruta-cabecera")[1].click();
        document.getElementById("boton-volver-ruta").click();
        const trasVolver = estado();
        await esperarA(() => !location.hash.endsWith("/mapa"));

        document.getElementById("boton-volver-ruta").click();
        await esperarA(() => document.body.dataset.vista === "busqueda");
        document.getElementById("boton-como-llegar").click();
        await esperarA(() => document.querySelectorAll(".ruta-tarjeta").length === 3);
        responder({ enMapa, trasAtras, trasVolver,
          reabierta: location.hash === "#/como-llegar/est_4_323/cer_18001" });
    """, ventana=(500, 800))

    lista = {"vista": "rutaMetro", "mapa": False, "tarjetas": 3}
    assert resultado["enMapa"] == {"vista": "rutaMetro", "mapa": True, "tarjetas": 3, "hash": True, "hojaAMedida": True}
    assert resultado["trasAtras"] == lista
    assert resultado["trasVolver"] == lista
    assert resultado["reabierta"] is True


def test_las_rutas_recientes_salen_sin_destino_y_sin_portales(render):
    """
    Las tres últimas rutas, en localStorage, bajo los campos mientras falta
    el destino. Un portal no se guarda nunca: suele ser tu casa.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        localStorage.removeItem("moom:rutas-recientes");
        location.hash = "#/como-llegar/est_4_323/cer_18001";
        await esperarA(() => document.querySelectorAll(".ruta-tarjeta").length === 3);

        const portal = { tipo: "lugar", portal: true, nombre: "Calle Falsa 1", lat: 40.4, lon: -3.7, zona: null };
        recordarRutaReciente(portal, { tipo: "aqui" });
        const guardado = JSON.parse(localStorage.getItem("moom:rutas-recientes"));

        location.hash = "#/como-llegar";
        await esperarA(() => document.querySelector(".ruta-recientes button"));
        const botones = [...document.querySelectorAll(".ruta-recientes button")].map((b) => b.textContent);
        document.querySelector(".ruta-recientes button").click();
        await esperarA(() => document.querySelectorAll(".ruta-tarjeta").length === 3);
        responder({ guardado, botones, hash: location.hash });
    """)

    assert resultado["guardado"] == [{"origen": {"id": "est_4_323"}, "destino": {"id": "cer_18001"}}]
    assert len(resultado["botones"]) == 1 and "→" in resultado["botones"][0]
    assert resultado["hash"] == "#/como-llegar/est_4_323/cer_18001"


def test_borrar_el_destino_descarta_la_ruta_que_llega_tarde(render):
    """
    Reproducido en Chrome el 2026-12-09: con /ruta lento, borrar el destino
    antes de la respuesta dejaba el campo vacío y las tarjetas del viaje
    anterior debajo, y la ruta pintada en el mapa.
    """
    resultado = render(f"""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);

        // /ruta se queda colgado hasta soltarlo a mano.
        const fetchDeVerdad = window.fetch;
        let soltar = null;
        window.fetch = (url, ...resto) => {{
            if (!String(url).includes("/ruta?")) return fetchDeVerdad(url, ...resto);
            return new Promise((resolver) => {{
                soltar = () => resolver(fetchDeVerdad(url, ...resto));
            }});
        }};

        document.getElementById("boton-como-llegar").click();
        await esperarA(() => vistaVisible() === "vista-ruta-metro");
        const escribir = (id, texto) => {{
            const campo = document.getElementById(id);
            campo.value = texto;
            campo.dispatchEvent(new Event("input", {{ bubbles: true }}));
        }};
        escribir("ruta-origen", "Alsacia");
        escribir("ruta-destino", "Recoletos (Cercanías)");
        await esperarA(() => soltar);

        escribir("ruta-destino", "");
        soltar();
        // Margen para que la respuesta llegue y, si nada la para, se pinte.
        await new Promise((r) => setTimeout(r, 500));

        responder({{
            tarjetas: document.querySelectorAll(".ruta-tarjeta").length,
            lineasEnMapa: {LINEAS_EN_MAPA},
        }});
    """)

    assert resultado == {"tarjetas": 0, "lineasEnMapa": 0}


def test_las_sugerencias_se_manejan_como_un_combobox(render):
    """
    Los campos decían «combobox» pero Flecha abajo sacaba el foco a una lista
    de botones. Ahora el foco se queda en el campo: las flechas mueven la
    opción activa en los dos sentidos, Enter la elige y Escape cierra.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0 && TODAS_LAS_LINEAS.length > 0);
        await abrirRutaMetro({ origen: { tipo: "estacion", parada: PARADAS_POR_ID.get("est_4_323") } });
        const destino = document.getElementById("ruta-destino");
        destino.focus();
        destino.value = "museo";
        destino.dispatchEvent(new Event("input"));
        await esperarA(() => document.querySelectorAll('#ruta-sugerencias [role="option"]').length > 1, 10000);
        const opciones = [...document.querySelectorAll('#ruta-sugerencias [role="option"]')];
        const tecla = (key) => destino.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
        const activa = () => destino.getAttribute("aria-activedescendant");

        tecla("ArrowUp");
        const arribaDesdeElCampo = activa();
        tecla("ArrowDown");
        const abajoDaLaVuelta = activa();
        tecla("ArrowDown");
        const segunda = activa();
        const marcadas = opciones.filter((o) => o.getAttribute("aria-selected") === "true").map((o) => o.id);
        const elegida = document.getElementById(segunda).querySelector("span").textContent;
        tecla("Enter");
        const campoTrasEnter = destino.value;

        destino.value = "museo";
        destino.dispatchEvent(new Event("input"));
        await esperarA(() => !document.getElementById("ruta-sugerencias").hidden, 10000);
        tecla("Escape");

        responder({
            rol: document.getElementById("ruta-sugerencias").getAttribute("role"),
            arribaEsLaUltima: arribaDesdeElCampo === opciones.at(-1).id,
            abajoEsLaPrimera: abajoDaLaVuelta === opciones[0].id,
            segundaEsLaSegunda: segunda === opciones[1].id,
            marcadas: marcadas.length,
            elegidaEnElCampo: campoTrasEnter === elegida,
            focoEnElCampo: document.activeElement === destino,
            cerradaConEscape: document.getElementById("ruta-sugerencias").hidden,
            sinActivaTrasCerrar: activa() === null,
        });
    """)

    assert resultado == {
        "rol": "listbox", "arribaEsLaUltima": True, "abajoEsLaPrimera": True,
        "segundaEsLaSegunda": True, "marcadas": 1, "elegidaEnElCampo": True,
        "focoEnElCampo": True, "cerradaConEscape": True, "sinActivaTrasCerrar": True,
    }


def test_las_paradas_de_un_tramo_se_despliegan(render):
    """
    Pedido por Abril (2026-12-18): «N paradas» se despliega con un toque y
    enseña las intermedias, sin repetir la de subida ni la de bajada, que ya
    son filas de la espina. Se mira si la lista se ve, no la propiedad
    `open`: leer lo que se acaba de escribir no puede fallar. Y abierto
    tiene que seguir abierto cuando llegan los tiempos afinados y la espina
    se repinta. Con checkVisibility() y no con el alto: Chrome oculta el
    contenido cerrado con content-visibility y getBoundingClientRect fuerza
    a calcular su caja igual (medía 37 px cerrado).
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        const ruta = { llegada: 2000, pasos: [
          { tipo: "tren", linea: { id: "METRO-4__3___", numero: "3", color: "FFE114" },
            desde: { id: "est_4_323", nombre: "Alsacia" }, hasta: { id: "est_4_99", nombre: "Tirso de Molina" },
            hacia: "Moncloa", paradas: 3, recorrido: ["est_4_323", "est_4_77", "est_4_88", "est_4_99"],
            salida: 1000, llegada: 1500, enVivo: false, aproximado: true },
        ] };
        const seVe = (espina) => espina.querySelector(".ruta-paradas ol").checkVisibility();
        const espina = espinaDeRuta(ruta);
        document.body.appendChild(espina);
        const detalles = espina.querySelector("details.ruta-paradas");
        const resumen = detalles.querySelector("summary").textContent;
        const intermedias = [...detalles.querySelectorAll("li")].map((li) => li.textContent);
        const vistaCerrado = seVe(espina);
        // La zona que se toca, no la caja del texto: se toca 14 px por encima
        // y por debajo (objetivo de 44 px) y tiene que caer en el summary.
        espina.style.cssText = "position: fixed; top: 120px; left: 40px; z-index: 9999; background: white";
        const caja = detalles.querySelector("summary").getBoundingClientRect();
        const centro = caja.left + caja.width / 2;
        const aciertaElToque = [caja.top - 13, caja.bottom + 13].every(
          (y) => document.elementFromPoint(centro, y)?.closest("summary") === detalles.querySelector("summary"));
        const altoDelTexto = caja.height;
        const flecha = getComputedStyle(detalles.querySelector("summary"), "::after").content;
        // El evento toggle llega en la tarea siguiente; los tiempos afinados
        // que repintan, segundos después.
        const abierto = new Promise((listo) => detalles.addEventListener("toggle", listo, { once: true }));
        detalles.querySelector("summary").click();
        await abierto;
        const vistaAbierto = seVe(espina);

        espina.remove();
        const repintada = espinaDeRuta(ruta);
        document.body.appendChild(repintada);
        const vistaTrasRepintar = seVe(repintada);
        responder({ resumen, intermedias, aciertaElToque, altoDelTexto, flecha, vistaCerrado, vistaAbierto, vistaTrasRepintar });
    """)

    assert resultado["resumen"] == "3 paradas"
    assert resultado["intermedias"] == ["Chueca", "Lavapies"], "ni Alsacia ni Tirso, que ya son filas"
    assert resultado["flecha"].endswith('/ ""'), "la flecha es adorno: sin texto para el lector de pantalla"
    assert resultado["aciertaElToque"], "objetivo táctil mínimo del proyecto: 44 px"
    assert resultado["altoDelTexto"] < 30, "el aro de foco rodea el texto, no la zona táctil"
    assert resultado["vistaCerrado"] is False
    assert resultado["vistaAbierto"] is True
    assert resultado["vistaTrasRepintar"] is True, "repintar la espina no lo cierra"


def test_sin_intermedias_conocidas_no_hay_desplegable(render):
    """
    Un tramo de una parada no tiene nada que desplegar, y un id que el
    volcado ya no tiene se omite: ni desplegable vacío ni «undefined».
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        const tramo = (paradas, recorrido) => ({ llegada: 2000, pasos: [
          { tipo: "tren", linea: { id: "METRO-4__3___", numero: "3", color: "FFE114" },
            desde: { id: recorrido[0], nombre: "Alsacia" }, hasta: { id: recorrido.at(-1), nombre: "Tirso de Molina" },
            hacia: "Moncloa", paradas, recorrido, salida: 1000, llegada: 1500, enVivo: false, aproximado: true },
        ] });
        const espinas = [
          espinaDeRuta(tramo(1, ["est_4_323", "est_4_99"])),
          espinaDeRuta(tramo(2, ["est_4_323", "est_4_NOEXISTE", "est_4_99"])),
        ];
        responder({
          desplegables: espinas.map((e) => e.querySelectorAll("details").length),
          textos: espinas.map((e) => e.textContent),
        });
    """)

    assert resultado["desplegables"] == [0, 0]
    assert "1 parada" in resultado["textos"][0]
    assert "2 paradas" in resultado["textos"][1]
    assert all("undefined" not in texto for texto in resultado["textos"])

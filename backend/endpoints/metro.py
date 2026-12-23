"""
Metro y Metro Ligero en vivo: llegadas, líneas de una estación, trenes y colores.
"""

import datetime
import re
import time
import unicodedata
from functools import lru_cache

from fastapi import APIRouter, HTTPException, Response

from backend.comun import (
    agrupar_llegadas,
    CACHE_DATOS_ESTATICOS,
    en_paralelo,
    LINEAS,
    medianoche_de_madrid,
    PARADAS_POR_ID,
    presentar_nombre,
)
from backend.crtm_avisos import obtener_avisos
from backend.gtfs_loader import cargar_colores_lineas_metro
from backend.metro_client import (
    obtener_info_estacion,
    obtener_info_linea,
    obtener_posicion_trenes,
    obtener_tiempos_espera,
)
from backend.planificador import cargar_horario_ligero, patrones_ligero

router = APIRouter()

# Líneas de las que el CRTM no da siempre los tiempos: lo que falte se rellena
# con el horario. La ML1 no daba ninguno en sus siete estaciones intermedias
# el 2026-12-17; el 2026-12-23 (14:01-14:03) sí, pero en cinco de las siete
# solo hacia Pinar de Chamartín.
LINEAS_CON_HUECOS = {"10__ML1___": "ML1"}

# Cuánto se mira hacia delante y cuántos tranvías se enseñan por sentido. Con
# una hora no sale de madrugada el primero de la mañana como si fuera el próximo.
HORIZONTE_HORARIO = 3600
MAXIMO_POR_SENTIDO = 3


@lru_cache(maxsize=2)
def _patrones_con_huecos(dia):
    lineas = {f"METRO-{linea}" for linea in LINEAS_CON_HUECOS}
    patrones = patrones_ligero(cargar_horario_ligero(), dia, medianoche_de_madrid(dia))
    return [p for p in patrones.values() if p["linea"] in lineas]


def completar_con_horario(estacion, trenes, ahora):
    """
    Grupos como los de agrupar_llegadas(), marcados "programado", para los
    sentidos de LINEAS_CON_HUECOS que el CRTM no trae en `trenes`. En cuanto
    trae uno, manda el CRTM: no se mezclan los dos en un mismo sentido.
    """
    # El día de Madrid sin tzdata: el último que ya ha empezado allí.
    hoy = datetime.datetime.fromtimestamp(ahora, datetime.timezone.utc).date() + datetime.timedelta(days=1)
    if medianoche_de_madrid(hoy) > ahora:
        hoy -= datetime.timedelta(days=1)

    con_dato = {(t["line"]["codLine"], (t.get("destinationStop") or {}).get("codStop")) for t in trenes}
    salidas = {}
    for patron in _patrones_con_huecos(hoy):
        paradas = patron["paradas"]
        # En la última no se sube nadie.
        if estacion not in paradas[:-1]:
            continue
        linea = patron["linea"].removeprefix("METRO-")
        destino = PARADAS_POR_ID[paradas[-1]]
        if (linea, destino["codAnden"]) in con_dato:
            continue
        i = paradas.index(estacion)
        salidas.setdefault((linea, destino["nombre"]), []).extend(
            v[i] for v in patron["viajes"] if ahora <= v[i] <= ahora + HORIZONTE_HORARIO
        )
    return [
        {
            "codLine": linea,
            "linea": LINEAS_CON_HUECOS[linea],
            "destino": destino,
            "tiempos": [
                datetime.datetime.fromtimestamp(hora, datetime.timezone.utc).isoformat()
                for hora in sorted(horas)[:MAXIMO_POR_SENTIDO]
            ],
            "programado": True,
        }
        for (linea, destino), horas in salidas.items()
        if horas
    ]


def lineas_de_metro_de(info_estacion):
    """
    Filtra el codLines de una estación dejando solo líneas de Metro.

    En las grandes estaciones de trasbordo, la API devuelve en codLines
    TODAS las líneas que paran ahí, incluidas las que no son de Metro:
    Sol, por ejemplo, devuelve además "5__C3___", "5__C4_A__" y
    "5__C4_B__", que son líneas de Cercanías (el prefijo "5__" es el modo
    ferroviario; Metro es el "4__").

    El frontend usa esta lista para pedir los trenes de cada línea a
    /metro/linea/{codLine}/vehiculos, así que sin filtrar acabaría
    pidiendo trenes de Cercanías a un endpoint de Metro: hoy devuelven
    cero vehículos y solo gastan peticiones, pero si algún día trajeran
    alguno se pintaría en el mapa como si fuera un tren de Metro, con el
    color azul de respaldo porque no está en routes.txt.

    Usamos el propio routes.txt de Metro como fuente de verdad de "qué
    es una línea de Metro", en vez de comprobar el prefijo a mano: así,
    además, toda línea que devolvemos tiene color garantizado.
    """
    lineas_de_metro = cargar_colores_lineas_metro()

    return [
        linea
        for linea in info_estacion["codLines"]["Line"]
        if linea in lineas_de_metro
    ]


@router.get("/metro/parada/{cod_stop}/lineas")
def lineas_estacion_metro(cod_stop: str):
    """
    Devuelve solo las líneas de Metro que pasan por una estación.

    Ejemplo de uso: GET /metro/parada/est_4_323/lineas

    Es la mitad barata de /metro/parada: una sola llamada al CRTM
    (GetStops, 0,15s medidos y con caché permanente), sin los tiempos de
    espera, que son los que tardan entre medio segundo y cinco.

    Existe por el mapa. Para pintar los trenes hay que saber primero qué
    líneas pasan por la estación, y eso se pedía a /metro/parada, que de
    paso traía unas llegadas que el mapa no usa y que el panel ya estaba
    pidiendo por su cuenta. Resultado: los trenes tardaban en aparecer lo
    que tardase la llamada más lenta del CRTM, sin ninguna necesidad.
    """
    estacion = PARADAS_POR_ID.get(cod_stop)
    if estacion is None or estacion.get("codAnden") is None:
        return {"codStop": cod_stop, "codLines": []}

    info_estacion = obtener_info_estacion(estacion["codAnden"])

    return {
        "codStop": cod_stop,
        "codLines": lineas_de_metro_de(info_estacion),
    }


@router.get("/metro/parada/{cod_stop}")
def tiempos_estacion_metro(cod_stop: str):
    """
    Devuelve los próximos trenes en una estación de Metro, agrupados por
    línea y destino (igual que el panel de la app oficial: un bloque por
    línea y sentido, con el distintivo de la línea a la izquierda).

    Ejemplo de uso: GET /metro/parada/est_4_323  (Alsacia, Línea 2)

    IMPORTANTE: cod_stop aquí es el id de la ESTACIÓN (ej. "est_4_323"),
    el mismo que usamos para pintar el punto en el mapa. La API del CRTM
    no reconoce este id directamente (devuelve vacío) — solo reconoce
    el id de ANDÉN (ej. "4_323"), que guardamos en gtfs_loader.py como
    el campo "codAnden" de cada estación. Por eso el primer paso aquí es
    resolver cod_stop -> codAnden antes de llamar a metro_client.

    Después, igual que antes:
    1. obtener_info_estacion(codAnden) -> necesitamos su "stopType"
    2. obtener_tiempos_espera -> nos da los trenes de AMBOS sentidos mezclados

    El agrupado por destino se hace aquí, no en metro_client.py, porque es
    una decisión de "cómo presentamos los datos a nuestro frontend", no de
    "cómo hablamos con la API externa".
    """
    estacion = PARADAS_POR_ID.get(cod_stop)
    if estacion is None or estacion.get("codAnden") is None:
        return {
            "tiempo_real_disponible": False,
            "mensaje": "No se encontró un andén válido para esta estación de Metro.",
        }

    cod_anden = estacion["codAnden"]

    # Las dos a la vez, no una detrás de otra. Antes había que esperar a
    # GetStops para conocer el stopType y solo entonces pedir los tiempos;
    # comprobado contra la API, ese parámetro no cambia la respuesta, así
    # que la espera del panel pasa de ser la SUMA de las dos llamadas a la
    # de la más lenta.
    info_estacion, trenes = en_paralelo(
        lambda: obtener_info_estacion(cod_anden),
        lambda: obtener_tiempos_espera(cod_anden),
    )

    # Nota: aquí no hace falta filtrar líneas que no sean de Metro. A
    # diferencia de codLines (que en Sol incluye Cercanías), los trenes que
    # devuelve GetStopsTimes para un andén de Metro son siempre de Metro;
    # comprobado en Sol y en Alonso Martínez.
    grupos_llegadas = agrupar_llegadas(trenes) + completar_con_horario(cod_stop, trenes, time.time())

    return {
        "estacion": presentar_nombre(info_estacion["name"]),
        "codStop": cod_stop,
        # El filtrado de líneas que no son de Metro vive en
        # lineas_de_metro_de(), que comparte con /metro/parada/{id}/lineas.
        "codLines": lineas_de_metro_de(info_estacion),
        "llegadas": grupos_llegadas,
    }


@router.get("/metro/linea/{cod_line}/vehiculos")
def vehiculos_linea_metro(cod_line: str, cod_stop: str | None = None):
    """
    Devuelve la posición actual de los trenes circulando en una línea,
    en ambos sentidos.

    Ejemplo de uso: GET /metro/linea/4__2___/vehiculos?cod_stop=est_4_323

    IMPORTANTE (verificado contra la API real): GetLineLocation.php NO
    devuelve todos los trenes de la línea. Devuelve los ~2 trenes más
    cercanos a la estación que se le pasa en "codStop". Antes aquí se
    usaba siempre paradas_itinerario[0], la PRIMERA parada del itinerario,
    es decir la cabecera de la línea — por eso el mapa mostraba siempre
    los mismos 4 trenes clavados en los dos extremos, sin moverse nunca.

    Por eso aceptamos "cod_stop": la estación que el usuario está mirando
    ahora mismo. Así los trenes que se pintan en el mapa son los que de
    verdad se acercan a esa estación, y coinciden con los tiempos que se
    ven en el panel de llegadas.

    El parámetro es opcional: si no llega, se mantiene el comportamiento
    anterior (primera parada del itinerario), para que la ruta siga
    funcionando si se llama a mano desde el navegador o con curl.
    """
    # Solo líneas de Metro que existan. Sin esta comprobación, un código
    # cualquiera llegaba hasta el CRTM, que responde {"lines": {}}, y
    # obtener_info_linea lanzaba un KeyError. Ese KeyError NO es un
    # RequestException, así que se saltaba el manejador que convierte los
    # fallos de API externa en 503 y salía un 500 pelado, que además miente:
    # no está roto el servidor, es que la línea pedida no existe.
    #
    # Es la misma validación que /parada/{stop_id} hace con las paradas, y
    # usa la misma fuente de verdad que lineas_de_metro_de(): los colores de
    # Metro, que salen de su routes.txt.
    colores_lineas = cargar_colores_lineas_metro()

    if cod_line not in colores_lineas:
        raise HTTPException(status_code=404, detail="Línea de Metro desconocida")

    # El frontend maneja ids de ESTACIÓN ("est_4_323"), pero la API del
    # CRTM solo entiende ids de ANDÉN ("4_323"). Hacemos aquí la misma
    # traducción que en /metro/parada/{cod_stop}, en vez de obligar al
    # frontend a conocer los codAnden.
    cod_anden_pedido = None
    if cod_stop is not None:
        estacion = PARADAS_POR_ID.get(cod_stop)
        if estacion is not None:
            cod_anden_pedido = estacion.get("codAnden")

    info_linea = obtener_info_linea(cod_line)
    itinerarios = info_linea["itinerary"]["Itinerary"]

    vehiculos_totales = []
    for itinerario in itinerarios:
        paradas_itinerario = itinerario["stops"].get("StopInformation", [])
        if isinstance(paradas_itinerario, dict):
            paradas_itinerario = [paradas_itinerario]

        if not paradas_itinerario and cod_anden_pedido is None:
            # Si un itinerario no trae ninguna parada en su respuesta y
            # tampoco nos han pedido una estación concreta, no podemos
            # rellenar el parámetro cod_stop que pide la API, así que
            # saltamos este sentido en vez de fallar todo el endpoint.
            continue

        # La estación que mira el usuario manda; la cabecera del itinerario
        # queda solo como respaldo para cuando no se pasa cod_stop.
        parada_de_referencia = (
            cod_anden_pedido
            if cod_anden_pedido is not None
            else paradas_itinerario[0]["codStop"]
        )

        vehiculos = obtener_posicion_trenes(
            mode_cod=info_linea["codMode"],
            cod_itinerary=itinerario["codItinerary"],
            cod_line=cod_line,
            cod_stop=parada_de_referencia,
            direction=itinerario["direction"],
        )
        vehiculos_totales.extend(vehiculos)

    # Ya está garantizado que existe: se comprobó al entrar, antes de gastar
    # ninguna llamada al CRTM.
    color_linea = colores_lineas[cod_line]

    return {
        "linea": info_linea["description"],
        "codLine": cod_line,
        "color": color_linea["color"],
        "colorTexto": color_linea["color_texto"],
        "vehiculos": vehiculos_totales,
    }


@router.get("/metro/lineas/colores")
def colores_lineas_metro(respuesta: Response):
    """
    Devuelve el número y los colores oficiales de todas las líneas de Metro,
    indexados por su código de línea.

    Ejemplo de uso: GET /metro/lineas/colores

        {
            "4__1___": {"numero": "1", "color": "2DBEF0", "color_texto": "FFFFFF"},
            "4__2___": {"numero": "2", "color": "ED1C24", "color_texto": "FFFFFF"},
            ...
        }

    Son 13 líneas y sus colores no cambian nunca, así que el frontend pide
    esto UNA sola vez al arrancar y lo guarda. Así puede pintar el distintivo
    de cualquier línea (por ejemplo los chips de la cabecera de estación) sin
    una petición por línea, y sin tener que duplicar la tabla de colores en
    el código del navegador.

    Los colores vienen en hexadecimal SIN el "#" inicial, tal como los trae
    routes.txt; quien los use tendrá que añadirlo.
    """
    respuesta.headers["Cache-Control"] = CACHE_DATOS_ESTATICOS

    return cargar_colores_lineas_metro()


@router.get("/crtm/avisos")
def listar_avisos_crtm(respuesta: Response):
    """
    Los avisos de Metro, Metro Ligero e interurbanos que publica el CRTM.

    Ejemplo de uso: GET /crtm/avisos
    """
    # El planificador espera a esta respuesta para saber qué tramos evitar:
    # que la dé el CDN aunque esté algo pasada.
    respuesta.headers["Cache-Control"] = "public, max-age=300, s-maxage=300, stale-while-revalidate=3600"
    return {"avisos": [{**aviso, "corte": corte_de_metro(aviso)} for aviso in obtener_avisos()]}


def _plano(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in texto if not unicodedata.combining(c))).strip()


def _nombres_de(estacion):
    """Cómo puede llamar el CRTM a una estación: el volcado dice «Intercambiador
    de Plaza de Castilla» y «Puerta del Sol», y nadie más."""
    nombre = _plano(PARADAS_POR_ID[estacion]["nombre"])
    return {nombre, re.sub(r"^intercambiador de (la )?", "", nombre), re.sub(r"^puerta del sol$", "sol", nombre)}


def corte_de_metro(aviso):
    """
    El tramo sin servicio de un aviso ({linea, desde, hasta} con ids), o None.

    Solo si se entiende del todo: habla de suspender, de una sola línea y de
    justo dos de sus estaciones. En la duda no se corta nada, que el aviso se
    lee igual y quitar de las rutas un tramo que funciona también es un fallo.
    """
    if aviso["red"] != "METRO" or len(set(aviso["lineas"])) != 1:
        return None
    if not re.search(r"suspen|interrum|interrup|cort(e|ad)", f"{aviso['titulo']} {aviso['texto']}", re.I):
        return None
    # La 7B es la línea 7 en el volcado.
    numero = re.sub(r"(?<=\d)[AB]$", "", aviso["lineas"][0])
    linea = next((l for l in LINEAS if l["fuente"] == "METRO" and l["numero"] == numero), None)
    if linea is None:
        return None
    estaciones = {e for s in linea["sentidos"] for e in s["paradas"] if e in PARADAS_POR_ID}
    # De más largo a más corto, y borrando lo encontrado: «Santiago Bernabéu»
    # no puede contar además como otra estación que se llame como un trozo.
    nombres = sorted(((n, e) for e in estaciones for n in _nombres_de(e)), key=lambda par: -len(par[0]))
    entre = re.search(r"\bentre (.*?)(?:\. |\.?$)", aviso["texto"])
    for texto in (aviso["titulo"], entre[1] if entre else ""):
        resto, halladas = f" {_plano(texto)} ", []
        for nombre, estacion in nombres:
            lugar = resto.find(f" {nombre} ")
            if lugar >= 0:
                halladas.append((lugar, estacion))
                resto = resto.replace(f" {nombre} ", f" {'#' * len(nombre)} ")
        if len({e for _, e in halladas}) == 2:
            desde, hasta = (e for _, e in sorted(halladas))
            return {"linea": linea["id"], "desde": desde, "hasta": hasta}
    return None

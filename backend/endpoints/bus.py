"""
Autobús: llegadas a una parada (EMT e interurbano) y avisos de la EMT.
"""

import datetime
import html
import re
import time
from urllib.parse import urlsplit

import requests
from fastapi import APIRouter, HTTPException, Response

from backend.comun import (
    reloj_de_madrid,
    agrupar_llegadas,
    en_paralelo,
    LINEAS_POR_PARADA,
    PARADAS_POR_ID,
    presentar_nombre,
)
from backend import emt_avisos, emt_client, fuenlabrada
from backend.emt_client import incidencias_de, obtener_llegadas_parada
from backend.metro_client import obtener_info_estacion, obtener_tiempos_espera

router = APIRouter()


# --- INCIDENCIAS DE LA EMT ---
#
# Vienen dentro de la respuesta de llegadas de CUALQUIER parada, y son de toda
# la red: preguntando por la parada 72 devuelve las 21 de la EMT entera, no las
# de esa parada. Por eso hay un endpoint propio en vez de colgarlas del panel
# de una parada, y por eso se piden siempre por la misma: da igual cuál.
#
# La 72 es Cibeles, una parada céntrica y estable. Si algún día desapareciera,
# esto devolvería una lista vacía en vez de romperse, que es lo que debe pasar
# con un aviso: su ausencia no puede tumbar la aplicación.
PARADA_PARA_INCIDENCIAS = "72"

# Cambian pocas veces al día, así que media hora de caché ahorra una llamada a
# la cuota de EMT en cada visita sin retrasar nada que importe.
SEGUNDOS_CACHE_INCIDENCIAS = 1800

# Si uno de los dos canales falla se enseña el otro, pero se vuelve a probar
# pronto: guardar media lista media hora escondería la otra media.
SEGUNDOS_CACHE_INCIDENCIAS_A_MEDIAS = 60

_cache_incidencias = None
_incidencias_pedidas_en = 0.0


def _avisos_con_las_llegadas():
    llegadas = obtener_llegadas_parada(PARADA_PARA_INCIDENCIAS)
    # Sin "data" la EMT no ha dicho que no haya avisos: ha fallado con un
    # 200. Guardarlo escondería los de verdad media hora.
    if not (isinstance(llegadas, dict) and llegadas.get("data")):
        raise requests.RequestException("la EMT ha respondido sin datos al pedir los avisos")
    return incidencias_de(llegadas)


def _avisos_de_los_dos_canales():
    """
    (avisos, si han contestado los dos canales). El mismo aviso en los dos sale
    una vez. RequestException si uno falla y el otro no tiene ninguno: no se
    puede decir que no hay avisos.
    """
    fallos = []

    def o_nada(pedir):
        try:
            return pedir()
        except requests.RequestException as error:
            fallos.append(error)
            return []

    listas = en_paralelo(
        lambda: o_nada(_avisos_con_las_llegadas), lambda: o_nada(emt_avisos.obtener_avisos)
    )
    avisos = {}
    for aviso in listas[0] + listas[1]:
        # La fecha, leída: un canal escribe «9:00:00» y el otro «09:00:00».
        clave = (aviso.get("title", "").strip(), _fecha_emt(aviso.get("rssFrom")))
        avisos.setdefault(clave, aviso)
    if fallos and not avisos:
        raise fallos[0]
    return list(avisos.values()), not fallos


def _fecha_emt(texto):
    """'30/08/2026 10:45:00' -> datetime, o None si no viene o no se entiende."""
    try:
        return datetime.datetime.strptime(texto, "%d/%m/%Y %H:%M:%S")
    except (ValueError, TypeError):
        return None


ETIQUETAS_HTML = re.compile(r"<[^>]+>")


def _enlace_seguro(url):
    """El enlace del aviso solo si es http(s) y de la EMT; si no, None.

    Va a un href en el navegador, así que un «javascript:» sería código
    ejecutándose en Moom. No se exige https: los PDF están en
    feeds.emtmadrid.es:8082, que solo habla http (comprobado el 2026-12-09:
    por https falla el saludo TLS) y los 49 avisos de ese día lo usaban.
    """
    try:
        partes = urlsplit(url or "")
        host = partes.hostname or ""
    except ValueError:
        return None
    if partes.scheme not in ("http", "https"):
        return None
    if host != "emtmadrid.es" and not host.endswith(".emtmadrid.es"):
        return None
    return url


def _sin_html(texto):
    """
    Quita el HTML que EMT mete dentro del texto del aviso.

    Las 21 incidencias de hoy acaban con
    "<p><img src='.../00-Logo-RSS_Corporativo.png'/></p>": su logotipo
    corporativo, pensado para un lector de RSS. El panel pinta con
    textContent, así que no se interpretaba —no había riesgo de inyección—
    pero se leía literalmente, con etiquetas y todo, al final de cada aviso.

    Se quitan las etiquetas en vez de solo esa, porque el problema es que el
    campo viene en HTML y no en texto plano; hoy solo aparecen <p> e <img>, y
    ninguna en mitad de la frase, pero mañana puede aparecer otra.
    """
    if not texto:
        return ""

    # unescape después de quitar etiquetas: si no, un &lt;b&gt; escapado se
    # convertiría en etiqueta justo cuando ya no queda nada que la limpie.
    return html.unescape(ETIQUETAS_HTML.sub("", texto)).strip()


def _estado_de(incidencia, ahora):
    """
    En curso, programada o terminada, según su ventana de vigencia.

    Es lo único que hace útil esta lista. La API devuelve un arrastre de
    semanas —hoy, 20 de las 21 ya habían pasado— así que sin distinguir el
    estado se estarían enseñando avisos de cosas que ya ocurrieron.

    Cuando faltan las fechas se devuelve "desconocida" en vez de suponer: dar
    por terminada una incidencia que sigue activa es el error caro.
    """
    desde = _fecha_emt(incidencia.get("rssFrom"))
    hasta = _fecha_emt(incidencia.get("rssTo"))

    if desde is None or hasta is None:
        return "desconocida"

    if ahora < desde:
        return "programada"

    if ahora > hasta:
        return "terminada"

    return "en_curso"


@router.get("/incidencias")
def listar_incidencias(respuesta: Response):
    """
    Los avisos de servicio de la EMT, con su estado.

    Ejemplo de uso: GET /incidencias

    Cada una lleva un "estado" calculado aquí a partir de su ventana:
    "en_curso", "programada", "terminada" o "desconocida". Vienen ordenadas
    por eso mismo, porque lo que está pasando ahora es lo único que cambia una
    decisión en la parada.

    Solo los de la EMT. Los de Metro e interurbanos, en /crtm/avisos.
    """
    global _cache_incidencias, _incidencias_pedidas_en

    if (
        _cache_incidencias is None
        or time.time() - _incidencias_pedidas_en > SEGUNDOS_CACHE_INCIDENCIAS
    ):
        _cache_incidencias, completas = _avisos_de_los_dos_canales()
        _incidencias_pedidas_en = time.time()
        if not completas:
            _incidencias_pedidas_en -= SEGUNDOS_CACHE_INCIDENCIAS - SEGUNDOS_CACHE_INCIDENCIAS_A_MEDIAS

    # Las fechas de la EMT son hora de Madrid. Con datetime.now(), que en Vercel
    # es UTC, los avisos empezaban y acababan una o dos horas tarde.
    ahora = reloj_de_madrid(time.time())
    orden = {"en_curso": 0, "programada": 1, "desconocida": 2, "terminada": 3}

    incidencias = [
        {
            "titulo": i.get("title", ""),
            "descripcion": _sin_html(i.get("description", "")),
            "causa": i.get("cause", ""),
            "efecto": i.get("effect", ""),
            "desde": i.get("rssFrom", ""),
            "hasta": i.get("rssTo", ""),
            "estado": _estado_de(i, ahora),
            # El PDF oficial con el detalle y los planos del desvío.
            "masInfo": _enlace_seguro((i.get("moreInfo") or {}).get("@url")),
        }
        for i in _cache_incidencias
    ]

    incidencias.sort(key=lambda i: (orden.get(i["estado"], 9), i["desde"]))

    # Nada de CACHE_DATOS_ESTATICOS: un aviso de servicio no es el volcado
    # GTFS. Cinco minutos en el navegador, que es menos que su propio caché.
    # También en el CDN: el planificador espera a esta respuesta.
    respuesta.headers["Cache-Control"] = "public, max-age=300, s-maxage=300"

    # Los dos por separado, no sumados aquí: el panel los cuenta juntos para
    # decidir si enseña el botón, pero los distingue al escribir el título, y
    # no significan lo mismo —una está pasando y la otra todavía se puede
    # esquivar—.
    return {
        "incidencias": incidencias,
        "enCurso": sum(1 for i in incidencias if i["estado"] == "en_curso"),
        "programadas": sum(1 for i in incidencias if i["estado"] == "programada"),
    }


def _descontar(segundos, antiguedad):
    """Resta la antigüedad a una espera de EMT; lo que no sea número, tal cual."""
    if isinstance(segundos, bool) or not isinstance(segundos, (int, float)):
        return segundos
    return max(0, segundos - antiguedad)


def _con_fuenlabrada(stop_id, del_crtm):
    """
    Una parada por la que pasan urbanos de Fuenlabrada: los suyos, del directo
    de la EMTF, y los interurbanos, del CRTM. Si falla uno de los dos se enseña
    el otro (el CRTM no conoce todas estas paradas); pero si no queda nada que
    enseñar es un fallo, no «no hay autobuses».
    """
    def o_error(funcion):
        try:
            return funcion(), None
        except requests.RequestException as error:
            return None, error

    (crtm, fallo_crtm), (emtf, fallo_emtf) = en_paralelo(
        lambda: o_error(del_crtm), lambda: o_error(lambda: fuenlabrada.llegadas(stop_id, int(time.time())))
    )
    grupos, autobuses = emtf or ([], [])
    interurbanas = [l for l in (crtm[1] if crtm else []) if not fuenlabrada.es_de_fuenlabrada(l["line"]["codLine"])]
    grupos = agrupar_llegadas(interurbanas) + [{**g, "destino": presentar_nombre(g["destino"])} for g in grupos]
    # Que falle solo el CRTM en una parada sin interurbanos no es un fallo.
    solo_emtf = all(fuenlabrada.es_de_fuenlabrada(l) for l in LINEAS_POR_PARADA[stop_id])
    fallo = fallo_emtf or (None if solo_emtf else fallo_crtm)
    if fallo and not grupos:
        raise fallo

    return {
        "parada": PARADAS_POR_ID[stop_id]["nombre"],
        "codStop": stop_id,
        "llegadas": grupos,
        # Con posición de verdad, al contrario que los del CRTM: al mapa.
        "autobuses": [{**a, "destination": presentar_nombre(a["destination"])} for a in autobuses],
    }


@router.get("/parada/{stop_id}")
def llegadas_parada(stop_id: str):
    """
    Devuelve los autobuses que se acercan a la parada indicada.

    Ejemplo de uso: GET /parada/72              (parada urbana de EMT)
                    GET /parada/par_8_06002     (interurbana del CRTM)

    Las dos fuentes se sirven aquí porque para el frontend ambas son "una
    parada de autobús", pero cada una viene de una API distinta:

    - EMT: su propia API autenticada. Devolvemos su JSON tal cual, con las
      llegadas colgando de data[0].Arrive.
    - CRTM (ids "par_8_XXXXX"): la misma API pública que usamos para Metro.
      Devolvemos las llegadas ya agrupadas en "llegadas", igual que
      /metro/parada, para que el panel pueda pintarlas con el mismo código.

    Durante mucho tiempo aquí se respondía que el interurbano no tenía
    tiempo real. Resultó que sí lo tiene: la API del CRTM funciona por modo
    de transporte y el "8" del id es precisamente el del interurbano, solo
    que nunca se había probado contra ella. Lo que NO se puede saber es
    qué llegadas son en vivo y cuáles horario teórico: ver la cabecera de
    metro_client.py.
    """
    # Solo se aceptan ids que existan en el GTFS cargado. Además de dar un
    # 404 honesto en vez de un error de la API remota, esto cierra una vía
    # de abuso: el id se interpola en la RUTA de la URL de EMT (ver
    # obtener_llegadas_parada), así que un valor con "?" o con "../" dentro
    # cambiaba la petición que sale de aquí, y esa petición lleva nuestro
    # token. El host es fijo, o sea que nunca se pudo saltar a otro
    # dominio, pero sí alcanzar otras rutas de la propia API de EMT.
    #
    # En producción esto lo frenaba el edge de Vercel, que rechaza las
    # barras codificadas antes de llegar aquí; en local con uvicorn no hay
    # nada que lo pare, así que la comprobación tiene que estar en el
    # código. Es la misma validación que ya hacían los endpoints de Metro.
    if stop_id not in PARADAS_POR_ID:
        raise HTTPException(status_code=404, detail="Parada desconocida")

    if stop_id.startswith("par_"):
        # La API del CRTM solo entiende el código sin el prefijo del GTFS:
        # "par_8_06002" -> "8_06002". Misma traducción que en Metro.
        cod_parada = stop_id.replace("par_", "", 1)

        # Las dos llamadas a la vez: los tiempos ya no esperan a que la
        # información de la parada llegue para saber su stopType, porque
        # la API ignora ese parámetro (ver TIPO_PARADA_POR_DEFECTO).
        def del_crtm():
            return en_paralelo(
                lambda: obtener_info_estacion(cod_parada),
                lambda: obtener_tiempos_espera(cod_parada),
            )

        if fuenlabrada.para_en(stop_id):
            return _con_fuenlabrada(stop_id, del_crtm)

        info_parada, llegadas = del_crtm()

        return {
            "parada": presentar_nombre(info_parada["name"]),
            "codStop": stop_id,
            "llegadas": agrupar_llegadas(llegadas),
        }

    llegadas = obtener_llegadas_parada(stop_id)

    # Las incidencias se quitan de aquí ANTES de devolverlas, aunque vengan en
    # la misma respuesta de EMT.
    #
    # El motivo, medido: son 19 KB de los 22 que ocupa esta respuesta, o sea el
    # 87%. Y el poller la pide CADA 10 SEGUNDOS. Serviría dos docenas de avisos
    # de toda la red —la mayoría de semanas pasadas— a alguien que solo quiere
    # saber cuándo pasa su autobús, y encima con datos móviles en la calle.
    #
    # Para eso está /incidencias, que las sirve una vez y las cachea media
    # hora. Aquí solo estorban.
    # OJO: se copia antes de tocar nada. obtener_llegadas_parada() guarda esta
    # respuesta en su caché de 30s y /incidencias lee de esa MISMA caché, así
    # que hacer pop sobre el original le vaciaba los avisos a quien sí los
    # quiere. Pasó al escribir esto, y el síntoma era desconcertante:
    # /incidencias devolvía cero justo después de pedir una parada.
    if not (isinstance(llegadas.get("data"), list) and llegadas["data"]):
        return llegadas

    sin_incidencias = dict(llegadas)
    primero = {
        clave: valor for clave, valor in llegadas["data"][0].items() if clave != "Incident"
    }

    # Los destinos de EMT también vienen gritando ("ARTURO SORIA", "PIO XII").
    # Se rehace la lista en vez de tocar cada llegada porque estos objetos son
    # los de la caché de 30s de emt_client, por el mismo motivo que las
    # incidencias: escribir sobre ellos se lo lleva a quien lea después.
    #
    # estimateArrive cuenta desde que EMT contestó, y esta respuesta puede
    # salir de la caché de 30 s: sin descontar lo que lleva guardada, un
    # autobús a 90 s se anunciaba a 2 min, el error que hace perderlo. Es lo
    # mismo que ya corregía el planificador (_salidas_emt_en_vivo, en ruta.py).
    consultada = emt_client.consultada_en(stop_id)
    antiguedad = max(0, int(time.time() - consultada))
    if isinstance(primero.get("Arrive"), list):
        primero["Arrive"] = [
            {
                **llegada,
                "destination": presentar_nombre(llegada.get("destination")),
                "estimateArrive": _descontar(llegada.get("estimateArrive"), antiguedad),
            }
            if isinstance(llegada, dict)
            else llegada
            for llegada in primero["Arrive"]
        ]

    sin_incidencias["data"] = [primero, *llegadas["data"][1:]]
    # Para que «Actualizado hace N s» cuente desde la consulta a EMT y no
    # desde que llegó esta respuesta, que puede ser la misma de hace 29 s.
    sin_incidencias["antiguedad"] = antiguedad

    return sin_incidencias

"""
El planificador multimodal (/ruta). Cómo funciona: docs/planificador.md.
"""

import datetime
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, wait
from functools import lru_cache

import requests
from fastapi import APIRouter, HTTPException, Response

from backend import bicimad_client, emt_client, fuenlabrada
from backend.comun import LINEAS, LINEAS_POR_ID, PARADAS, PARADAS_POR_ID, en_paralelo
from backend.comun import medianoche_de_madrid as _medianoche_de_madrid
from backend.endpoints.cercanias import retraso_de
from backend.fuenlabrada import es_de_fuenlabrada
from backend.metro_client import obtener_tiempos_espera
from backend.planificador import (
    cargar_bicimad,
    estaciones_bicimad,
    patron_bici,
    trayectos_bicimad,
    afinar,
    aplicar_cortes,
    cortar_vias,
    vias_del_tramo,
    cargar_crtm,
    cargar_urbanos,
    cargar_emt,
    cargar_grafo,
    cargar_horario_ligero,
    frente_de_pareto,
    leer_ajustes,
    leer_horarios,
    leer_por_la_calle,
    pasillos,
    pasillo_abierto,
    pasillos_sin,
    patrones_cercanias,
    patrones_crtm,
    patrones_emt,
    patrones_ligero,
    patrones_metro,
    UN_DIA,
    raptor,
    red_de,
    saltar_paradas,
)
from backend.renfe_client import obtener_actualizaciones, obtener_horario

router = APIRouter()


# --- PLANIFICADOR MULTIMODAL ---
#
# Metro, Metro Ligero y Cercanías con RAPTOR. Cómo funciona, en lenguaje
# llano: docs/planificador.md. Aquí solo se hace lo que toca a la API: pedir
# los datos en vivo, cachear las redes y presentar el resultado.

# Los pasillos solo dependen de dónde están las estaciones: una vez, al
# arrancar (~20 ms).
ESTACIONES_BICI = estaciones_bicimad(cargar_bicimad())
# Las paradas y las estaciones de BiciMAD, para los nombres de los pasos.
PARADA_O_BICI = {**PARADAS_POR_ID, **{e["id"]: e for e in ESTACIONES_BICI}}
PASILLOS = pasillos(PARADAS + ESTACIONES_BICI, leer_ajustes())
POR_LA_CALLE = leer_por_la_calle()
HORARIO_PASILLOS = leer_horarios()

# Los grados con ascensor o rampa: los mismos que GRADOS_CON_SILLA en
# frontend/js/llegadas.js, que es lo que enseña el filtro del mapa.
GRADOS_CON_SILLA = {"universal", "solo_ascensor", "cercanias_trenes", "cercanias_estacion"}
# Las de tren que no están en las listas oficiales, aunque de muchas (todo
# Metro Ligero) solo sea que no se sabe: mandar a alguien a una estación sin
# ascensor es peor que darle un rodeo. Las paradas de autobús se quedan: toda
# la flota es accesible, y de la acera no hay dato en ningún sitio.
ESTACIONES_NO_ACCESIBLES = frozenset(
    p["id"] for p in PARADAS
    if p["fuente"] in ("METRO", "CERCANIAS") and p.get("accesibilidad") not in GRADOS_CON_SILLA
)

# Estaciones cerradas del todo, con su último día: los trenes pasan sin parar.
# A mano porque el aviso del CRTM no basta: el corte de la L10 entre Cuzco y
# Nuevos Ministerios termina el 11-1-2027, pero su texto dice que en Santiago
# Bernabéu no se para «hasta que finalicen las obras de remodelación,
# previsiblemente a finales del primer trimestre de 2027» (leído el
# 2026-12-23). La fecha es una previsión: revisarla en marzo de 2027.
ESTACIONES_CERRADAS = {"est_4_192": datetime.date(2027, 3, 31)}

# Para casar el destino de un tren en vivo del CRTM con una estación. Medido
# el 2026-12-08 en 8 estaciones: 66 de 75 trenes casan por el código del
# andén y los otros 9 por el nombre (los grandes intercambiadores tienen un
# codAnden que no es el de su destino); ninguno se quedó sin casar.
_METRO_POR_ANDEN = {p["codAnden"]: p["id"] for p in PARADAS if p["fuente"] == "METRO"}


def _sin_tildes(texto):
    texto = unicodedata.normalize("NFD", texto.upper()).encode("ascii", "ignore").decode()
    return " ".join(texto.replace("-", " ").split())


_METRO_POR_NOMBRE = {}
for _p in PARADAS:
    if _p["fuente"] == "METRO":
        _METRO_POR_NOMBRE.setdefault(_sin_tildes(_p["nombre"]), set()).add(_p["id"])


# Lo que se espera a los datos en vivo de la fase 2. El CRTM tarda de 0,4 a
# 3,5 s en la misma consulta (medido el 2026-12-08 en Sol, tres seguidas);
# esperar siempre al más lento haría que cada ruta tardase lo que su peor
# estación. Pasado este plazo se responde con lo que haya llegado, y las
# estaciones que faltan se quedan con la espera supuesta (marcadas como
# aproximadas): una ruta un poco menos exacta ya es mejor que una que no
# llega.
PLAZO_EN_VIVO = 1.5


def _en_vivo_con_plazo(tareas, plazo=PLAZO_EN_VIVO):
    """
    Como en_paralelo(), pero sin esperar más de `plazo` segundos (None: sin
    límite). Devuelve (resultados, pendientes): las que no han acabado dan
    None y cuentan como pendientes. Sus hilos siguen hasta su propio timeout
    (TIMEOUT_SEGUNDOS del cliente) y lo que traigan queda en la caché del
    cliente, que es lo que aprovecha la segunda llamada (completa=true).
    """
    ejecutor = ThreadPoolExecutor(max_workers=max(1, len(tareas)))
    futuros = [ejecutor.submit(tarea) for tarea in tareas]
    _, sin_acabar = wait(futuros, timeout=plazo)
    ejecutor.shutdown(wait=False, cancel_futures=True)
    resultados = [f.result() if f.done() and not f.exception() else None for f in futuros]
    return resultados, bool(sin_acabar)


@lru_cache(maxsize=4)
def _patrones_fijos(dia, medianoche):
    """Metro, Metro Ligero y los autobuses solo cambian con el día: se rehacen una vez por día."""
    return {
        **patrones_metro(cargar_grafo(), medianoche),
        **patrones_emt(cargar_emt(), dia, medianoche),
        **patrones_crtm(cargar_crtm(), dia, medianoche),
        **patrones_crtm(cargar_urbanos(), dia, medianoche),
        **patrones_ligero(cargar_horario_ligero(), dia, medianoche),
    }


_cache_patrones_cercanias = {}


def _patrones_de_cercanias(horario):
    """Uno por horario descargado (cambia cada madrugada; renfe_client lo cachea 1 h)."""
    clave = horario.get("generado")
    if clave not in _cache_patrones_cercanias:
        _cache_patrones_cercanias.clear()
        _cache_patrones_cercanias[clave] = patrones_cercanias(horario)
    return _cache_patrones_cercanias[clave]


def _salidas_metro_en_vivo(estacion):
    """
    [(línea, {estaciones del destino}, hora epoch)] de una estación de Metro.
    Si el CRTM falla, lista vacía: la ruta se queda con la espera supuesta.
    """
    try:
        trenes = obtener_tiempos_espera(PARADAS_POR_ID[estacion]["codAnden"])
    except requests.RequestException:
        return []
    salidas = []
    for tren in trenes:
        try:
            destinos = set(_METRO_POR_NOMBRE.get(_sin_tildes(tren["destination"]), set()))
            anden = _METRO_POR_ANDEN.get(tren["destinationStop"]["codStop"])
            if anden:
                destinos.add(anden)
            hora = int(datetime.datetime.fromisoformat(tren["time"]).timestamp())
            salidas.append((tren["line"]["codLine"], destinos, hora))
        except (KeyError, TypeError, ValueError):
            continue
    return salidas


def _salidas_crtm(parada):
    """
    [(línea, {parada de destino}, hora epoch)] de una parada interurbana,
    de la API del CRTM. Si falla, lista vacía: la ruta se queda con el horario.

    No se sabe si estas horas son en vivo (ver metro_client.py), pero son más
    recientes que nuestro volcado de julio. Medido el 2026-12-09 a las 17:05
    en 7 paradas: solo 3 de 24 llegadas coincidían al segundo con él; la 152C
    iba 13 min por delante en tres viajes seguidos, que parece un cambio de
    horario y no tráfico. Por eso se usan, pero el paso no dice «en vivo».
    """
    try:
        llegadas = obtener_tiempos_espera(parada.removeprefix("par_"))
    except requests.RequestException:
        return []
    salidas = []
    for llegada in llegadas:
        try:
            if es_de_fuenlabrada(llegada["line"]["codLine"]):
                continue  # las suyas, del directo de la EMTF
            salidas.append((
                f"CRTM-{llegada['line']['codLine']}",
                {f"par_{llegada['destinationStop']['codStop']}"},
                int(datetime.datetime.fromisoformat(llegada["time"]).timestamp()),
            ))
        except (KeyError, TypeError, ValueError):
            continue
    return salidas


# El número que da la API de la EMT ("27", "N1", "C03") es el
# route_short_name del GTFS, y no se repite entre líneas de la EMT.
_EMT_POR_NUMERO = {l["numero"]: l["id"] for l in LINEAS if l["fuente"] == "EMT"}

# La EMT pone 999999 en estimateArrive cuando el autobús está a más de 20 min
# (o no sabe cuándo llega). Eso no es una hora: se descarta.
MAXIMO_ESTIMACION_EMT = 3600


def _salidas_emt_en_vivo(parada):
    """
    [(id de línea, None, hora epoch)] de una parada de la EMT. Sin destinos
    (None): en una parada de la EMT cada línea pasa en un solo sentido
    (medido el 2026-12-09: 0 de 11.517 parejas línea-parada tienen los dos),
    así que la línea basta. Si la EMT falla, lista vacía.
    """
    try:
        datos = emt_client.obtener_llegadas_parada(parada)
    except requests.RequestException:
        return []
    # estimateArrive cuenta desde que se consultó, y la respuesta puede venir
    # de la caché de 30 s del cliente: se suma a esa hora, no a la de ahora.
    consultada = emt_client.consultada_en(parada)
    salidas = []
    try:
        llegadas = datos["data"][0].get("Arrive") or []
    except (KeyError, IndexError, TypeError):
        return []
    for llegada in llegadas:
        try:
            linea = _EMT_POR_NUMERO.get(llegada["line"])
            segundos = int(llegada["estimateArrive"])
        except (KeyError, TypeError, ValueError):
            continue
        if linea and 0 <= segundos < MAXIMO_ESTIMACION_EMT:
            salidas.append((linea, None, int(consultada) + segundos))
    return salidas


def _retrasos_cercanias():
    """{trip_id: segundos, o None si está cancelado}. Vacío si Renfe falla."""
    try:
        actualizaciones = obtener_actualizaciones()
    except requests.RequestException:
        return {}
    retrasos = {}
    for entidad in actualizaciones.get("entity", []):
        actualizacion = entidad.get("tripUpdate")
        if not actualizacion:
            continue
        viaje = actualizacion["trip"]["tripId"]
        if actualizacion["trip"].get("scheduleRelationship") == "CANCELED":
            retrasos[viaje] = None
        else:
            retraso = retraso_de(actualizacion)
            if retraso is not None:
                retrasos[viaje] = retraso
    return retrasos


# Como una línea más en los pasos; el azul de BiciMAD (decisión de Abril).
LINEA_BICI = {"numero": "BiciMAD", "color": "006CE0", "colorTexto": "FFFFFF", "fuente": "BICIMAD"}

# Bicis y anclajes que tiene que haber para contar con una estación. Dos y no
# uno: el estado llega con hasta 30 s de retraso (caché de bicimad_client) y
# la última bici se la puede llevar otro mientras andas. Un juicio.
MINIMO_BICIS = 2


def _trayectos_bici_ahora():
    """Los trayectos en bici posibles ahora mismo; {} si BiciMAD no responde."""
    try:
        estado = bicimad_client.obtener_disponibilidad()["data"]["stations"]
    except (requests.RequestException, KeyError, TypeError):
        return {}
    alquilan = {
        e["station_id"] for e in estado
        if e.get("is_installed") and e.get("is_renting") and (e.get("num_bikes_available") or 0) >= MINIMO_BICIS
    }
    devuelven = {
        e["station_id"] for e in estado
        if e.get("is_installed") and e.get("is_returning") and (e.get("num_docks_available") or 0) >= MINIMO_BICIS
    }
    return trayectos_bicimad(cargar_bicimad(), alquilan, devuelven)


def _presentar_paso(paso, patrones):
    def estacion(id_):
        sitio = PARADA_O_BICI[id_]
        # Las de BiciMAD con su posición: el navegador no las tiene en /paradas.
        extra = {"lat": sitio["lat"], "lon": sitio["lon"]} if sitio.get("fuente") == "BICIMAD" else {}
        return {"id": id_, "nombre": sitio["nombre"], **extra}
    if paso["tipo"] == "pasillo":
        return {
            "tipo": "pasillo",
            "desde": estacion(paso["desde"]),
            "hasta": estacion(paso["hasta"]),
            "segundos": paso["segundos"],
            "llegada": paso["llegada"],
            # True: sal a la calle; False: por dentro; None: no se sabe.
            "porLaCalle": POR_LA_CALLE.get(frozenset((paso["desde"], paso["hasta"]))),
        }
    patron = patrones[paso["patron"]]
    linea = LINEA_BICI if patron["linea"] == "BICIMAD" else LINEAS_POR_ID.get(patron["linea"], {})
    i = patron["paradas"].index(paso["desde"])
    j = patron["paradas"].index(paso["hasta"], i + 1)
    return {
        "tipo": "tren",
        "linea": {
            "id": patron["linea"],
            "numero": linea.get("numero"),
            "color": linea.get("color"),
            "colorTexto": linea.get("colorTexto"),
            "fuente": linea.get("fuente"),
        },
        "desde": estacion(paso["desde"]),
        "hasta": estacion(paso["hasta"]),
        # Hacia dónde va el tren, como se lee en el andén. En las circulares
        # el patrón acaba donde empieza y eso no orienta: se usa la parada
        # siguiente a la de bajada.
        "hacia": PARADA_O_BICI[patron["paradas"][-1] if patron["paradas"][0] != patron["paradas"][-1] else patron["paradas"][j]]["nombre"],
        "paradas": j - i,
        # Ids de las estaciones por las que pasa, para dibujarlo en el mapa.
        "recorrido": patron["paradas"][i:j + 1],
        "salida": paso["salida"],
        "llegada": paso["llegada"],
        "enVivo": paso["enVivo"],
        "aproximado": paso["aproximado"],
        "estimada": patron.get("estimada", False),
    }


# Cuántas estaciones de salida o de llegada se aceptan a la vez. El navegador
# manda las que tiene a un paseo razonable de donde estás o de adonde vas;
# en el centro de Madrid caben una decena a 15 minutos andando.
MAXIMO_ESTACIONES_EXTREMO = 20


def _estaciones_con_paseo(texto):
    """
    "est_4_323" o "est_4_323:240,cer_18001:600" -> {estación: segundos
    andando entre ella y el punto de salida o de llegada}.

    Así salir de casa o llegar a un museo no exige elegir estación: el
    navegador calcula el paseo a cada una de las cercanas (por las calles, en
    el propio dispositivo) y RAPTOR escoge. La posición exacta no viaja: solo
    estaciones y segundos.
    """
    resultado = {}
    trozos = [t for t in texto.split(",") if t]
    if not trozos or len(trozos) > MAXIMO_ESTACIONES_EXTREMO:
        raise HTTPException(status_code=422, detail=f"entre 1 y {MAXIMO_ESTACIONES_EXTREMO} estaciones")
    for trozo in trozos:
        estacion, _, segundos = trozo.partition(":")
        parada = PARADAS_POR_ID.get(estacion)
        if parada is None or red_de(parada) is None:
            raise HTTPException(status_code=404, detail=f"Estación desconocida: {estacion}")
        try:
            segundos = int(segundos or 0)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"segundos no válidos: {trozo}")
        if not 0 <= segundos <= 3 * 3600:
            raise HTTPException(status_code=422, detail=f"paseo fuera de rango: {trozo}")
        resultado[estacion] = min(segundos, resultado.get(estacion, segundos))
    return resultado


def _momento_elegido(para, dia, ahora):
    """La hora de `para` en epoch, o 422 si no es de hoy ni de mañana.

    Solo dos días: cada uno es una entrada de _patrones_fijos (~100 MB), y el
    horario de Cercanías tampoco cubre muchos más. Una hora ya pasada es
    ahora: mientras se elige, el reloj avanza.
    """
    try:
        elegida = datetime.datetime.strptime(para, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise HTTPException(status_code=422, detail="para debe ser AAAA-MM-DDTHH:MM")
    if not 0 <= (elegida.date() - dia).days <= 1:
        raise HTTPException(status_code=422, detail="para debe ser de hoy o de mañana")
    # ponytail: las dos noches al año del cambio de hora, desde las 3:00 sale
    # una hora desplazada, igual que los horarios de los patrones.
    medianoche = _medianoche_de_madrid(elegida.date())
    return max(ahora, medianoche + elegida.hour * 3600 + elegida.minute * 60)


# Cuánto antes de la hora límite se empieza a buscar. El viaje más largo de la
# región ronda las tres horas; un juicio.
MARGEN_PARA_LLEGAR = 4 * 3600


def _salir_lo_mas_tarde(calcular, ahora, limite):
    """
    (hora de salida, rutas) de la salida más tardía que llega antes de
    `limite`; sin rutas si ni saliendo ya se llega.

    RAPTOR solo busca hacia delante, pero salir más tarde nunca hace llegar
    antes, así que vale una bisección al minuto: 8 búsquedas de 25 a 90 ms.
    ponytail: optimiza la que llega antes; una con menos transbordos que
    obligue a salir antes no se ofrece. Haría falta una bisección por número
    de trenes.
    """
    def a_tiempo(inicio):
        return [r for r in calcular(inicio) if r["llegada"] <= limite]

    pronto = max(ahora, limite - MARGEN_PARA_LLEGAR)
    mejor = pronto, a_tiempo(pronto)
    if not mejor[1]:
        return mejor
    bien, mal = 0, (limite - pronto) // 60 + 1
    while mal - bien > 1:
        medio = (bien + mal) // 2
        rutas = a_tiempo(pronto + medio * 60)
        if rutas:
            bien, mejor = medio, (pronto + medio * 60, rutas)
        else:
            mal = medio
    return mejor


@router.get("/ruta")
def ruta(
    respuesta: Response,
    origen: str,
    destino: str,
    fecha: str,
    segundos: int,
    completa: bool = False,
    andando: int = 0,
    cerradas: str = "",
    tachadas: str = "",
    modo_tachadas: str = "corte",
    para: str = "",
    llegar: bool = False,
    accesible: bool = False,
    tramos: str = "",
    sin_parada: str = "",
):
    """
    Rutas entre estaciones de Metro, Metro Ligero o Cercanías, saliendo
    ahora: la que menos trenes usa y, de las demás, solo las que llegan
    antes.

    Ejemplo de uso:
        GET /ruta?origen=est_90_58&destino=cer_98305&fecha=2026-12-08&segundos=66900
        GET /ruta?origen=est_4_323:240,est_4_324:540&destino=est_90_58:300&...

    origen, destino: una estación, o varias con los segundos andando desde
              tu punto de salida o hasta tu punto de llegada
              ("id:segundos", separadas por comas, como mucho
              MAXIMO_ESTACIONES_EXTREMO). Cada ruta dice cuánto se anda al
              principio y al final (paseoInicial, paseoFinal), y su llegada
              ya cuenta el paseo final.

    fecha:    el día en Madrid (AAAA-MM-DD).
    segundos: los que han pasado desde la medianoche de Madrid. Con eso el
              backend sabe cuándo empieza el día sin base de datos de zonas
              horarias, que en Vercel no hay.
    completa: false (por defecto) espera a los datos en vivo como mucho
              PLAZO_EN_VIVO; true, a todos. Decisión de Abril (2026-12-08):
              enseñar antes unas rutas rápidas y correctas, y si la respuesta
              dice "pendientes", pedir la completa y reordenar.
    andando:  segundos hasta llegar a pie a la estación de origen (0 si ya
              estás). Las rutas salen de ahí, no de ahora.
    cerradas: ids de línea separados por comas ("METRO-4__2___,CERCANIAS-C10").
              "EMT" cierra todas las líneas de la EMT.
    tachadas: ids de estación separados por comas.
    modo_tachadas: "corte" (la vía queda cortada) o "paso" (los trenes pasan
              sin parar). Ver aplicar_cortes() en planificador.py.
    para:     otra hora en vez de ahora, de reloj de Madrid y de hoy o de
              mañana ("2026-12-24T08:30", lo que da un datetime-local). Sin
              datos en vivo ni BiciMAD: lo de ahora no dice nada de entonces.
    llegar:   true si `para` es la hora a la que hay que estar allí. Se busca
              la salida más tardía que llega a tiempo.

    accesible: true para subir, bajar y cambiar solo en estaciones que se
              sabe que son accesibles (ver ESTACIONES_NO_ACCESIBLES). Sin bici.

    tramos:   tramos sin servicio, "linea:estacion:estacion" separados por
              comas. Los manda el navegador (salen de /crtm/avisos y
              /cercanias/avisos) y no se
              miran aquí: así quien no se fíe del aviso puede no mandarlo, y
              /ruta no espera a la web del CRTM. "tramosEvitados" en la
              respuesta son los que han cambiado algo: por los que pasaría
              alguna ruta si no estuvieran cortados.

    sin_parada: paradas que una línea tiene suprimidas, "linea:parada"
              separadas por comas ("EMT-037:1381"). También del navegador, de
              los avisos de /incidencias.

    "ahora" en la respuesta es la hora desde la que cuenta la ruta: la de
    verdad, la elegida o, con `llegar`, a la que hay que salir.

    Las rutas van de la que llega antes a la que llega después: si una que
    tardó en afinarse resulta mejor, pasa la primera.

    Dos fases (docs/planificador.md): RAPTOR con los datos guardados, en
    milisegundos, y luego cada ruta se rehace con los trenes de Metro en vivo
    en las estaciones donde se sube y los retrasos de Cercanías. Las horas
    que salen de Metro sin dato en vivo van marcadas como aproximadas.
    """
    # Lo buscado y la ruta son de quien pregunta: ni el navegador ni el CDN
    # deben guardarlos (auditoría de seguridad, hallazgo 22).
    respuesta.headers["Cache-Control"] = "no-store"
    paseos_origen = _estaciones_con_paseo(origen)
    paseos_destino = _estaciones_con_paseo(destino)
    try:
        dia = datetime.date.fromisoformat(fecha)
    except ValueError:
        raise HTTPException(status_code=422, detail="fecha debe ser AAAA-MM-DD")
    if not 0 <= segundos <= 25 * 3600:
        raise HTTPException(status_code=422, detail="segundos fuera de rango")
    if not 0 <= andando <= 3 * 3600:
        raise HTTPException(status_code=422, detail="andando fuera de rango")
    if modo_tachadas not in ("corte", "paso"):
        raise HTTPException(status_code=422, detail="modo_tachadas debe ser corte o paso")
    lineas_cerradas = [l for l in cerradas.split(",") if l]
    estaciones_tachadas = [e for e in tachadas.split(",") if e]
    # Un tope para que nadie mande miles: en la realidad son una o dos.
    if len(lineas_cerradas) > 100 or len(estaciones_tachadas) > 100:
        raise HTTPException(status_code=422, detail="demasiados cortes")
    for estacion in estaciones_tachadas:
        if estacion not in PARADAS_POR_ID or red_de(PARADAS_POR_ID[estacion]) is None:
            raise HTTPException(status_code=404, detail=f"Estación desconocida: {estacion}")

    tramos_cortados = [tuple(tramo.split(":")) for tramo in tramos.split(",") if tramo]
    if len(tramos_cortados) > 20 or any(len(tramo) != 3 for tramo in tramos_cortados):
        raise HTTPException(status_code=422, detail="tramos debe ser linea:estacion:estacion, 20 como mucho")

    suprimidas = [tuple(par.split(":")) for par in sin_parada.split(",") if par]
    # En los avisos de la EMT, una supresión lleva como mucho unas decenas de líneas.
    if len(suprimidas) > 200 or any(len(par) != 2 for par in suprimidas):
        raise HTTPException(status_code=422, detail="sin_parada debe ser linea:parada, 200 como mucho")
    saltos = {}
    for linea, parada in suprimidas:
        saltos.setdefault(linea, set()).add(parada)

    ahora = int(time.time())
    # La medianoche sale de la fecha, no del reloj del navegador. Antes era
    # round((ahora - segundos) / 3600) * 3600, y la fecha y esa medianoche
    # son la clave de _patrones_fijos, que cuesta ~0,3 s de CPU y unos 100 MB
    # por entrada: con cualquier fecha o cualquier `segundos` se podía obligar
    # a rehacerla en cada petición (auditoría de seguridad, hallazgos 17 y
    # 21). Ahora hay una medianoche por fecha, y la fecha tiene que ser la de
    # ahora: con segundos <= 25 h quedan dos o tres posibles, que caben en la
    # caché. Las 3 h de margen son para un reloj de móvil desviado, que antes
    # funcionaba y no debe pasar a dar error.
    medianoche = _medianoche_de_madrid(dia)
    if abs((ahora - segundos) - medianoche) > 3 * 3600:
        raise HTTPException(status_code=422, detail="fecha y segundos no corresponden a ahora en Madrid")

    momento = _momento_elegido(para, dia, ahora) if para else ahora
    if para:
        dia = datetime.date.fromisoformat(para[:10])
        medianoche = _medianoche_de_madrid(dia)

    # Sin el horario de Cercanías se planifica igual con Metro y Metro
    # Ligero, y se dice: mejor una ruta sin Cercanías que ninguna.
    def horario_o_nada():
        try:
            return obtener_horario()
        except requests.RequestException:
            return {}

    horario, de_fuenlabrada = en_paralelo(horario_o_nada, lambda: fuenlabrada.patrones_o_nada(dia))
    cercanias = momento <= horario.get("hasta", 0)
    patrones = {
        **_patrones_fijos(dia, medianoche),
        **de_fuenlabrada,
        **(_patrones_de_cercanias(horario) if cercanias else {}),
    }

    cerradas_ese_dia = [e for e, ultimo in ESTACIONES_CERRADAS.items() if dia <= ultimo]

    # Quien sale de casa llega a cada estación pasado su paseo (lo calcula el
    # navegador): un tren que pasa antes no le sirve. `andando` es la forma
    # antigua, con una sola estación, y se suma a todas.
    def con_ajustes(patrones):
        patrones = aplicar_cortes(patrones, lineas_cerradas, estaciones_tachadas, modo_tachadas)
        patrones = aplicar_cortes(patrones, (), cerradas_ese_dia, "paso")
        patrones = saltar_paradas(patrones, saltos)
        # «paso»: el tren cruza la estación igual, solo que ahí no se puede
        # subir ni bajar.
        return aplicar_cortes(patrones, (), ESTACIONES_NO_ACCESIBLES, "paso") if accesible else patrones

    # Los tramos, antes que lo demás: con «accesible» puede haberse quitado ya
    # la estación donde empieza el corte, y no se encontraría.
    enteros = patrones
    vias = {tramo: vias_del_tramo(enteros, *tramo) for tramo in tramos_cortados}
    for tramo in tramos_cortados:
        patrones = cortar_vias(patrones, tramo[0], vias[tramo])
    patrones = con_ajustes(patrones)
    # Con otro nombre: con_ajustes() lee estaciones_tachadas, y tramos_evitados()
    # la vuelve a llamar; añadirlas ahí cortaba la vía en cada una. Las de
    # ESTACIONES_CERRADAS conservan sus pasillos: a su puerta se llega andando
    # desde el autobús, y es lo que hay que ofrecer a quien la pone de destino.
    sin_pasillos = [*estaciones_tachadas, *ESTACIONES_NO_ACCESIBLES] if accesible else estaciones_tachadas

    def cerrado(a, b, hora):
        horario = HORARIO_PASILLOS.get(frozenset((a, b)))
        return horario is not None and not pasillo_abierto(horario, (hora - medianoche) % UN_DIA)

    pasillos_abiertos = pasillos_sin(PASILLOS, sin_pasillos)

    def origenes_desde(inicio):
        return {e: inicio + andando + s for e, s in paseos_origen.items()}

    def tramos_evitados(inicio):
        """Los cortes que cambian este viaje. Cuesta otra búsqueda (25-90 ms),
        solo si hay cortes: avisar del de la otra punta de Madrid es ruido."""
        if not any(vias.values()):
            return []
        sin_cortar = con_ajustes(enteros)
        pasa_por = set()
        for r in raptor(sin_cortar, pasillos_abiertos, origenes_desde(inicio), paseos_destino, cerrado=cerrado):
            for p in (p for p in r["pasos"] if p["tipo"] == "tren"):
                if sin_cortar[p["patron"]]["linea"] not in {t[0] for t in tramos_cortados}:
                    continue
                # El patrón entero, no el recortado por los ajustes: a ese le
                # pueden faltar paradas y sus vías no casarían.
                # Cada recorte añade «~n» al id, y los del CRTM ya llevan uno.
                id_ = p["patron"]
                while id_ not in enteros:
                    id_ = id_.rpartition("~")[0]
                entero = enteros[id_]
                paradas = entero["paradas"]
                i = paradas.index(p["desde"])
                recorrido = paradas[i:paradas.index(p["hasta"], i) + 1]
                pasa_por |= {(entero["linea"], frozenset(par)) for par in zip(recorrido, recorrido[1:])}
        return [":".join(t) for t in tramos_cortados if any((t[0], via) in pasa_por for via in vias[t])]

    def afinar_todas(crudas, patrones, inicio, en_vivo, retrasos):
        origenes = origenes_desde(inicio)
        afinadas = []
        for r in crudas:
            primera, ultima = r["pasos"][0]["desde"], r["pasos"][-1]["hasta"]
            afinada = afinar(r, patrones, origenes[primera], en_vivo, retrasos)
            if afinada:
                # La llegada de verdad es a donde vas, no a la estación.
                afinada["llegada"] += paseos_destino[ultima]
                afinada["paseoInicial"] = origenes[primera] - inicio
                afinada["paseoFinal"] = paseos_destino[ultima]
                afinadas.append(afinada)
        return afinadas

    def ordenar(afinadas):
        return sorted(frente_de_pareto(afinadas), key=lambda r: r["llegada"])

    if para:
        def con_horario(inicio):
            crudas = raptor(patrones, pasillos_abiertos, origenes_desde(inicio), paseos_destino, cerrado=cerrado)
            return ordenar(afinar_todas(crudas, patrones, inicio, {}, {}))

        inicio, rutas = _salir_lo_mas_tarde(con_horario, ahora, momento) if llegar else (momento, con_horario(momento))
        return {
            "ahora": inicio,
            "cercanias": cercanias,
            "pendientes": False,
            "rutas": [_presentar_ruta(r, patrones) for r in rutas],
            "rutasBici": [],
            "tramosEvitados": tramos_evitados(inicio),
        }

    origenes = origenes_desde(ahora)
    rutas = raptor(patrones, pasillos_abiertos, origenes, paseos_destino, cerrado=cerrado)

    trenes = [p for r in rutas for p in r["pasos"] if p["tipo"] == "tren"]
    # Dónde se sube a algo por frecuencia: a Metro se le pregunta al CRTM y a
    # la EMT, a la EMT (sus paradas no tienen codAnden).
    def subidas(prefijo):
        return sorted({
            p["desde"] for p in trenes
            if patrones[p["patron"]]["linea"].startswith(prefijo) and not es_de_fuenlabrada(patrones[p["patron"]]["linea"])
        })

    consultas = [(e, _salidas_metro_en_vivo) for e in subidas("METRO-")]
    consultas += [(e, _salidas_emt_en_vivo) for e in subidas("EMT-")]
    consultas += [(e, _salidas_crtm) for e in subidas("CRTM-")]
    hay_cercanias = any(patrones[p["patron"]]["linea"].startswith("CERCANIAS-") for p in trenes)
    tareas = [lambda e=e, f=f: f(e) for e, f in consultas]
    if hay_cercanias:
        tareas.append(_retrasos_cercanias)
    if any(es_de_fuenlabrada(patrones[p["patron"]]["linea"]) for p in trenes):
        tareas.append(lambda: fuenlabrada.retrasos(de_fuenlabrada))
    # BiciMAD va en el mismo lote y con el mismo plazo: antes se pedía después
    # y sin plazo, así que si tardaba, tardaba toda la ruta aunque no llevase
    # bici (auditoría de seguridad, hallazgo 21). Si no llega, esta respuesta
    # sale sin bici y la completa la trae (su cliente la guarda 30 s).
    if not accesible:
        tareas.append(_trayectos_bici_ahora)
    resultados, pendientes = _en_vivo_con_plazo(tareas, None if completa else PLAZO_EN_VIVO)
    bici = {} if accesible else resultados.pop() or {}
    en_vivo = {e: r for (e, _), r in zip(consultas, resultados) if r}
    # Los ids de viaje de Renfe y de la EMTF no se parecen: caben juntos.
    retrasos = {}
    for r in resultados[len(consultas):]:
        retrasos.update(r or {})

    rutas = ordenar(afinar_todas(rutas, patrones, ahora, en_vivo, retrasos))

    # BiciMAD, aparte y nunca primero (decisión de Abril): otra pasada con
    # los trayectos en bici, y solo salen las que usan la bici y ninguna ruta
    # sin ella iguala o mejora en hora y en número de tramos. Los tramos de
    # transporte de estas rutas se afinan con lo que ya se consultó en vivo.
    en_bici = []
    if bici:
        crudas = raptor(patrones, pasillos_abiertos, origenes, paseos_destino,
                        cerrado=cerrado, bici=bici)
        con_bici = dict(patrones)
        for r in crudas:
            for p in r["pasos"]:
                if p["tipo"] == "tren" and p["patron"] not in con_bici:
                    con_bici[p["patron"]] = patron_bici(p["patron"], bici)
        usa_bici = lambda r: any(p["tipo"] == "tren" and con_bici[p["patron"]]["linea"] == "BICIMAD" for p in r["pasos"])
        frente = frente_de_pareto(rutas + afinar_todas([r for r in crudas if usa_bici(r)], con_bici, ahora, en_vivo, retrasos))
        en_bici = sorted((r for r in frente if usa_bici(r)), key=lambda r: r["llegada"])
        patrones = con_bici

    return {
        "ahora": ahora,
        "cercanias": cercanias,
        "pendientes": pendientes,
        "rutas": [_presentar_ruta(r, patrones) for r in rutas],
        # Las de BiciMAD van aparte: nunca la primera opción (Abril).
        "rutasBici": [_presentar_ruta(r, patrones) for r in en_bici],
        "tramosEvitados": tramos_evitados(ahora),
    }


def _presentar_ruta(r, patrones):
    return {
        "llegada": r["llegada"],
        "trenes": r["trenes"],
        "aproximada": r["aproximada"],
        "paseoInicial": r["paseoInicial"],
        "paseoFinal": r["paseoFinal"],
        "pasos": [_presentar_paso(p, patrones) for p in r["pasos"]],
    }

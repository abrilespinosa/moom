"""
Lo que comparten los endpoints: los datos del volcado cargados en memoria
al arrancar, la normalización de nombres que llegan de las APIs en vivo y
algunas utilidades. Se separó de main.py el 2026-12-09.
"""

import calendar
import datetime
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor

from backend.gtfs_loader import (
    cargar_accesibilidad,
    cargar_calendario_afluencia,
    cargar_horarios,
    cargar_lineas,
    cargar_todas_las_paradas,
    titular,
)

PARADAS = cargar_todas_las_paradas()

# La accesibilidad se mezcla aquí, al arrancar, en vez de meterla en
# paradas.json: la generan dos scripts distintos, y así regenerar el callejero
# tras un volcado GTFS nuevo no borra la lista de accesibilidad, que se
# mantiene a mano y no viene de ningún GTFS.
#
# Solo la llevan las estaciones de Metro y de Cercanías que están en las
# listas oficiales (la de Cercanías, cruzada además con el GTFS). Las
# demás no llevan el campo, que es distinto de llevarlo a "no": de la mayoría
# no se sabe, y decir "no accesible" sin saberlo sería tan dañino como decir
# "accesible" sin saberlo.
_ACCESIBILIDAD = cargar_accesibilidad()

# Se comprueba la fuente y no solo el id: hay 9 intercambiadores (Moncloa,
# Plaza de Castilla, Príncipe Pío...) que aparecen DOS veces en el callejero
# con el MISMO id, una vez desde el volcado del CRTM y otra desde el de Metro,
# en idénticas coordenadas. Sin este filtro, la copia de autobús también salía
# marcada como accesible, y las listas son de tren. De las paradas de autobús
# no se sabe nada: el 100% accesible de EMT e interurbanos es de la FLOTA.
for _parada in PARADAS:
    if _parada["fuente"] not in ("METRO", "CERCANIAS"):
        continue

    _grado = _ACCESIBILIDAD.get(_parada["id"])
    if _grado is not None:
        _parada["accesibilidad"] = _grado

# Diccionario id -> parada, para búsquedas rápidas por id en vez de
# recorrer las 13.533 paradas cada vez que el endpoint de Metro necesita
# encontrar el codAnden de una estación.
PARADAS_POR_ID = {parada["id"]: parada for parada in PARADAS}

# Las líneas con su recorrido de paradas, construidas desde el GTFS al
# arrancar (alrededor de un segundo). Si faltan los archivos pesados que no
# van al repositorio, la lista queda vacía y la búsqueda por línea se
# desactiva sola, sin afectar al resto de la aplicación.
LINEAS = cargar_lineas()
LINEAS_POR_ID = {linea["id"]: linea for linea in LINEAS}

# Qué líneas paran en cada parada, sacado de los recorridos que ya están en
# memoria. Lo usa el buscador para poner los distintivos de línea bajo cada
# resultado («¿me sirve esta parada?») sin tener que abrirla. Las 21 líneas
# sin recorrido no aparecen: no hay de dónde saber por dónde pasan.
LINEAS_POR_PARADA = {}
for _linea in LINEAS:
    for _sentido in _linea["sentidos"]:
        for _parada in _sentido["paradas"]:
            _ids = LINEAS_POR_PARADA.setdefault(_parada, [])
            if _linea["id"] not in _ids:
                _ids.append(_linea["id"])

# Los horarios de paso, indexados por el mismo id de línea. Se cargan una vez
# aquí, como todo lo demás del volcado.
HORARIOS = cargar_horarios()

# Los días especiales (festivos, Nochebuena, Orgullo...) de los años que vienen,
# para la afluencia de la EMT. Los perfiles de cada línea se leen al pedirlos.
CALENDARIO_AFLUENCIA = cargar_calendario_afluencia()


def en_paralelo(*funciones):
    """
    Ejecuta varias funciones a la vez y devuelve sus resultados en orden.

    Sirve para las peticiones que necesitan dos datos del CRTM que no
    dependen entre sí (la información de la estación y sus tiempos de
    espera). Encadenadas, la espera es la suma de las dos; lanzadas a la
    vez, la de la más lenta. Con un servidor que tarda entre 0,1s y 4,5s
    en la misma consulta, esa diferencia se nota en el panel.

    Los endpoints de FastAPI que las llaman son funciones normales (def y
    no async def), así que ya se ejecutan en un hilo del pool de FastAPI;
    estos dos hilos de más solo viven lo que dura la petición.

    Si alguna función lanza una excepción, .result() la vuelve a lanzar
    aquí, igual que si se hubiera llamado directamente.
    """
    with ThreadPoolExecutor(max_workers=len(funciones)) as ejecutor:
        futuros = [ejecutor.submit(funcion) for funcion in funciones]
        return [futuro.result() for futuro in futuros]


# --- NOMBRES QUE LLEGAN DE LAS APIS EN VIVO ---
#
# Arreglar el GTFS no bastó, y conviene entender por qué: los destinos y el
# nombre de la estación del panel NO salen del volcado, salen de la respuesta
# del CRTM y de la de EMT en cada consulta. Y esas vienen gritando:
# {"estacion": "ALSACIA", "destino": "CUATRO CAMINOS"} y "ARTURO SORIA".
#
# Se arregla aquí y no en los clientes porque esto es presentación, que es lo
# que le toca a main.py.
#
# Además de bajar las mayúsculas se intenta recuperar la ortografía buena
# buscando el nombre entre las paradas que ya tenemos, donde las tildes de
# Metro están repuestas. Así "PINAR DE CHAMARTIN" sale "Pinar de Chamartín" y
# no "Pinar de Chamartin", que es lo máximo que puede dar titular() sola.
def _indice_de_nombres():
    """
    Forma normalizada -> la grafía buena.

    Cuando hay varias candidatas gana la de METRO, y no es arbitrario: las de
    Metro pasaron por scripts/precalcular_nombres_metro.py y tienen las tildes
    repuestas y verificadas, mientras que una parada de bus puede llamarse
    igual y venir sin ellas. Pasaba de verdad con Pinar de Chamartín, que sin
    esta preferencia salía "Pinar de Chamartin".

    Si sigue habiendo empate después de eso, se descarta la entrada: elegir
    sería adivinar, y el nombre se queda con lo que dé titular().
    """
    candidatas = {}

    for parada in PARADAS:
        clave = _sin_tildes(parada["nombre"])
        candidatas.setdefault(clave, {"METRO": set(), "otras": set()})
        grupo = "METRO" if parada["fuente"] == "METRO" else "otras"
        candidatas[clave][grupo].add(parada["nombre"])

    indice = {}

    for clave, grupos in candidatas.items():
        preferidas = grupos["METRO"] or grupos["otras"]

        if len(preferidas) == 1:
            indice[clave] = next(iter(preferidas))

    return indice


def _sin_tildes(texto):
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    sin_marcas = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", sin_marcas).strip()


# Se construye una sola vez, en el import, como el resto de los datos.
NOMBRES_CONOCIDOS = _indice_de_nombres()


def presentar_nombre(texto):
    """"CUATRO CAMINOS" -> "Cuatro Caminos"; "PINAR DE CHAMARTIN" -> con tilde."""
    if not texto:
        return texto

    return NOMBRES_CONOCIDOS.get(_sin_tildes(texto)) or titular(texto)


def agrupar_llegadas(llegadas):
    """
    Agrupa las llegadas que devuelve la API del CRTM por LÍNEA + destino, que
    es como las presenta el panel: una tarjeta por línea y sentido.

    Lo usan tanto Metro como el interurbano, porque la API devuelve la misma
    estructura para los dos modos.

    Agrupar solo por destino no bastaría: en una estación de trasbordo el
    destino no dice de qué línea es cada vehículo, y esa es justo la
    información que necesita el distintivo de color de cada tarjeta.
    """
    grupos = {}

    for llegada in llegadas:
        cod_line = llegada["line"]["codLine"]
        destino = llegada["destination"]
        clave = (cod_line, destino)

        if clave not in grupos:
            grupos[clave] = {
                "codLine": cod_line,
                "linea": llegada["line"]["shortDescription"],
                "destino": presentar_nombre(destino),
                "tiempos": [],
            }

        grupos[clave]["tiempos"].append(llegada["time"])

    return list(grupos.values())


def medianoche_de_madrid(dia):
    """Las 00:00 de `dia` en Madrid, en epoch, sin tzdata (no está en Vercel).

    Regla de la UE: hora de verano (UTC+2) desde el último domingo de marzo
    hasta el último de octubre, cambiando a la 01:00 UTC; a medianoche del
    domingo de marzo aún es invierno y a la del de octubre aún es verano.
    El test la compara día a día con zoneinfo.
    """
    def ultimo_domingo(mes):
        fin = datetime.date(dia.year, mes, 31)
        return fin - datetime.timedelta(days=(fin.weekday() + 1) % 7)

    verano = ultimo_domingo(3) < dia <= ultimo_domingo(10)
    return calendar.timegm(dia.timetuple()) - (7200 if verano else 3600)


# Cuánto puede guardarse una respuesta que no cambia mientras el servidor
# viva. Son los datos del volcado GTFS: paradas, líneas y colores. No se
# parecen en nada a los tiempos de llegada, que caducan en segundos.
#
# Dos plazos porque son dos cachés distintas: max-age es la del navegador y
# s-maxage la del CDN de Vercel. Al navegador se le da una hora —si
# regeneras el GTFS, quien tenga la página abierta lo verá pronto— y al CDN
# un día, porque Vercel vacía su caché en cada despliegue y ahí no hay
# riesgo de servir datos viejos.
#
# Lo que se gana no es tanto el ancho de banda como las visitas repetidas:
# hoy cada carga ejecuta la función y baja 247 KB (x-vercel-cache: MISS);
# con esto, la segunda visita no descarga nada.
CACHE_DATOS_ESTATICOS = "public, max-age=3600, s-maxage=86400"


def reloj_de_madrid(ahora):
    """La hora de pared de Madrid (datetime sin zona) en el epoch `ahora`.

    datetime.now() no sirve: en Vercel el reloj va en UTC.
    ponytail: las dos madrugadas del cambio de hora, desviado una hora desde
    la 01:00 UTC hasta medianoche, igual que los horarios del planificador.
    """
    dia = datetime.datetime.fromtimestamp(ahora, datetime.timezone.utc).date() + datetime.timedelta(days=1)
    if medianoche_de_madrid(dia) > ahora:
        dia -= datetime.timedelta(days=1)
    return datetime.datetime.combine(dia, datetime.time()) + datetime.timedelta(seconds=ahora - medianoche_de_madrid(dia))


def plano(texto):
    """En minúsculas, sin tildes ni signos: para comparar nombres."""
    texto = unicodedata.normalize("NFD", texto.lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in texto if not unicodedata.combining(c))).strip()


def estaciones_citadas(texto, nombres):
    """
    Los ids de las estaciones que nombra un aviso, en el orden del texto.
    `nombres`: {id: formas (ya pasadas por plano()) de llamarla}.
    """
    resto, halladas = f" {plano(texto)} ", {}
    # De más largo a más corto, y borrando lo encontrado: «Santiago Bernabéu»
    # no puede contar además como otra estación que se llame como un trozo.
    for nombre, estacion in sorted(((n, e) for e, formas in nombres.items() for n in formas), key=lambda par: -len(par[0])):
        lugar = resto.find(f" {nombre} ")
        if lugar >= 0:
            halladas.setdefault(estacion, lugar)
            resto = resto.replace(f" {nombre} ", f" {'#' * len(nombre)} ")
    return sorted(halladas, key=halladas.get)

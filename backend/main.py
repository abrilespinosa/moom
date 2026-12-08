"""
main.py

Servidor web (API) que expone los datos de EMT Madrid en una URL local,
para que el futuro frontend (mapa en el navegador) pueda consultarlos.

Cómo arrancarlo (desde la raíz del proyecto, en terminal):
    uvicorn backend.main:app --reload

Luego puedes visitar en el navegador, por ejemplo:
    http://127.0.0.1:8000/parada/72
"""

import datetime
import html
import re
import unicodedata
import time
from concurrent.futures import ThreadPoolExecutor, wait
from functools import lru_cache

import requests
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from backend.emt_client import incidencias_de, obtener_llegadas_parada
from backend.gtfs_loader import (
    cargar_accesibilidad,
    cargar_afluencia_linea,
    cargar_calendario_afluencia,
    cargar_todas_las_paradas,
    cargar_colores_lineas_metro,
    cargar_formas,
    cargar_horarios,
    cargar_lineas,
    DECIMALES_COORDENADAS,
    titular,
)
from backend.bicimad_client import obtener_catalogo, obtener_disponibilidad
from backend.renfe_client import obtener_actualizaciones, obtener_horario, obtener_posiciones
from backend.planificador_metro import cargar_grafo, calcular_rutas
from backend.planificador import (
    afinar,
    aplicar_cortes,
    cargar_horario_ligero,
    frente_de_pareto,
    leer_ajustes,
    leer_por_la_calle,
    pasillos,
    pasillos_sin,
    patrones_cercanias,
    patrones_ligero,
    patrones_metro,
    raptor,
    red_de,
)
from backend.metro_client import (
    obtener_info_estacion,
    obtener_info_linea,
    obtener_tiempos_espera,
    obtener_posicion_trenes,
)

# Esta variable "app" es el corazón de FastAPI: representa nuestro servidor.
# Uvicorn (el programa que lo ejecuta) busca específicamente una variable
# llamada "app" en este archivo.
app = FastAPI(title="Moom API")

# CORS solo para desarrollo. En el despliegue el frontend y la API comparten
# dominio (la API cuelga de /api, ver vercel.json), así que el navegador ni
# llega a hacer la comprobación: producción no necesita ninguna de estas
# reglas. Quedan acotadas a los dos orígenes locales con los que se trabaja
# —el servidor estático del frontend y uvicorn— en vez del "*" de antes,
# que dejaba a cualquier página leer esta API desde el navegador.
#
# Solo GET: no hay un solo endpoint que escriba nada.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_methods=["GET"],
    allow_headers=["*"],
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


@app.exception_handler(requests.RequestException)
def fallo_de_api_externa(peticion: Request, excepcion: requests.RequestException):
    """
    Convierte cualquier fallo de red contra EMT o el CRTM en un 503 con
    mensaje, en vez del 500 pelado que salía antes.

    Un único manejador para todos los endpoints porque el fallo es siempre
    el mismo: ninguna de estas rutas hace nada más que hablar con una API
    externa. requests.RequestException es la clase madre de todo lo que
    pueden lanzar los dos clientes — el Timeout que ahora sí puede saltar,
    la conexión rechazada, y el HTTPError de raise_for_status cuando la API
    responde con un 4xx o 5xx propio.

    503 y no 500 porque describe lo que de verdad pasa: no está roto
    nuestro código, está caída (o lenta) una API de la que dependemos.
    El frontend lo distingue por el código, sin leer el cuerpo.

    Las excepciones que ocurren dentro de en_paralelo() llegan igual aquí:
    .result() las vuelve a lanzar en el hilo del endpoint.
    """
    # flush=True porque cuando la salida no es una terminal (un servidor
    # desplegado, o uvicorn redirigido a un fichero) Python la almacena en
    # un búfer: sin esto, el aviso se pierde justo en el caso en el que
    # hace falta, que es depurar un fallo en producción. Comprobado.
    print(
        f"[api externa] {peticion.url.path}: {type(excepcion).__name__}: {excepcion}",
        flush=True,
    )

    return JSONResponse(
        status_code=503,
        content={
            "error": "api_externa_no_disponible",
            "mensaje": (
                "El servicio de datos en tiempo real no responde ahora mismo. "
                "Inténtalo de nuevo en unos segundos."
            ),
        },
    )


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


@app.get("/paradas")
def listar_paradas(respuesta: Response):
    """
    Devuelve todas las paradas de las tres redes (id, nombre, lat, lon).
    """
    respuesta.headers["Cache-Control"] = CACHE_DATOS_ESTATICOS
    return PARADAS

# Cuántas paradas devuelve /paradas/cerca si no se pide otra cosa. El
# frontend no manda la posición exacta sino el centro de una celda de ~1 km
# (ver dibujarParadasCercanas en app.js), así que el círculo tiene que ser lo
# bastante ancho para contener las paradas de cualquier punto de la celda.
# Medido: con 100, la más cercana y las 10 primeras coinciden con las de la
# posición exacta en 400 de 400 casos; con 40 fallaban 8 y 60. Siguen siendo
# unos KB frente a los 254 de la lista completa.
PARADAS_CERCANAS_POR_DEFECTO = 100
MAXIMO_PARADAS_CERCANAS = 200


def _distancia_aproximada(lat1, lon1, lat2, lon2):
    """
    Distancia al cuadrado en un plano, sin raíz ni trigonometría.

    Aquí NO hace falta la distancia real: solo hay que ORDENAR, y la raíz
    cuadrada es monótona, así que ordenar por el cuadrado da el mismo orden y
    se ahorra 13.533 raíces por petición.

    El coseno de la latitud corrige que un grado de longitud en Madrid mide
    unos 0,76 de lo que mide uno de latitud; sin él, "lo más cercano" saldría
    estirado en sentido este-oeste. Se toma como constante porque la ciudad
    entera cabe en medio grado y la variación es despreciable.
    """
    ESTRECHAMIENTO_EN_MADRID = 0.76

    dlat = lat1 - lat2
    dlon = (lon1 - lon2) * ESTRECHAMIENTO_EN_MADRID

    return dlat * dlat + dlon * dlon


@app.get("/paradas/cerca")
def paradas_cerca(respuesta: Response, lat: float, lon: float, limite: int = PARADAS_CERCANAS_POR_DEFECTO):
    """
    Las paradas más próximas a un punto, ordenadas de más cerca a más lejos.

    Ejemplo de uso: GET /paradas/cerca?lat=40.4168&lon=-3.7038

    Existe por quien abre esto de pie en una parada. /paradas devuelve las
    13.533 de las tres redes, que son 254 KB comprimidos, y hasta que no
    llegan no hay ni buscador ni marcadores. Con buena cobertura no se nota;
    con la de una marquesina bajo un edificio, es la diferencia entre útil e
    inservible.

    Esto pesa unos pocos KB y permite empezar a usar la aplicación mientras la
    lista completa sigue viajando por detrás.

    NO sustituye a /paradas: el buscador necesita el callejero entero para
    encontrar una parada del otro lado de la ciudad.
    """
    # Acotado por arriba: sin esto, un limite=999999 recorre y serializa la
    # lista entera, que es justo lo que este endpoint viene a evitar.
    limite = max(1, min(limite, MAXIMO_PARADAS_CERCANAS))

    cercanas = sorted(
        PARADAS,
        key=lambda parada: _distancia_aproximada(lat, lon, parada["lat"], parada["lon"]),
    )[:limite]

    # Misma caché que el resto del volcado GTFS: son datos estáticos. Cambia
    # con las coordenadas, pero la URL las lleva, así que cada punto tiene su
    # propia entrada de caché. Como el frontend las manda redondeadas a una
    # celda de ~1 km, son pocas entradas y la caché del CDN acierta de verdad.
    respuesta.headers["Cache-Control"] = CACHE_DATOS_ESTATICOS

    return cercanas


@app.get("/lineas")
def listar_lineas(respuesta: Response):
    """
    Devuelve todas las líneas de las tres redes, SIN su recorrido.

    Ejemplo de uso: GET /lineas

    El recorrido se deja fuera a propósito: son casi 30.000 identificadores
    de parada entre las 603 líneas, y el buscador solo necesita el número,
    el nombre y el color para filtrar mientras se escribe. Las paradas se
    piden aparte, ya en /linea/{id}, cuando se elige una concreta.

    El número de línea NO es único entre redes: hay 21 que se repiten, como
    la 1 y la 2, que existen a la vez en EMT y en Metro. Por eso cada línea
    lleva su "fuente", y el "id" la incluye como prefijo.
    """
    respuesta.headers["Cache-Control"] = CACHE_DATOS_ESTATICOS

    return [
        {clave: linea[clave] for clave in linea if clave != "sentidos"}
        for linea in LINEAS
    ]


@app.get("/paradas/lineas")
def lineas_de_cada_parada(respuesta: Response):
    """
    Para cada parada, los ids de las líneas que paran en ella.

    Ejemplo de uso: GET /paradas/lineas
        {"72": ["EMT-005", "EMT-014", ...], "est_4_323": ["METRO-4__2___"]}

    Va aparte de /paradas a propósito: son 51 KB comprimidos que el buscador
    no necesita para arrancar, así que el frontend los pide DESPUÉS del
    callejero y los distintivos aparecen en cuanto llegan. Meterlos en
    /paradas habría retrasado un 20% la primera pintura del mapa.
    Solo ids: número y color ya los trae /lineas.
    """
    respuesta.headers["Cache-Control"] = CACHE_DATOS_ESTATICOS

    return LINEAS_POR_PARADA


# 3 MB en memoria, cargados al pedir la primera forma y no al arrancar: el
# arranque en frío ya cuesta lo suyo (ver CLAUDE.md) y la mayoría de
# instancias no van a dibujar ninguna ruta.
_formas = None


@app.get("/linea/{cod_linea}/forma")
def forma_linea(cod_linea: str, respuesta: Response):
    """
    El trazado real de una línea de autobús, por las calles, en cada sentido.

    Ejemplo de uso: GET /linea/EMT-027/forma
        {"sentidos": {"0": [[40.4, -3.7], ...], "1": [...]}}

    Lo pinta el mapa al pulsar una llegada. Las claves de "sentidos" son el
    direction_id del GTFS, las mismas que "sentido" en /linea/{id}. Una línea
    que existe pero sin forma (24 de las 590 de bus, y todo Metro) devuelve
    "sentidos" vacío: no es un error, simplemente no hay qué dibujar.
    """
    global _formas
    if cod_linea not in LINEAS_POR_ID:
        raise HTTPException(status_code=404, detail=f"Línea desconocida: {cod_linea}")

    if _formas is None:
        _formas = cargar_formas()

    respuesta.headers["Cache-Control"] = CACHE_DATOS_ESTATICOS
    return {"sentidos": _formas.get(cod_linea, {})}


@app.get("/linea/{cod_linea}")
def recorrido_linea(cod_linea: str, respuesta: Response):
    """
    Devuelve una línea con sus paradas en orden, un bloque por sentido.

    Ejemplo de uso: GET /linea/EMT-027

    Las paradas salen con id y nombre. El nombre se resuelve aquí, contra
    las paradas que ya tenemos cargadas, para que el frontend pueda pintar
    la lista sin cruzar nada por su cuenta; el id le sirve luego para
    seleccionar esa parada y ver sus llegadas.
    """
    linea = LINEAS_POR_ID.get(cod_linea)

    if linea is None:
        # Sin cabecera de caché a propósito: no tiene sentido guardar durante
        # un día que una línea no existe. Si aparece en el próximo volcado,
        # la respuesta buena tiene que llegar ya.
        return {
            "encontrada": False,
            "mensaje": "No se encontró esa línea.",
        }

    # Es un dato del volcado GTFS, igual de estático que /paradas o /lineas, y
    # se pedía sin cachear: cada vez que alguien abría el recorrido de una
    # línea se ejecutaba la función y se volvía a bajar la respuesta entera,
    # con los nombres de parada ya resueltos.
    respuesta.headers["Cache-Control"] = CACHE_DATOS_ESTATICOS

    sentidos = [
        {
            # El direction_id del GTFS: es la clave con la que /linea/{id}/forma
            # da el trazado de este mismo sentido.
            "sentido": sentido["sentido"],
            # El letrero del GTFS viene en mayúsculas («CUATRO CAMINOS»): se
            # presenta igual que los destinos en vivo, con tildes repuestas.
            "destino": presentar_nombre(sentido["destino"]),
            "paradas": [
                {
                    "id": id_parada,
                    # Si una parada del recorrido ya no está en stops.txt
                    # (los volcados de líneas y de paradas no siempre van a
                    # la par), la listamos igual en vez de romper el orden.
                    "nombre": PARADAS_POR_ID.get(id_parada, {}).get(
                        "nombre", "Parada desconocida"
                    ),
                }
                for id_parada in sentido["paradas"]
            ],
        }
        for sentido in linea["sentidos"]
    ]

    return {
        "encontrada": True,
        **{clave: linea[clave] for clave in linea if clave != "sentidos"},
        "sentidos": sentidos,
    }


# El CRTM publica en su web la tabla de horarios de cada línea como imagen,
# una por sentido, con el diagrama del recorrido y las notas al pie. Es la
# misma hoja que reparten en papel, y es mejor que cualquier tabla que podamos
# construir nosotros: trae los tipos de día incluso en las 101 líneas cuyo GTFS
# no los distingue.
#
# El patrón, deducido de la página de la línea 191 y comprobado en 60 líneas de
# las dos redes (100% de acierto, ambos sentidos):
#
#     https://www.crtm.es/datos_lineas/horarios/{MODO}{NUMERO}H{1|2}.png
#
# El modo va delante del número: 8 para el interurbano y 6 para la EMT. Metro
# NO tiene imágenes (404 en todas las probadas), lo cual es coherente: publica
# frecuencias, no horas de paso.
URL_HORARIOS_CRTM = "https://www.crtm.es/datos_lineas/horarios"

# OJO, las dos redes no se construyen igual, y es un error fácil:
#
# - El route_id del CRTM YA LLEVA el modo delante ("8__191___" -> "8191"), así
#   que solo hay que quitarle los guiones bajos. Añadirle el 8 otra vez daba
#   "88191" y un 404.
# - El de EMT es solo el número ("103"), así que ahí sí hay que anteponer su
#   modo, que es el 6.
MODO_QUE_HAY_QUE_ANTEPONER = {"CRTM": "", "EMT": "6"}


def _imagenes_de_horario(cod_linea):
    """
    Las dos imágenes oficiales de una línea, o None si esa red no las publica.

    No se comprueba que existan: sería una petición a la web del CRTM por cada
    apertura de línea, y el frontend ya se entera solo si una imagen no carga.
    """
    fuente, _, route_id = cod_linea.partition("-")

    if fuente not in MODO_QUE_HAY_QUE_ANTEPONER:
        return None

    codigo = MODO_QUE_HAY_QUE_ANTEPONER[fuente] + route_id.replace("_", "")

    return [
        {"sentido": "Ida", "url": f"{URL_HORARIOS_CRTM}/{codigo}H1.png"},
        {"sentido": "Vuelta", "url": f"{URL_HORARIOS_CRTM}/{codigo}H2.png"},
    ]


@app.get("/linea/{cod_linea}/horarios")
def horarios_linea(cod_linea: str, respuesta: Response):
    """
    Los horarios de paso de una línea, por sentido y tipo de día.

    Ejemplo de uso: GET /linea/CRTM-8__191___/horarios

    Va aparte de /linea/{id} a propósito: el recorrido se pide siempre al abrir
    una línea, y los horarios solo si se despliegan. Son datos distintos, de
    tamaño distinto, y no tiene sentido pagar los dos cuando se quiere uno.

    El campo "tipo" dice qué se está devolviendo, y NO es un detalle de
    implementación que el frontend pueda ignorar:

    - "horas": salidas reales, como las publica el CRTM para el interurbano.
    - "frecuencias": franjas con su intervalo ("de 6:00 a 9:00, cada 5 min"),
      que es lo único que publican EMT y Metro. Enseñarlo como si fueran horas
      de paso sería inventarse una precisión que el origen no tiene.

    Y "sinTiposDeDia" avisa de que el volcado no distingue laborable de sábado
    ni de domingo para esa línea. Son 101 de las 340 del CRTM, así que no es un
    caso raro: el panel tiene que decirlo en vez de dar a entender que solo hay
    un horario.
    """
    if cod_linea not in LINEAS_POR_ID:
        raise HTTPException(status_code=404, detail="Línea desconocida")

    horarios = HORARIOS.get(cod_linea)

    if horarios is None:
        # La línea existe pero no tiene horarios en el volcado. Es el mismo
        # caso que las 21 sin recorrido: se responde con honestidad en vez de
        # con un 404, que daría a entender que la línea no existe.
        return {"disponible": False, "sentidos": []}

    respuesta.headers["Cache-Control"] = CACHE_DATOS_ESTATICOS

    return {
        "disponible": True,
        # Las imágenes oficiales van primero cuando existen: traen el diagrama
        # del recorrido, las notas al pie y los tipos de día incluso en las
        # líneas cuyo GTFS no los distingue. La tabla de abajo se queda como
        # alternativa: pesa unos KB frente a 300-800 de la imagen, y un lector
        # de pantalla no puede leer un PNG.
        "imagenes": _imagenes_de_horario(cod_linea),
        **horarios,
    }


# Una por línea abierta; 64 cubren de sobra las que se miran en un rato, y
# acotarla evita que la memoria crezca con cada línea distinta.
@lru_cache(maxsize=64)
def _afluencia_de(cod_linea):
    return cargar_afluencia_linea(cod_linea)


def _perfil_del_dia(datos, dia):
    """
    Las 31 horas de viajeros por autobús de un día, y de dónde salen.

    Un día especial usa el perfil de ese mismo evento en otros años; si la
    línea no tiene datos de ese evento (no circulaba, o es un festivo que esos
    años cayó en domingo), cae al perfil normal, y si era festivo, al de
    domingo, que es como se comporta.
    """
    evento = CALENDARIO_AFLUENCIA.get("especiales", {}).get(dia.isoformat())
    if evento and evento["clave"] in datos["especiales"]:
        return datos["especiales"][evento["clave"]], "evento", evento

    tipo = {5: "SA", 6: "FE"}.get(dia.weekday(), "LA")
    if evento and "nombre" in evento:
        tipo = "FE"
    semana = min(dia.isocalendar()[1], 52)
    horas = datos["normal"].get(tipo, [[None] * 31] * 52)[semana - 1]
    return horas, tipo, evento


@app.get("/linea/{cod_linea}/afluencia")
def afluencia_linea(cod_linea: str, fecha: str, respuesta: Response):
    """
    Lo concurrida que suele ir una línea de la EMT un día concreto, por horas.

    Ejemplo de uso: GET /linea/EMT-027/afluencia?fecha=2026-12-24

    Es una PREDICCIÓN por histórico (2023-2025), no un dato en vivo, en
    viajeros por autobús: las subidas de la línea en una hora divididas entre
    los autobuses que circulaban. Para un día normal, su semana del año y las
    dos vecinas; para un día especial, el mismo evento de otros años.

    La fecha la manda el frontend, que sabe qué día es en Madrid: así el
    servidor no depende de tener la base de datos de zonas horarias.

    - "porAutobus": 31 horas de SERVICIO, de 0 a 30, porque los búhos siguen
      perteneciendo a su día pasada la medianoche.
    - "madrugada": las horas 24 a 30 del día ANTERIOR, que son las que
      circulan de 0:00 a 6:00 de la fecha pedida.
    - "umbrales": dónde pasa la línea de tranquila a normal y de normal a
      concurrida; son los terciles de sus propias horas normales.
    - "perfil": "evento" o el tipo de día (LA, SA, FE) que se ha usado.
    - "evento": el día especial, si lo es, con "cortes" si suele haber calles
      cortadas, porque entonces el nivel engaña: baja aunque haya gente.

    Solo la EMT publica estos datos: el resto responde "disponible": false.
    """
    if cod_linea not in LINEAS_POR_ID:
        raise HTTPException(status_code=404, detail="Línea desconocida")

    try:
        dia = datetime.date.fromisoformat(fecha)
    except ValueError:
        raise HTTPException(status_code=400, detail="Fecha no válida (AAAA-MM-DD)")

    datos = _afluencia_de(cod_linea)

    if datos is None or datos.get("umbrales") is None:
        return {"disponible": False}

    horas, perfil, evento = _perfil_del_dia(datos, dia)
    anterior, _, _ = _perfil_del_dia(datos, dia - datetime.timedelta(days=1))

    if evento:
        evento = {**evento, "cortes": evento["clave"] in CALENDARIO_AFLUENCIA.get("conCortes", [])}

    respuesta.headers["Cache-Control"] = CACHE_DATOS_ESTATICOS

    return {
        "disponible": True,
        "fecha": dia.isoformat(),
        "porAutobus": horas,
        "madrugada": anterior[24:],
        "umbrales": datos["umbrales"],
        "perfil": perfil,
        "evento": evento,
        "desde": CALENDARIO_AFLUENCIA.get("desde"),
        "hasta": CALENDARIO_AFLUENCIA.get("hasta"),
    }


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

_cache_incidencias = None
_incidencias_pedidas_en = 0.0


def _fecha_emt(texto):
    """'30/08/2026 10:45:00' -> datetime, o None si no viene o no se entiende."""
    try:
        return datetime.datetime.strptime(texto, "%d/%m/%Y %H:%M:%S")
    except (ValueError, TypeError):
        return None


ETIQUETAS_HTML = re.compile(r"<[^>]+>")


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


@app.get("/incidencias")
def listar_incidencias(respuesta: Response):
    """
    Los avisos de servicio de la EMT, con su estado.

    Ejemplo de uso: GET /incidencias

    Cada una lleva un "estado" calculado aquí a partir de su ventana:
    "en_curso", "programada", "terminada" o "desconocida". Vienen ordenadas
    por eso mismo, porque lo que está pasando ahora es lo único que cambia una
    decisión en la parada.

    Solo hay de EMT: ni el CRTM ni Metro publican incidencias por esta vía.
    """
    global _cache_incidencias, _incidencias_pedidas_en

    if (
        _cache_incidencias is None
        or time.time() - _incidencias_pedidas_en > SEGUNDOS_CACHE_INCIDENCIAS
    ):
        crudas = incidencias_de(obtener_llegadas_parada(PARADA_PARA_INCIDENCIAS))
        _cache_incidencias = crudas
        _incidencias_pedidas_en = time.time()

    ahora = datetime.datetime.now()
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
            "masInfo": (i.get("moreInfo") or {}).get("@url"),
        }
        for i in _cache_incidencias
    ]

    incidencias.sort(key=lambda i: (orden.get(i["estado"], 9), i["desde"]))

    # Nada de CACHE_DATOS_ESTATICOS: un aviso de servicio no es el volcado
    # GTFS. Cinco minutos en el navegador, que es menos que su propio caché.
    respuesta.headers["Cache-Control"] = "public, max-age=300"

    # Los dos por separado, no sumados aquí: el panel los cuenta juntos para
    # decidir si enseña el botón, pero los distingue al escribir el título, y
    # no significan lo mismo —una está pasando y la otra todavía se puede
    # esquivar—.
    return {
        "incidencias": incidencias,
        "enCurso": sum(1 for i in incidencias if i["estado"] == "en_curso"),
        "programadas": sum(1 for i in incidencias if i["estado"] == "programada"),
    }


@app.get("/")
def inicio():
    """
    Ruta raíz, solo para confirmar que el servidor está vivo.
    Visitar http://127.0.0.1:8000/ debería mostrar este mensaje.
    """
    return {"mensaje": "Moom API funcionando. Prueba /parada/{numero_de_parada}"}


@app.get("/parada/{stop_id}")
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
        info_parada, llegadas = en_paralelo(
            lambda: obtener_info_estacion(cod_parada),
            lambda: obtener_tiempos_espera(cod_parada),
        )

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
    if isinstance(primero.get("Arrive"), list):
        primero["Arrive"] = [
            {**llegada, "destination": presentar_nombre(llegada.get("destination"))}
            if isinstance(llegada, dict)
            else llegada
            for llegada in primero["Arrive"]
        ]

    sin_incidencias["data"] = [primero, *llegadas["data"][1:]]

    return sin_incidencias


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


@app.get("/metro/parada/{cod_stop}/lineas")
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


@app.get("/metro/parada/{cod_stop}")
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
    grupos_llegadas = agrupar_llegadas(trenes)

    return {
        "estacion": presentar_nombre(info_estacion["name"]),
        "codStop": cod_stop,
        # El filtrado de líneas que no son de Metro vive en
        # lineas_de_metro_de(), que comparte con /metro/parada/{id}/lineas.
        "codLines": lineas_de_metro_de(info_estacion),
        "llegadas": grupos_llegadas,
    }


@app.get("/metro/linea/{cod_line}/vehiculos")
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


@app.get("/metro/lineas/colores")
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


@app.get("/metro/ruta")
def ruta_metro(
    origen: str,
    destino: str,
    cerradas: str = "",
    tachadas: str = "",
    modo_tachadas: str = "corte",
    transbordo: int | None = None,
    espera: int | None = None,
    criterio: str = "rapida",
):
    """
    La ruta más rápida en Metro entre dos estaciones y hasta 3 alternativas.

    Ejemplo de uso:
        GET /metro/ruta?origen=est_90_21&destino=est_90_14
                       &cerradas=4__6___,4__10___
                       &tachadas=est_90_58&modo_tachadas=paso

    cerradas:      líneas que no circulan, por código ("4__6___"), separadas
                   por comas.
    tachadas:      estaciones (est_...) separadas por comas.
    modo_tachadas: "corte" (la vía queda cortada) o "paso" (los trenes pasan
                   sin parar: no se sube, ni se baja, ni se transborda).
    transbordo:    segundos andando entre andenes por defecto; los
                   intercambiadores con tiempo propio lo conservan.
    espera:        segundos de espera al subir; sin él, la mitad del
                   intervalo de la línea.
    criterio:      "rapida" o "menos_transbordos".

    Todo responde desde memoria, sin llamar al CRTM: el grafo es un JSON de
    16 KB que sale de scripts/precalcular_grafo_metro.py. Los tiempos son
    medianas de día laborable y las esperas, medias: no hay horarios reales
    de salida (Metro solo publica frecuencias). La Línea 3 va marcada como
    "estimado" porque el GTFS no trae ninguno de sus viajes; ver
    backend/data/ajustes_metro/l3_estimada.csv.
    """
    grafo = cargar_grafo()
    estaciones = {e for s in grafo["servicios"].values() for t in s["tramos"] for e in t[:2]}
    lineas = {s["linea"] for s in grafo["servicios"].values()}

    lista_cerradas = [c for c in cerradas.split(",") if c]
    lista_tachadas = [t for t in tachadas.split(",") if t]

    for estacion in [origen, destino, *lista_tachadas]:
        if estacion not in estaciones:
            raise HTTPException(status_code=404, detail=f"Estación de Metro desconocida: {estacion}")
    for linea in lista_cerradas:
        if linea not in lineas:
            raise HTTPException(status_code=404, detail=f"Línea de Metro desconocida: {linea}")
    if modo_tachadas not in ("corte", "paso"):
        raise HTTPException(status_code=422, detail='modo_tachadas debe ser "corte" o "paso"')
    if criterio not in ("rapida", "menos_transbordos"):
        raise HTTPException(status_code=422, detail='criterio debe ser "rapida" o "menos_transbordos"')

    rutas = calcular_rutas(
        origen,
        destino,
        cerradas=lista_cerradas,
        tachadas=lista_tachadas,
        modo_tachadas=modo_tachadas,
        transbordo=transbordo,
        espera_inicial=espera,
        criterio=criterio,
    )

    # Los nombres se resuelven aquí y no en el planificador: es presentación,
    # y PARADAS_POR_ID ya los trae arreglados (ver titular()).
    nombre = lambda estacion: PARADAS_POR_ID[estacion]["nombre"]
    for ruta in rutas:
        for tramo in ruta["tramos"]:
            tramo["paradas"] = [{"id": p, "nombre": nombre(p)} for p in tramo["paradas"]]
            tramo["hacia"] = tramo["hacia"] and nombre(tramo["hacia"])
        for paso in ruta["transbordos"]:
            paso["nombre"] = nombre(paso["estacion"])

    return {"versionGtfs": grafo["versionGtfs"], "rutas": rutas}


# --- PLANIFICADOR MULTIMODAL ---
#
# Metro, Metro Ligero y Cercanías con RAPTOR. Cómo funciona, en lenguaje
# llano: docs/planificador.md. Aquí solo se hace lo que toca a la API: pedir
# los datos en vivo, cachear las redes y presentar el resultado.

# Los pasillos solo dependen de dónde están las estaciones: una vez, al
# arrancar (~20 ms).
PASILLOS = pasillos(PARADAS, leer_ajustes())
POR_LA_CALLE = leer_por_la_calle()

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
    ejecutor = ThreadPoolExecutor(max_workers=len(tareas))
    futuros = [ejecutor.submit(tarea) for tarea in tareas]
    _, sin_acabar = wait(futuros, timeout=plazo)
    ejecutor.shutdown(wait=False, cancel_futures=True)
    resultados = [f.result() if f.done() and not f.exception() else None for f in futuros]
    return resultados, bool(sin_acabar)


@lru_cache(maxsize=4)
def _patrones_fijos(dia, medianoche):
    """Metro y Metro Ligero solo cambian con el día: se rehacen una vez por día."""
    return {
        **patrones_metro(cargar_grafo(), medianoche),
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
            retraso = _retraso_de(actualizacion)
            if retraso is not None:
                retrasos[viaje] = retraso
    return retrasos


def _presentar_paso(paso, patrones):
    estacion = lambda id_: {"id": id_, "nombre": PARADAS_POR_ID[id_]["nombre"]}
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
    linea = LINEAS_POR_ID.get(patron["linea"], {})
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
        "hacia": PARADAS_POR_ID[patron["paradas"][-1] if patron["paradas"][0] != patron["paradas"][-1] else patron["paradas"][j]]["nombre"],
        "paradas": j - i,
        # Ids de las estaciones por las que pasa, para dibujarlo en el mapa.
        "recorrido": patron["paradas"][i:j + 1],
        "salida": paso["salida"],
        "llegada": paso["llegada"],
        "enVivo": paso["enVivo"],
        "aproximado": paso["aproximado"],
        "estimada": patron.get("estimada", False),
    }


@app.get("/ruta")
def ruta(
    origen: str,
    destino: str,
    fecha: str,
    segundos: int,
    completa: bool = False,
    andando: int = 0,
    cerradas: str = "",
    tachadas: str = "",
    modo_tachadas: str = "corte",
):
    """
    Rutas entre dos estaciones de Metro, Metro Ligero o Cercanías, saliendo
    ahora: la que menos trenes usa y, de las demás, solo las que llegan
    antes.

    Ejemplo de uso:
        GET /ruta?origen=est_90_58&destino=cer_98305&fecha=2026-12-08&segundos=66900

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
    tachadas: ids de estación separados por comas.
    modo_tachadas: "corte" (la vía queda cortada) o "paso" (los trenes pasan
              sin parar). Ver aplicar_cortes() en planificador.py.

    Las rutas van de la que llega antes a la que llega después: si una que
    tardó en afinarse resulta mejor, pasa la primera.

    Dos fases (docs/planificador.md): RAPTOR con los datos guardados, en
    milisegundos, y luego cada ruta se rehace con los trenes de Metro en vivo
    en las estaciones donde se sube y los retrasos de Cercanías. Las horas
    que salen de Metro sin dato en vivo van marcadas como aproximadas.
    """
    for estacion in (origen, destino):
        parada = PARADAS_POR_ID.get(estacion)
        if parada is None or red_de(parada) is None:
            raise HTTPException(status_code=404, detail=f"Estación desconocida: {estacion}")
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

    ahora = int(time.time())
    # Madrid está a una o dos horas justas de UTC, así que su medianoche cae
    # en hora en punto: redondear quita el desfase entre el reloj del
    # navegador y el del servidor, y deja una clave estable para la caché.
    medianoche = round((ahora - segundos) / 3600) * 3600

    # Sin el horario de Cercanías se planifica igual con Metro y Metro
    # Ligero, y se dice: mejor una ruta sin Cercanías que ninguna.
    try:
        horario = obtener_horario()
        cercanias = ahora <= horario.get("hasta", 0)
    except requests.RequestException:
        horario, cercanias = None, False
    patrones = {**_patrones_fijos(dia, medianoche), **(_patrones_de_cercanias(horario) if cercanias else {})}

    # Quien sale de casa llega a la estación de origen pasado el paseo
    # (andando, que calcula el navegador): un tren que pasa antes no le sirve.
    salida = ahora + andando
    patrones = aplicar_cortes(patrones, lineas_cerradas, estaciones_tachadas, modo_tachadas)
    rutas = raptor(patrones, pasillos_sin(PASILLOS, estaciones_tachadas), {origen: salida}, {destino: 0})

    trenes = [p for r in rutas for p in r["pasos"] if p["tipo"] == "tren"]
    estaciones_metro = sorted({p["desde"] for p in trenes if patrones[p["patron"]]["tipo"] == "frecuencia"})
    hay_cercanias = any(patrones[p["patron"]]["linea"].startswith("CERCANIAS-") for p in trenes)
    tareas = [lambda e=e: _salidas_metro_en_vivo(e) for e in estaciones_metro]
    if hay_cercanias:
        tareas.append(_retrasos_cercanias)
    resultados, pendientes = _en_vivo_con_plazo(tareas, None if completa else PLAZO_EN_VIVO) if tareas else ([], False)
    en_vivo = {e: r for e, r in zip(estaciones_metro, resultados) if r}
    retrasos = (resultados[-1] or {}) if hay_cercanias else {}

    afinadas = [afinar(r, patrones, salida, en_vivo, retrasos) for r in rutas]
    rutas = sorted(frente_de_pareto([r for r in afinadas if r]), key=lambda r: r["llegada"])

    return {
        "ahora": ahora,
        "cercanias": cercanias,
        "pendientes": pendientes,
        "rutas": [
            {
                "llegada": r["llegada"],
                "trenes": r["trenes"],
                "aproximada": r["aproximada"],
                "pasos": [_presentar_paso(p, patrones) for p in r["pasos"]],
            }
            for r in rutas
        ],
    }


# --- CERCANÍAS ---
#
# El horario dice qué trenes pasan por cada estación; el directo de Renfe, si
# van con retraso, si se han cancelado y dónde están. Se cruzan por trip_id,
# que es el mismo en los dos (ver scripts/precalcular_cercanias.py).

# Cuánto hacia delante se miran trenes, y cuánto hacia atrás: un tren con 53
# minutos de retraso (se vio el 5-12) sigue por llegar aunque su hora del
# horario ya haya pasado.
VENTANA_CERCANIAS = 90 * 60
MAXIMO_TRENES_CERCANIAS = 10

# Se construye una vez por cada horario descargado, no en cada petición.
_indice_horario = (None, {})


def _pasos_por_estacion(horario):
    """estación -> [(hora programada, trip_id)], ordenado por hora."""
    global _indice_horario
    if _indice_horario[0] is not horario:
        indice = {}
        for viaje, datos in horario["viajes"].items():
            # Sin la última parada: es donde el tren acaba, y en el panel de
            # Atocha no pinta nada un tren al que nadie se puede subir.
            for estacion, hora in datos["p"][:-1]:
                indice.setdefault(estacion, []).append((hora, viaje))
        for pasos in indice.values():
            pasos.sort()
        _indice_horario = (horario, indice)
    return _indice_horario[1]


def _no_para_en(actualizacion, estacion):
    """El directo marca a veces una parada como suprimida en un tren que sí circula."""
    codigo = estacion.removeprefix("cer_")
    return any(
        paso.get("stopId") == codigo and paso.get("scheduleRelationship") == "SKIPPED"
        for paso in actualizacion.get("stopTimeUpdate", [])
    )


def _retraso_de(actualizacion):
    """
    En segundos, o None si el directo no lo dice.

    Renfe trae el retraso del viaje entero en "delay", y casi siempre una sola
    parada en stopTimeUpdate. Se usa el del viaje para todas las estaciones
    que le quedan, como hace la app oficial.
    """
    if "delay" in actualizacion:
        return actualizacion["delay"]
    for paso in actualizacion.get("stopTimeUpdate", []):
        if "delay" in paso.get("arrival", {}):
            return paso["arrival"]["delay"]
    return None


def trenes_en_estacion(estacion, horario, actualizaciones, posiciones, ahora):
    """
    Los próximos trenes de una estación, del más cercano al más lejano.

    Cada tren lleva un "estado":
      - "en_vivo": el directo lo confirma; "estimada" es la hora con el retraso.
      - "programado": no hay dato en vivo (2 de 53 en la medición). Se enseña
        igual, avisando, porque esconderlo sería peor si sí viene.
      - "cancelado" / "no_para": el tren no viene, o pasa sin parar aquí. Se
        enseñan para que quien lo espera sepa que no tiene que esperarlo.
    """
    directo = {
        e["tripUpdate"]["trip"]["tripId"]: e["tripUpdate"]
        for e in actualizaciones.get("entity", [])
        if "tripUpdate" in e
    }
    donde = {
        e["vehicle"]["trip"]["tripId"]: e["vehicle"]["position"]
        for e in posiciones.get("entity", [])
        if "position" in e.get("vehicle", {})
    }

    trenes = []
    for programada, viaje in _pasos_por_estacion(horario).get(estacion, []):
        if programada < ahora - VENTANA_CERCANIAS:
            continue
        if programada > ahora + VENTANA_CERCANIAS:
            break

        datos = horario["viajes"][viaje]
        linea = LINEAS_POR_ID.get(datos["l"], {})
        actualizacion = directo.get(viaje)
        retraso = _retraso_de(actualizacion) if actualizacion else None

        if actualizacion and actualizacion["trip"].get("scheduleRelationship") == "CANCELED":
            estado = "cancelado"
        elif actualizacion and _no_para_en(actualizacion, estacion):
            estado = "no_para"
        elif retraso is not None:
            estado = "en_vivo"
        else:
            estado = "programado"

        estimada = programada + retraso if estado == "en_vivo" else None
        # Lo que ya ha pasado sobra. Sin dato en vivo, solo se sabe por la
        # hora del horario; con él, por la estimada, con medio minuto de
        # margen para el que está entrando en el andén.
        if (estimada if estimada is not None else programada) < ahora - 30:
            continue

        posicion = donde.get(viaje) if estado == "en_vivo" else None
        trenes.append(
            {
                "viaje": viaje,
                "linea": datos["l"],
                "numero": linea.get("numero"),
                "color": linea.get("color"),
                "colorTexto": linea.get("colorTexto"),
                "destino": PARADAS_POR_ID.get(datos["p"][-1][0], {}).get("nombre"),
                "estado": estado,
                "programada": programada,
                "estimada": estimada,
                # En minutos: Renfe los da siempre redondos, y el panel dice
                # "Retraso de 5 min".
                "retraso": round(retraso / 60) if estado == "en_vivo" else None,
                "posicion": (
                    {"lat": posicion["latitude"], "lon": posicion["longitude"]}
                    if posicion
                    else None
                ),
            }
        )

    trenes.sort(key=lambda tren: tren["estimada"] or tren["programada"])
    return trenes[:MAXIMO_TRENES_CERCANIAS]


@app.get("/cercanias/estacion/{cod_estacion}")
def llegadas_cercanias(cod_estacion: str):
    """
    Próximos trenes de una estación de Cercanías, con su retraso y su posición.

    Ejemplo de uso: GET /cercanias/estacion/cer_18000   (Atocha)

    Una sola respuesta para el panel y para el mapa: las posiciones salen del
    mismo feed que ya se ha bajado, así que pedirlas aparte (como en Metro,
    donde cada cosa es una llamada distinta al CRTM) solo duplicaría sondeos.
    """
    estacion = PARADAS_POR_ID.get(cod_estacion)
    if estacion is None or estacion["fuente"] != "CERCANIAS":
        raise HTTPException(status_code=404, detail="Estación de Cercanías desconocida")

    horario, actualizaciones, posiciones = en_paralelo(
        obtener_horario, obtener_actualizaciones, obtener_posiciones
    )
    ahora = int(time.time())

    respuesta = {"estacion": estacion["nombre"], "codStop": cod_estacion, "ahora": ahora}

    # Si la tarea de cada madrugada lleva días sin funcionar, el horario no
    # cubre ya el momento actual. Mejor decirlo que enseñar trenes que quizá
    # no pasen: es el caso de las obras de última hora.
    if ahora > horario.get("hasta", 0):
        return {**respuesta, "horarioDisponible": False, "trenes": []}

    return {
        **respuesta,
        "horarioDisponible": True,
        "trenes": trenes_en_estacion(cod_estacion, horario, actualizaciones, posiciones, ahora),
    }


def estaciones_bicimad(catalogo, disponibilidad):
    """
    Une el catálogo y la disponibilidad de BiciMAD por station_id y se queda
    con lo que pinta el mapa. Pura, para poder probarla sin red.

    Una estación sin fila de disponibilidad sale con bicis y anclajes a None:
    «no se sabe» no es lo mismo que «hay 0», y quien llega a una base vacía
    por creerse un dato inventado pierde el viaje.
    """
    estado_por_id = {e["station_id"]: e for e in disponibilidad}
    estaciones = []

    for estacion in catalogo:
        estado = estado_por_id.get(estacion["station_id"], {})
        estaciones.append({
            "id": estacion["station_id"],
            "nombre": estacion.get("name", ""),
            "lat": round(estacion["lat"], DECIMALES_COORDENADAS),
            "lon": round(estacion["lon"], DECIMALES_COORDENADAS),
            "bicis": estado.get("num_bikes_available"),
            "anclajes": estado.get("num_docks_available"),
            # Por separado porque la API lo distingue: una base puede dejar
            # coger bicis y no admitir devoluciones. Las 13 fuera de servicio
            # del 7-12-2026 tenían las dos a False.
            "alquila": bool(estado.get("is_installed") and estado.get("is_renting")),
            "devuelve": bool(estado.get("is_installed") and estado.get("is_returning")),
        })

    return estaciones


@app.get("/bicimad")
def listar_estaciones_bicimad(respuesta: Response):
    """
    Las estaciones de BiciMAD con sus bicis y anclajes libres, para el mapa.

    Ejemplo de uso: GET /bicimad

    "actualizado" es la fecha del feed (epoch), que es la que avanza: el
    last_reported de cada estación llevaba horas fijo al medirlo.
    """
    catalogo, disponibilidad = en_paralelo(obtener_catalogo, obtener_disponibilidad)

    # Lo mismo que la caché del servidor: nadie gana pidiéndolo más a menudo.
    respuesta.headers["Cache-Control"] = "public, max-age=30"

    return {
        "actualizado": disponibilidad.get("last_updated"),
        "estaciones": estaciones_bicimad(
            catalogo["data"]["stations"], disponibilidad["data"]["stations"]
        ),
    }

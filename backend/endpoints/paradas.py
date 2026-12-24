"""
Paradas y líneas: el callejero, recorridos, formas, horarios y afluencia.
"""

import datetime
from functools import lru_cache

from fastapi import APIRouter, HTTPException, Response

from backend.comun import (
    CACHE_DATOS_ESTATICOS,
    CALENDARIO_AFLUENCIA,
    HORARIOS,
    LINEAS,
    LINEAS_POR_ID,
    LINEAS_POR_PARADA,
    PARADAS,
    PARADAS_POR_ID,
    presentar_nombre,
)
from backend.gtfs_loader import cargar_afluencia_linea, cargar_formas

router = APIRouter()


@router.get("/paradas")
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
    se ahorra miles de raíces por petición.

    El coseno de la latitud corrige que un grado de longitud en Madrid mide
    unos 0,76 de lo que mide uno de latitud; sin él, "lo más cercano" saldría
    estirado en sentido este-oeste. Se toma como constante porque la ciudad
    entera cabe en medio grado y la variación es despreciable.
    """
    ESTRECHAMIENTO_EN_MADRID = 0.76

    dlat = lat1 - lat2
    dlon = (lon1 - lon2) * ESTRECHAMIENTO_EN_MADRID

    return dlat * dlat + dlon * dlon


@router.get("/paradas/cerca")
def paradas_cerca(respuesta: Response, lat: float, lon: float, limite: int = PARADAS_CERCANAS_POR_DEFECTO):
    """
    Las paradas más próximas a un punto, ordenadas de más cerca a más lejos.

    Ejemplo de uso: GET /paradas/cerca?lat=40.4168&lon=-3.7038

    Existe por quien abre esto de pie en una parada. /paradas devuelve las
    de todas las redes, que son unos 260 KB comprimidos, y hasta que no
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


@router.get("/lineas")
def listar_lineas(respuesta: Response):
    """
    Devuelve todas las líneas de todas las redes, SIN su recorrido.

    Ejemplo de uso: GET /lineas

    El recorrido se deja fuera a propósito: son casi 30.000 identificadores
    de parada entre todas las líneas, y el buscador solo necesita el número,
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


@router.get("/paradas/lineas")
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


@router.get("/linea/{cod_linea}/forma")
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


@router.get("/linea/{cod_linea}")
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


@router.get("/linea/{cod_linea}/horarios")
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


@router.get("/linea/{cod_linea}/afluencia")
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
        # Dentro del try: el 1 de enero del año 1 no tiene día anterior.
        ayer = dia - datetime.timedelta(days=1)
    except (ValueError, OverflowError):
        raise HTTPException(status_code=400, detail="Fecha no válida (AAAA-MM-DD)")

    datos = _afluencia_de(cod_linea)

    if datos is None or datos.get("umbrales") is None:
        return {"disponible": False}

    horas, perfil, evento = _perfil_del_dia(datos, dia)
    anterior, _, _ = _perfil_del_dia(datos, ayer)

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

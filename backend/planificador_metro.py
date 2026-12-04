"""
Planificador de rutas de Metro sobre el grafo precalculado.

El grafo sale de scripts/precalcular_grafo_metro.py; aquí solo se recorre.

MODELO: un nodo es (estación, servicio), o sea "Sol en la línea 2". Hay tres
clases de arista:

- viaje: de una estación a la siguiente del mismo servicio, con el tiempo
  que tarda el tren (mediana de los laborables del GTFS);
- transbordo: entre dos servicios de la misma estación. Cuesta lo que se
  tarda andando de un andén a otro más la espera del tren nuevo (la mitad
  de su intervalo). Si los dos servicios son de la misma línea (la 7 en
  Estadio Metropolitano), no se camina: solo se espera;
- subida y bajada: desde un nodo virtual de origen a cada servicio de la
  estación de salida, con la espera inicial, y de cada servicio de la de
  llegada a un nodo virtual de destino, gratis.

La ruta más rápida es un Dijkstra; las alternativas, el algoritmo de Yen
(k caminos más cortos sin ciclos), quitando las que repiten la misma
secuencia de servicios y solo cambian dónde se hace el transbordo.

coste() está aislada a propósito: es lo único que habría que tocar para
cambiar el criterio, y el día que esto pase a RAPTOR (con horas reales de
salida en vez de esperas medias) el resto del módulo sigue sirviendo para
presentar el resultado.
"""

import heapq
import json
import os
from functools import lru_cache

from backend.gtfs_loader import DIRECTORIO_PRECALCULADO

INICIO = ("INICIO", None)
FIN = ("FIN", None)

# Lo que pesa un transbordo de más con el criterio "menos transbordos". Una
# hora: más de lo que puede ahorrar cualquier rodeo dentro de la red, así que
# Dijkstra solo cambia de línea si no hay forma de llegar sin hacerlo.
PENALIZACION_TRANSBORDO = 3600

# Cuántos caminos de Yen se miran como mucho para encontrar las
# alternativas. Muchos salen repetidos (mismas líneas, otro transbordo), y
# sin tope una red sin alternativas reales lo recorrería entera.
MAXIMO_CAMINOS_YEN = 30


@lru_cache(maxsize=1)
def cargar_grafo():
    ruta = os.path.join(DIRECTORIO_PRECALCULADO, "grafo_metro.json")
    with open(ruta, encoding="utf-8") as archivo:
        return json.load(archivo)


def coste(tipo, segundos, criterio):
    """
    Peso de una arista para la búsqueda. `segundos` es el tiempo real; lo
    que devuelve es lo que se minimiza, que no tiene por qué coincidir.
    """
    if criterio == "menos_transbordos" and tipo == "transbordo":
        return segundos + PENALIZACION_TRANSBORDO
    return segundos


def construir_red(grafo, cerradas=(), tachadas=(), modo_tachadas="corte", transbordo=None):
    """
    {nodo: [(vecino, segundos, tipo), ...]} con los cortes aplicados.

    cerradas: líneas (route_id, "4__6___") que no circulan.
    tachadas: estaciones (est_...) con dos modos:
      "corte": la vía se corta ahí, ningún tren pasa;
      "paso":  los trenes pasan sin parar, pero no se puede subir, bajar ni
               transbordar en ella.
    transbordo: segundos andando por defecto entre andenes, en vez del del
      grafo. Las estaciones con tiempo propio en transbordos.csv lo conservan.
    """
    cerradas = set(cerradas)
    tachadas = set(tachadas)
    por_defecto = grafo["transbordoPorDefecto"] if transbordo is None else transbordo

    red = {}
    servicios_de = {}  # estación -> {servicio}

    for id_, servicio in grafo["servicios"].items():
        if servicio["linea"] in cerradas:
            continue
        for a, b, segundos in servicio["tramos"]:
            if modo_tachadas == "corte" and (a in tachadas or b in tachadas):
                continue
            red.setdefault((a, id_), []).append(((b, id_), segundos, "viaje"))
            servicios_de.setdefault(a, set()).add(id_)
            servicios_de.setdefault(b, set()).add(id_)

    for estacion, servicios in servicios_de.items():
        if estacion in tachadas:
            continue
        andando = grafo["transbordos"].get(estacion, por_defecto)
        for origen in servicios:
            for destino in servicios:
                if origen == destino:
                    continue
                misma_linea = grafo["servicios"][origen]["linea"] == grafo["servicios"][destino]["linea"]
                espera = grafo["servicios"][destino]["intervalo"] / 2
                red.setdefault((estacion, origen), []).append(
                    ((estacion, destino), (0 if misma_linea else andando) + espera, "transbordo")
                )

    red["_servicios_de"] = servicios_de
    return red


def _dijkstra(red, origen, destino, criterio, espera_inicial, prohibidas=(), vetados=(), desde=INICIO):
    """
    Camino de menor coste de la estación origen a la estación destino, como
    lista de (nodo, segundos, tipo) desde el nodo virtual de inicio, o None.

    prohibidas: aristas (nodo_a, nodo_b) que no se pueden usar; vetados:
    nodos que no se pueden pisar; desde: nodo de arranque. Son las palancas
    de Yen, que busca desvíos a partir de un punto de un camino ya hallado.
    """
    grafo = cargar_grafo()
    servicios_de = red["_servicios_de"]

    def vecinos(nodo):
        if nodo == INICIO:
            for servicio in servicios_de.get(origen, ()):
                espera = grafo["servicios"][servicio]["intervalo"] / 2 if espera_inicial is None else espera_inicial
                yield (origen, servicio), espera, "subida"
            return
        yield from red.get(nodo, ())
        if nodo[0] == destino:
            yield FIN, 0, "bajada"

    distancia = {desde: 0}
    anterior = {}
    cola = [(0, 0, desde)]
    contador = 1  # desempate estable: los nodos no se comparan entre sí

    while cola:
        d, _, nodo = heapq.heappop(cola)
        if nodo == FIN:
            break
        if d > distancia.get(nodo, float("inf")):
            continue
        for vecino, segundos, tipo in vecinos(nodo):
            if vecino in vetados or (nodo, vecino) in prohibidas:
                continue
            nueva = d + coste(tipo, segundos, criterio)
            if nueva < distancia.get(vecino, float("inf")):
                distancia[vecino] = nueva
                anterior[vecino] = (nodo, segundos, tipo)
                heapq.heappush(cola, (nueva, contador, vecino))
                contador += 1

    if FIN not in anterior:
        return None

    camino = []
    nodo = FIN
    while nodo != desde:
        previo, segundos, tipo = anterior[nodo]
        camino.append((nodo, segundos, tipo))
        nodo = previo
    camino.reverse()
    return camino


def _coste_de(camino, criterio):
    return sum(coste(tipo, segundos, criterio) for _, segundos, tipo in camino)


def _yen(red, origen, destino, criterio, espera_inicial):
    """Genera caminos de menor a mayor coste (algoritmo de Yen)."""
    primero = _dijkstra(red, origen, destino, criterio, espera_inicial)
    if primero is None:
        return
    encontrados = [primero]
    yield primero
    candidatos = []
    contador = 0

    while len(encontrados) < MAXIMO_CAMINOS_YEN:
        ultimo = [INICIO] + [nodo for nodo, _, _ in encontrados[-1]]
        for i in range(len(ultimo) - 1):
            raiz = ultimo[: i + 1]
            prohibidas = {
                (raiz[-1], camino_previo[i][0])
                for camino_previo in encontrados
                if [INICIO] + [n for n, _, _ in camino_previo[:i]] == raiz
            }
            espuela = _dijkstra(
                red, origen, destino, criterio, espera_inicial,
                prohibidas=prohibidas, vetados=set(raiz[:-1]), desde=raiz[-1],
            )
            if espuela is None:
                continue
            # Raíz (las aristas comunes con el camino anterior) + desvío.
            completo = encontrados[-1][:i] + espuela
            if all(completo != c for _, _, c in candidatos) and completo not in encontrados:
                heapq.heappush(candidatos, (_coste_de(completo, criterio), contador, completo))
                contador += 1

        if not candidatos:
            return
        _, _, siguiente = heapq.heappop(candidatos)
        encontrados.append(siguiente)
        yield siguiente


@lru_cache(maxsize=None)
def _siguientes(servicio):
    """{estación: {estaciones a las que se llega en un tramo}} de un servicio."""
    siguientes = {}
    for a, b, _ in cargar_grafo()["servicios"][servicio]["tramos"]:
        siguientes.setdefault(a, set()).add(b)
    return siguientes


def _hacia(servicio, penultima, ultima):
    """
    La cabecera hacia la que va el tren, que es lo que pone en el andén
    («dirección Valdecarros»). Se sigue el servicio en el sentido de la
    marcha hasta que no hay más estación; None en las circulares (L6, L12),
    que no tienen cabecera y vuelven a pasar por donde se empezó.
    """
    siguientes = _siguientes(servicio)
    anterior, actual = penultima, ultima
    vistas = {penultima}
    while True:
        adelante = siguientes.get(actual, set()) - {anterior}
        if not adelante:
            return actual
        siguiente = adelante.pop()
        if siguiente in vistas:
            return None
        vistas.add(actual)
        anterior, actual = actual, siguiente


def _a_ruta(camino):
    """De la lista de aristas a algo presentable: tramos por servicio y transbordos."""
    grafo = cargar_grafo()
    tramos = []
    transbordos = []
    espera_inicial = 0

    for (estacion, servicio), segundos, tipo in camino:
        if tipo == "subida":
            espera_inicial = segundos
            tramos.append({"servicio": servicio, "paradas": [estacion], "segundos": 0})
        elif tipo == "viaje":
            tramos[-1]["paradas"].append(estacion)
            tramos[-1]["segundos"] += segundos
        elif tipo == "transbordo":
            transbordos.append({"estacion": estacion, "segundos": round(segundos)})
            tramos.append({"servicio": servicio, "paradas": [estacion], "segundos": 0})

    # Ruido de Yen, que busca caminos distintos en el grafo y no rutas
    # distintas para el viajero. Se descartan:
    # - tramos sin viajar: dos transbordos seguidos en la misma estación, o
    #   uno justo en el destino ("L3: Moncloa -> Moncloa");
    # - volver a un servicio que ya se dejó (7 -> 6 -> 7): es un rodeo por
    #   otra línea, no una alternativa.
    servicios = [t["servicio"] for t in tramos]
    if any(len(t["paradas"]) == 1 for t in tramos) or len(set(servicios)) < len(servicios):
        return None

    for tramo in tramos:
        servicio = grafo["servicios"][tramo["servicio"]]
        tramo["linea"] = servicio["linea"]
        tramo["hacia"] = _hacia(tramo["servicio"], *tramo["paradas"][-2:])
        tramo["estimado"] = servicio["estimada"]
        tramo["segundos"] = round(tramo["segundos"])

    total = espera_inicial + sum(t["segundos"] for t in tramos) + sum(t["segundos"] for t in transbordos)
    return {
        "segundos": round(total),
        "esperaInicial": round(espera_inicial),
        "tramos": tramos,
        "transbordos": transbordos,
        "estimada": any(t["estimado"] for t in tramos),
    }


def calcular_rutas(
    origen,
    destino,
    cerradas=(),
    tachadas=(),
    modo_tachadas="corte",
    transbordo=None,
    espera_inicial=None,
    criterio="rapida",
    alternativas=3,
):
    """
    La mejor ruta de una estación a otra y hasta `alternativas` más,
    ordenadas de menos a más tiempo. Lista vacía si no hay forma de llegar.

    espera_inicial: segundos fijos de espera al subir; None para usar la
    mitad del intervalo de la línea en que se sube.
    criterio: "rapida" o "menos_transbordos".
    """
    tachadas = set(tachadas)
    if origen in tachadas or destino in tachadas or origen == destino:
        return []

    red = construir_red(cargar_grafo(), cerradas, tachadas, modo_tachadas, transbordo)
    rutas = []
    vistas = set()

    for camino in _yen(red, origen, destino, criterio, espera_inicial):
        ruta = _a_ruta(camino)
        if ruta is None:
            continue
        firma = tuple(t["servicio"] for t in ruta["tramos"])
        if firma in vistas:
            continue
        vistas.add(firma)
        rutas.append(ruta)
        if len(rutas) > alternativas:
            break

    if criterio == "rapida":
        rutas.sort(key=lambda r: r["segundos"])
    else:
        rutas.sort(key=lambda r: (len(r["transbordos"]), r["segundos"]))
    return rutas

"""
Precalcula el grafo de Metro que usa el planificador de rutas.

    python -m scripts.precalcular_grafo_metro

Lee el GTFS crudo de Metro (backend/data/metro/, que no va al repositorio) y
los dos archivos de ajustes que sí van (backend/data/ajustes_metro/), y deja
backend/data/precalculado/grafo_metro.json.

QUÉ SALE DEL GTFS Y QUÉ NO, porque importa para fiarse del resultado:

- Tiempo de cada tramo: mediana, entre los viajes de día laborable, de lo que
  tarda el tren de una estación a la siguiente según stop_times.txt. Metro
  publica frecuencias, no horarios (ver CLAUDE.md), así que sus stop_times
  son plantillas: no dicen a qué hora sale cada tren, pero sí cuánto tarda
  entre estaciones, que es justo lo que hace falta aquí.
- Intervalo entre trenes: media de frequencies.txt entre las 8:00 y las
  20:00 de día laborable, ponderada por cuánto de cada franja cae dentro.
  La espera estimada al subir es la mitad.
- Transbordos: el GTFS de Metro no trae transfers.txt, así que todos valen
  TRANSBORDO_POR_DEFECTO salvo los que se pongan en transbordos.csv.
- LÍNEA 3: el volcado del CRTM (versión 20250527, la única publicada; la
  del NAP es el mismo archivo byte a byte) tiene sus estaciones pero NI UN
  VIAJE. Su recorrido y sus tiempos salen de l3_estimada.csv, y el grafo la
  marca como "estimada" para que la aplicación lo diga. Cuando un GTFS nuevo
  la traiga, este script la leerá de ahí y el CSV sobrará: se avisa.

Un "servicio" es un tramo de línea que recorre un mismo tren. Casi siempre
coincide con la línea, pero la 7, la 9 y la 10 tienen dos (MetroEste, TFM y
MetroNorte): en Estadio Metropolitano, Puerta de Arganda y Tres Olivos hay
que cambiar de tren aunque la línea se llame igual. Se distinguen por sus
estaciones de cabecera, y cambiar entre ellos cuesta la espera del otro
tren pero no caminar.
"""

import csv
import json
import os
import statistics
from collections import defaultdict

from backend.gtfs_loader import DIRECTORIO_PRECALCULADO, _estacion_de_cada_anden

CARPETA_GTFS = "backend/data/metro"
CARPETA_AJUSTES = os.path.join(os.path.dirname(DIRECTORIO_PRECALCULADO), "ajustes_metro")
SALIDA = os.path.join(DIRECTORIO_PRECALCULADO, "grafo_metro.json")

# Sin transfers.txt en el GTFS, un valor único para todas las estaciones. Es
# el que pedía la especificación; los intercambiadores grandes se corrigen en
# transbordos.csv.
TRANSBORDO_POR_DEFECTO = 4 * 60

# Franja de la que se sacan los intervalos: la de un día laborable normal,
# sin el arranque de la mañana ni el final de la noche, cuando los trenes
# pasan mucho menos y sesgarían la media hacia arriba.
FRANJA_DESDE = 8 * 3600
FRANJA_HASTA = 20 * 3600

LINEA_3 = "4__3___"


def _segundos(hora):
    h, m, s = map(int, hora.split(":"))
    return h * 3600 + m * 60 + s


def _leer_ajuste(nombre):
    """Lee un CSV de ajustes saltándose las líneas de comentario (#)."""
    ruta = os.path.join(CARPETA_AJUSTES, nombre)
    with open(ruta, encoding="utf-8") as archivo:
        return list(csv.DictReader(l for l in archivo if not l.startswith("#")))


def _servicios_laborables():
    """Los service_id de lunes a viernes, sin sábado ni domingo."""
    with open(f"{CARPETA_GTFS}/calendar.txt", encoding="utf-8-sig") as archivo:
        return {
            f["service_id"]
            for f in csv.DictReader(archivo)
            if any(f[d] == "1" for d in ("monday", "tuesday", "wednesday", "thursday", "friday"))
            and f["saturday"] == "0"
            and f["sunday"] == "0"
        }


def _viajes_laborables():
    """{trip_id: route_id} de los viajes de día laborable."""
    laborables = _servicios_laborables()
    with open(f"{CARPETA_GTFS}/trips.txt", encoding="utf-8-sig") as archivo:
        return {
            f["trip_id"]: f["route_id"]
            for f in csv.DictReader(archivo)
            if f["service_id"] in laborables
        }


def _secuencias(viajes, anden_a_estacion):
    """
    {trip_id: [(estación, llegada, salida), ...]} en orden.

    Dos andenes seguidos de la misma estación se funden en uno (llegada del
    primero, salida del último), igual que hace el recorrido de las líneas.
    """
    filas = defaultdict(list)
    with open(f"{CARPETA_GTFS}/stop_times.txt", encoding="utf-8-sig") as archivo:
        for f in csv.DictReader(archivo):
            if f["trip_id"] in viajes:
                filas[f["trip_id"]].append(
                    (int(f["stop_sequence"]), f["stop_id"], f["arrival_time"], f["departure_time"])
                )

    secuencias = {}
    for viaje, paradas in filas.items():
        estaciones = []
        for _, anden, llegada, salida in sorted(paradas):
            estacion = anden_a_estacion.get(anden)
            if estacion is None:
                continue
            if estaciones and estaciones[-1][0] == estacion:
                estaciones[-1] = (estacion, estaciones[-1][1], _segundos(salida))
            else:
                estaciones.append((estacion, _segundos(llegada), _segundos(salida)))
        secuencias[viaje] = estaciones
    return secuencias


def _intervalos(viajes):
    """{trip_id: intervalo medio en segundos entre FRANJA_DESDE y FRANJA_HASTA}."""
    suma = defaultdict(float)
    peso = defaultdict(float)
    with open(f"{CARPETA_GTFS}/frequencies.txt", encoding="utf-8-sig") as archivo:
        for f in csv.DictReader(archivo):
            if f["trip_id"] not in viajes:
                continue
            desde = max(_segundos(f["start_time"]), FRANJA_DESDE)
            hasta = min(_segundos(f["end_time"]), FRANJA_HASTA)
            if hasta > desde:
                suma[f["trip_id"]] += int(f["headway_secs"]) * (hasta - desde)
                peso[f["trip_id"]] += hasta - desde
    return {v: suma[v] / peso[v] for v in suma}


def _servicios_desde_gtfs(anden_a_estacion):
    """
    {id_servicio: {"linea", "intervalo", "tramos": {(a, b): [segundos...]}}}

    Un viaje y su inverso son el mismo servicio: se agrupan por el par de
    cabeceras sin orden, así que un sentido y el otro caen juntos.
    """
    viajes = _viajes_laborables()
    secuencias = _secuencias(viajes, anden_a_estacion)
    intervalos = _intervalos(viajes)

    # Primero, qué pares de cabeceras tiene cada línea, para numerar los
    # servicios de forma estable (la 7 tiene dos; la 1, uno).
    cabeceras = defaultdict(set)
    for viaje, sec in secuencias.items():
        if len(sec) > 1:
            cabeceras[viajes[viaje]].add(frozenset((sec[0][0], sec[-1][0])))

    def id_servicio(route_id, par):
        pares = sorted(cabeceras[route_id], key=sorted)
        return route_id if len(pares) == 1 else f"{route_id}#{pares.index(par) + 1}"

    servicios = {}
    for viaje, sec in secuencias.items():
        if len(sec) < 2:
            continue
        route_id = viajes[viaje]
        servicio = servicios.setdefault(
            id_servicio(route_id, frozenset((sec[0][0], sec[-1][0]))),
            {"linea": route_id, "intervalos": [], "tramos": defaultdict(list)},
        )
        if viaje in intervalos:
            servicio["intervalos"].append(intervalos[viaje])
        for (a, _, salida), (b, llegada, _) in zip(sec, sec[1:]):
            servicio["tramos"][(a, b)].append(llegada - salida)

    return servicios


def _linea_3_estimada(nombre_a_estacion):
    """
    La L3 desde l3_estimada.csv: tramos en los dos sentidos con los segundos
    estimados. Las estaciones del CSV se resuelven por su id, o por nombre si
    el id no existe (El Casar: la API del CRTM usa un andén, 4_349, que el
    GTFS no tiene).
    """
    filas = _leer_ajuste("l3_estimada.csv")
    estaciones = []
    for f in filas:
        estacion = f["estacion"] if f["estacion"] in nombre_a_estacion.values() else nombre_a_estacion.get(f["nombre"].upper())
        if estacion is None:
            raise SystemExit(f"l3_estimada.csv: no encuentro la estación {f['estacion']} ({f['nombre']})")
        estaciones.append((estacion, int(f["segundos_desde_anterior"] or 0)))

    tramos = {}
    for (a, _), (b, segundos) in zip(estaciones, estaciones[1:]):
        tramos[(a, b)] = [segundos]
        tramos[(b, a)] = [segundos]

    intervalo = int(filas[0]["intervalo_estimado"])
    return {"linea": LINEA_3, "intervalos": [intervalo], "tramos": tramos, "estimada": True}


def _transbordos():
    """{estación: segundos} de transbordos.csv; las filas sin segundos se ignoran."""
    return {
        f["estacion"]: int(f["segundos"])
        for f in _leer_ajuste("transbordos.csv")
        if f["segundos"].strip()
    }


def construir():
    anden_a_estacion = _estacion_de_cada_anden(CARPETA_GTFS, "utf-8-sig")
    servicios = _servicios_desde_gtfs(anden_a_estacion)

    if any(s["linea"] == LINEA_3 for s in servicios.values()):
        print("AVISO: el GTFS ya trae viajes de la L3. Se usan esos y l3_estimada.csv sobra: bórralo.")
    else:
        with open(f"{CARPETA_GTFS}/stops.txt", encoding="utf-8-sig") as archivo:
            nombre_a_estacion = {
                f["stop_name"].upper(): f["stop_id"]
                for f in csv.DictReader(archivo)
                if f["location_type"] == "1"
            }
        servicios[LINEA_3] = _linea_3_estimada(nombre_a_estacion)

    grafo = {
        "versionGtfs": _version_gtfs(),
        "transbordoPorDefecto": TRANSBORDO_POR_DEFECTO,
        "transbordos": _transbordos(),
        "servicios": {
            id_: {
                "linea": s["linea"],
                "intervalo": round(statistics.mean(s["intervalos"])) if s["intervalos"] else None,
                "estimada": s.get("estimada", False),
                "tramos": [
                    [a, b, round(statistics.median(segundos))]
                    for (a, b), segundos in sorted(s["tramos"].items())
                ],
            }
            for id_, s in sorted(servicios.items())
        },
    }

    sin_intervalo = [i for i, s in grafo["servicios"].items() if s["intervalo"] is None]
    if sin_intervalo:
        raise SystemExit(f"Servicios sin intervalo entre 8:00 y 20:00: {sin_intervalo}")

    with open(SALIDA, "w", encoding="utf-8") as archivo:
        json.dump(grafo, archivo, ensure_ascii=False, separators=(",", ":"))

    tramos = sum(len(s["tramos"]) for s in grafo["servicios"].values())
    print(f"{len(grafo['servicios'])} servicios, {tramos} tramos -> {SALIDA} ({os.path.getsize(SALIDA) // 1024} KB)")


def _version_gtfs():
    with open(f"{CARPETA_GTFS}/feed_info.txt", encoding="utf-8-sig") as archivo:
        return next(csv.DictReader(archivo))["feed_version"]


if __name__ == "__main__":
    construir()

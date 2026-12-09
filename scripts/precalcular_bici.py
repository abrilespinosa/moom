"""
Precalcula cuánto se tarda en BiciMAD de cada estación a las de alrededor,
para el planificador.

    python -m scripts.precalcular_bici --cache /ruta/a/una/carpeta

Escribe backend/data/precalculado/bicimad_trayectos.json:
    {"generado": "AAAA-MM-DD",
     "estaciones": {station_id: [lat, lon, nombre]},
     "trayectos": {station_id: [[otra, segundos], ...]}}

Por qué por la red y no en línea recta (decisión de Abril, 2026-12-09:
«busca red ciclista y si no por carretera»): un carril bici o una calle de
un solo sentido cambian mucho el camino. Sale de OpenStreetMap (Overpass),
igual que las calles a pie de precalcular_peatonal.py, guardando la descarga
en --cache para no repetirla. Licencia ODbL.

Qué vías valen para la bici:
- Los carriles bici (highway=cycleway, o cycleway=lane/track en la calzada,
  o bicycle=designated).
- Las calles y carreteras, salvo autopistas y autovías (motorway y trunk:
  en España la bici no puede ir por autovía).
- Aceras, zonas peatonales y caminos, SOLO si llevan bicycle=yes,
  designated o permissive.
- Respetando los sentidos únicos, salvo oneway:bicycle=no o un carril bici
  a contramano (cycleway=opposite*).
- Y empujando la bici andando (4,5 km/h) a contramano o por zonas
  peatonales, nunca por escaleras: un tramo corto así ahorra rodeos grandes.

Velocidades: un JUICIO, no una medida (no hay datos de viajes de BiciMAD
con los que calibrarlo). Por carril bici 15 km/h; por calles tranquilas
13; por avenidas sin carril bici 11, por semáforos y tráfico; por zonas
peatonales permitidas 10. Las BiciMAD son eléctricas, que ayuda en cuestas,
y las cuestas no se cuentan.

Solo trayectos de hasta MAXIMO_SEGUNDOS: más lejos ya no compensa frente al
transporte, y así el archivo y el cálculo se quedan pequeños.
"""

import argparse
import datetime
import heapq
import json
import math
import time
from pathlib import Path

import requests

from backend.bicimad_client import obtener_catalogo
from backend.gtfs_loader import DECIMALES_COORDENADAS

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "backend/data/precalculado/bicimad_trayectos.json"

MAXIMO_SEGUNDOS = 25 * 60
REDONDEO_SEGUNDOS = 10

KMH = {"carril": 15, "calle": 13, "avenida": 11, "peatonal": 10}
# Bajarse y llevar la bici andando: por la acera a contramano o por una zona
# peatonal donde no se puede montar. Sin esto, una estación en una calle de
# sentido único obligaba a dar la vuelta a la manzana grande: Espalter →
# Atocha, 583 m en línea recta, salía a 20 min (2 km de rodeo por el sur).
KMH_EMPUJANDO = 4.5
AVENIDAS = {"primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link"}
PEATONALES = {"footway", "pedestrian", "path", "steps", "corridor", "track", "bridleway"}
PERMITIDA = {"yes", "designated", "permissive"}

SERVIDORES_OVERPASS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]

CONSULTA = """[out:json][timeout:300];
way["highway"]["highway"!~"^(motorway|motorway_link|trunk|trunk_link|construction|proposed|bus_guideway|raceway|platform|elevator|escape|bus_stop)$"]["bicycle"!~"^(no|private|use_sidepath)$"]["access"!~"^(private|no)$"]({s},{w},{n},{e});
out body;
>;
out skel qt;"""


def descargar(estaciones, cache):
    """Bloques de 0,05° que cubren las estaciones con 2 km de margen."""
    cache.mkdir(parents=True, exist_ok=True)
    margen = 0.02
    s = math.floor((min(e["lat"] for e in estaciones) - margen) * 20)
    n = math.floor((max(e["lat"] for e in estaciones) + margen) * 20)
    w = math.floor((min(e["lon"] for e in estaciones) - margen) * 20)
    e_ = math.floor((max(e["lon"] for e in estaciones) + margen) * 20)
    for bf in range(s, n + 1):
        for bc in range(w, e_ + 1):
            ruta = cache / f"{bf}_{bc}.json"
            if ruta.exists():
                continue
            for intento in range(12):
                servidor = SERVIDORES_OVERPASS[intento % len(SERVIDORES_OVERPASS)]
                try:
                    respuesta = requests.post(
                        servidor,
                        data={"data": CONSULTA.format(s=bf / 20, w=bc / 20, n=(bf + 1) / 20, e=(bc + 1) / 20)},
                        headers={"User-Agent": "moom-precalculo/1.0"},
                        timeout=400,
                    )
                except requests.RequestException:
                    continue
                if respuesta.ok and respuesta.text.startswith("{"):
                    ruta.write_text(respuesta.text)
                    break
                time.sleep(10)
            else:
                raise RuntimeError(f"Overpass no respondió para el bloque {bf}_{bc}")
            print(f"bloque {bf}_{bc}: {ruta.stat().st_size // 1024} KB", flush=True)
            time.sleep(5)  # la API pública pide no encadenar peticiones


def clase_de_via(etiquetas):
    """'carril', 'calle', 'avenida', 'peatonal' o None si la bici no puede."""
    via = etiquetas["highway"]
    bici = etiquetas.get("bicycle", "")
    if via == "cycleway" or bici == "designated" or any(
        etiquetas.get(clave, "").startswith(("lane", "track"))
        for clave in ("cycleway", "cycleway:right", "cycleway:left", "cycleway:both")
    ):
        return "carril"
    if via in PEATONALES:
        return "peatonal" if bici in PERMITIDA else None
    return "avenida" if via in AVENIDAS else "calle"


def sentidos(etiquetas):
    """(ida, vuelta): por qué sentidos del trazado puede ir la bici."""
    if etiquetas.get("oneway:bicycle") == "no" or etiquetas.get("cycleway", "").startswith("opposite"):
        return True, True
    sentido = etiquetas.get("oneway", "")
    if sentido in ("yes", "1", "true") or etiquetas.get("junction") in ("roundabout", "circular"):
        return True, False
    if sentido == "-1":
        return False, True
    return True, True


def metros(a, b):
    dlat = (b[0] - a[0]) * 111_320
    dlon = (b[1] - a[1]) * 111_320 * math.cos(math.radians(a[0]))
    return math.hypot(dlat, dlon)


def grafo(cache):
    """{nodo: [(vecino, segundos), ...]} y {nodo: (lat, lon)}."""
    posicion, vias = {}, {}
    for ruta in sorted(cache.glob("*.json")):
        for elemento in json.loads(ruta.read_text())["elements"]:
            if elemento["type"] == "node":
                posicion[elemento["id"]] = (elemento["lat"], elemento["lon"])
            elif elemento["type"] == "way":
                vias[elemento["id"]] = elemento  # los bloques se solapan: una vez cada vía
    aristas = {}
    for via in vias.values():
        etiquetas = via.get("tags", {})
        clase = clase_de_via(etiquetas)
        if clase is None and etiquetas["highway"] == "steps":
            continue  # por escaleras no
        ida, vuelta = sentidos(etiquetas) if clase else (False, False)
        montado = KMH[clase] / 3.6 if clase else None
        empujando = KMH_EMPUJANDO / 3.6
        nodos = [n for n in via["nodes"] if n in posicion]
        for a, b in zip(nodos, nodos[1:]):
            largo = metros(posicion[a], posicion[b])
            aristas.setdefault(a, []).append((b, largo / (montado if ida else empujando)))
            aristas.setdefault(b, []).append((a, largo / (montado if vuelta else empujando)))
    return aristas, posicion


SOL = (40.41690, -3.70350)


def red_principal(aristas, posicion):
    """Los nodos que se alcanzan desde Sol y desde los que se llega a Sol."""
    inversa = {}
    for a, vecinos in aristas.items():
        for b, _ in vecinos:
            inversa.setdefault(b, []).append((a, 0))
    centro = min(aristas, key=lambda n: metros(SOL, posicion[n]))

    def alcanzables(grafo):
        vistos, pendientes = {centro}, [centro]
        while pendientes:
            for vecino, _ in grafo.get(pendientes.pop(), ()):
                if vecino not in vistos:
                    vistos.add(vecino)
                    pendientes.append(vecino)
        return vistos

    return alcanzables(aristas) & alcanzables(inversa)


def nodo_mas_cercano(punto, rejilla):
    fila, columna = round(punto[0] * 500), round(punto[1] * 500)  # celdas de ~200 m
    candidatos = [
        n for df in (-1, 0, 1) for dc in (-1, 0, 1) for n in rejilla.get((fila + df, columna + dc), ())
    ]
    return min(candidatos, key=lambda n: metros(punto, n[1]), default=(None, None))[0]


def precalcular(cache):
    estaciones = [e for e in obtener_catalogo()["data"]["stations"] if not e.get("is_virtual_station")]
    descargar(estaciones, cache)
    aristas, posicion = grafo(cache)

    # Solo nodos de la red principal: los que se alcanzan desde Sol y desde
    # los que se vuelve a Sol. Enganchando al nodo más cercano a secas, una
    # estación caía en un trozo sin salida (un sentido único, un camino del
    # Retiro sin permiso para bicis) y Espalter → Atocha, 583 m en línea
    # recta, salía a 20 min (medido el 2026-12-09: 214 trayectos así).
    principal = red_principal(aristas, posicion)
    rejilla = {}
    for nodo in principal:
        lat, lon = posicion[nodo]
        rejilla.setdefault((round(lat * 500), round(lon * 500)), []).append((nodo, (lat, lon)))
    enganche = {e["station_id"]: nodo_mas_cercano((e["lat"], e["lon"]), rejilla) for e in estaciones}
    estacion_en = {}
    for id_, nodo in enganche.items():
        if nodo is not None:
            estacion_en.setdefault(nodo, []).append(id_)

    trayectos = {}
    for id_, origen in enganche.items():
        if origen is None:
            continue
        tiempo = {origen: 0.0}
        cola = [(0.0, origen)]
        alcanzadas = []
        while cola:
            t, nodo = heapq.heappop(cola)
            if t > tiempo.get(nodo, math.inf):
                continue
            for otra in estacion_en.get(nodo, ()):
                if otra != id_:
                    alcanzadas.append([otra, round(t / REDONDEO_SEGUNDOS) * REDONDEO_SEGUNDOS])
            for vecino, s in aristas.get(nodo, ()):
                nuevo = t + s
                if nuevo <= MAXIMO_SEGUNDOS and nuevo < tiempo.get(vecino, math.inf):
                    tiempo[vecino] = nuevo
                    heapq.heappush(cola, (nuevo, vecino))
        trayectos[id_] = alcanzadas

    return {
        "generado": datetime.date.today().isoformat(),
        "estaciones": {
            e["station_id"]: [round(e["lat"], DECIMALES_COORDENADAS), round(e["lon"], DECIMALES_COORDENADAS), e["name"]]
            for e in estaciones
            if enganche[e["station_id"]] is not None
        },
        "trayectos": trayectos,
    }


def main():
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--cache", required=True, type=Path)
    datos = precalcular(argumentos.parse_args().cache)
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    pares = sum(map(len, datos["trayectos"].values()))
    print(f"{len(datos['estaciones'])} estaciones, {pares} trayectos, {SALIDA.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()

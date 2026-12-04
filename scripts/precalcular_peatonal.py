"""
Trocea las calles por las que se puede andar alrededor de las estaciones de
Metro, para calcular el paseo hasta la estación EN EL NAVEGADOR.

    python -m scripts.precalcular_peatonal --cache /ruta/a/una/carpeta

Escribe frontend/datos/peatonal/<fila>_<columna>.json, una celda de 0,01° por
archivo (unos 1,1 × 0,85 km en Madrid), y solo las que están a menos de
1,6 km de alguna estación: nadie va andando a una estación más lejos.

Por qué en el navegador y troceado: la página de privacidad promete que la
posición exacta nunca sale del dispositivo. Un servicio de rutas, propio o
ajeno, necesitaría recibirla. Así lo único que se sabe es qué celdas se
piden, la misma precisión de ~1 km que ya manda /paradas/cerca.

Los datos salen de OpenStreetMap por la API de Overpass, y la descarga se
guarda en --cache para no volver a pedirla al repetir. Licencia ODbL: ver
frontend/datos/peatonal/LEEME.txt.

Formato de cada celda:
    {"v": [[lat0, lon0, dlat1, dlon1, dlat2, dlon2, ...], ...]}
Una lista de tramos de vía; cada tramo, en enteros de 1e-5 grados, con el
primer punto absoluto y el resto como diferencia con el anterior. Un tramo
que cruza el borde entre dos celdas va en las dos, así que al juntar celdas
los cruces se reconocen porque el punto es exactamente el mismo.
"""

import argparse
import json
import math
import time
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "frontend/datos/peatonal"
PARADAS = RAIZ / "backend/data/precalculado/paradas.json"

RADIO_METROS = 1600
# Varios servidores de la misma API: el principal (overpass-api.de) estuvo
# devolviendo 502 toda la mañana del 2026-12-04 y los espejos respondían.
SERVIDORES_OVERPASS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]

# Todo lo que tiene highway menos lo que no se puede andar: autopistas y
# autovías, lo que está en obras o proyectado, y lo que no es una vía
# (andenes, ascensores). Fuera también foot=no/private y access=private/no.
CONSULTA = """[out:json][timeout:300];
way["highway"]["highway"!~"^(motorway|motorway_link|trunk|trunk_link|construction|proposed|bus_guideway|raceway|corridor|platform|elevator|escape|bus_stop)$"]["foot"!~"^(no|private|use_sidepath)$"]["access"!~"^(private|no)$"]({s},{w},{n},{e});
(._;>;);
out skel qt;"""


def celdas_necesarias():
    """Las celdas (fila, columna) cuyo centro está a menos de RADIO_METROS de
    alguna estación de Metro."""
    estaciones = [p for p in json.loads(PARADAS.read_text()) if p["fuente"] == "METRO"]
    celdas = set()
    for estacion in estaciones:
        fila0 = math.floor(estacion["lat"] * 100)
        columna0 = math.floor(estacion["lon"] * 100)
        for fila in range(fila0 - 2, fila0 + 3):
            for columna in range(columna0 - 3, columna0 + 4):
                dy = ((fila + 0.5) / 100 - estacion["lat"]) * 111_000
                dx = ((columna + 0.5) / 100 - estacion["lon"]) * 85_000
                if math.hypot(dx, dy) < RADIO_METROS:
                    celdas.add((fila, columna))
    return celdas


def descargar(celdas, cache):
    """Pide a Overpass las vías de cada bloque de 0,05° (5 × 5 celdas) que
    tenga celdas necesarias. Bloques pequeños a propósito: con 0,1° el centro
    de Madrid (93 celdas en un bloque) pasaba del tiempo máximo de los
    servidores públicos y la descarga moría a medias."""
    cache.mkdir(parents=True, exist_ok=True)
    bloques = {}
    for fila, columna in celdas:
        bloques.setdefault((fila // 5, columna // 5), []).append((fila, columna))

    for (bf, bc), suyas in sorted(bloques.items()):
        ruta = cache / f"{bf}_{bc}.json"
        # Una descarga anterior por bloques de 0,1° («403_-37.json») ya cubre
        # este bloque de 0,05°: no se vuelve a pedir.
        if ruta.exists() or (cache / f"{bf // 2}_{bc // 2}.json").exists():
            continue
        s = min(f for f, _ in suyas) / 100
        n = (max(f for f, _ in suyas) + 1) / 100
        w = min(c for _, c in suyas) / 100
        e = (max(c for _, c in suyas) + 1) / 100
        for intento in range(12):
            servidor = SERVIDORES_OVERPASS[intento % len(SERVIDORES_OVERPASS)]
            try:
                respuesta = requests.post(
                    servidor,
                    data={"data": CONSULTA.format(s=s, w=w, n=n, e=e)},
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


def leer_vias(cache):
    """{id_via: [(lat_e5, lon_e5), ...]} de todos los bloques descargados."""
    nodos = {}
    vias = {}
    for ruta in sorted(cache.glob("*.json")):
        for elemento in json.loads(ruta.read_text())["elements"]:
            if elemento["type"] == "node":
                nodos[elemento["id"]] = (round(elemento["lat"] * 1e5), round(elemento["lon"] * 1e5))
            elif elemento["type"] == "way":
                vias[elemento["id"]] = elemento["nodes"]
    return {
        id_via: [nodos[n] for n in lista if n in nodos]
        for id_via, lista in vias.items()
    }


def celda_de(punto):
    return (math.floor(punto[0] / 1000), math.floor(punto[1] / 1000))


def trocear(vias, celdas):
    """{celda: [tramo, ...]}: cada tramo es una racha de puntos seguidos de
    una vía cuyos segmentos tocan esa celda."""
    tramos = {}
    for puntos in vias.values():
        rachas = {}  # celda -> racha abierta de esta vía
        for a, b in zip(puntos, puntos[1:]):
            for celda in {celda_de(a), celda_de(b)}:
                if celda not in celdas:
                    continue
                racha = rachas.get(celda)
                if racha and racha[-1] == a:
                    racha.append(b)
                else:
                    racha = [a, b]
                    rachas[celda] = racha
                    tramos.setdefault(celda, []).append(racha)
    return tramos


def codificar(racha):
    plano = [racha[0][0], racha[0][1]]
    for anterior, punto in zip(racha, racha[1:]):
        plano += [punto[0] - anterior[0], punto[1] - anterior[1]]
    return plano


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    argumentos.add_argument("--cache", required=True, type=Path,
                            help="carpeta donde guardar la descarga de Overpass")
    rutas = argumentos.parse_args()

    celdas = celdas_necesarias()
    descargar(celdas, rutas.cache)
    tramos = trocear(leer_vias(rutas.cache), celdas)

    SALIDA.mkdir(parents=True, exist_ok=True)
    for viejo in SALIDA.glob("*.json"):
        viejo.unlink()
    total = 0
    for (fila, columna), lista in tramos.items():
        ruta = SALIDA / f"{fila}_{columna}.json"
        ruta.write_text(json.dumps({"v": [codificar(r) for r in lista]}, separators=(",", ":")))
        total += ruta.stat().st_size
    print(f"{len(tramos)} celdas de {len(celdas)} necesarias, {total / 1e6:.1f} MB -> {SALIDA}")


if __name__ == "__main__":
    main()

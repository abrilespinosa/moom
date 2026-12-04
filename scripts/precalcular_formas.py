"""
Precalcula el trazado real, por las calles, de cada línea de autobús.

    python -m scripts.precalcular_formas --emt RUTA/gtfs_emt.zip --crtm RUTA/crtm.zip

Escribe backend/data/precalculado/formas.json:

    { "EMT-027": {"0": [[lat, lon], ...], "1": [...]}, "CRTM-8__421___": {...} }

Por qué un script aparte y leyendo los zip tal cual:

- Los GTFS que hay en backend/data/ se bajaron sin shapes.txt, y el trazado
  solo está ahí. Este script no toca paradas ni líneas: leer un volcado más
  nuevo para las formas no cambia el callejero que ya está en producción.
- shapes.txt pesa 10 MB en EMT y 196 MB en el interurbano. No cabe en el
  repo ni en el paquete de Vercel; lo que sale de aquí, simplificado, sí.

De dónde bajar los zip (comprobado el 2026-12-04):
  EMT:   https://datos.emtmadrid.es/dataset/9b23259a-4491-494b-9695-36a7709b2c12/resource/3cba2058-9833-422c-a704-bf992d31d2ee/download/gtfs_emt.zip
  CRTM:  https://crtm.maps.arcgis.com/sharing/rest/content/items/885399f83408473c8d815e40c5e702b7/data
  (El «autobús urbano» del CRTM, 357e63c2…, NO es la EMT: son los urbanos de
  otros municipios, con ids 9__…)
"""

import argparse
import csv
import io
import json
import math
import zipfile
from collections import Counter
from pathlib import Path

SALIDA = Path(__file__).resolve().parent.parent / "backend/data/precalculado/formas.json"

# Margen de la simplificación, en metros. Por debajo de unos 5 m la línea no
# cambia a la vista en ningún zoom útil del mapa, y la EMT trae puntos cada
# pocos metros incluso en las rectas: simplificar quita la mayor parte.
TOLERANCIA_METROS = 5

# Igual que las paradas (ver DECIMALES_COORDENADAS en gtfs_loader): algo
# menos de un metro en Madrid.
DECIMALES = 5

METROS_POR_GRADO = 111_320


def _leer_csv(zip_gtfs, nombre):
    with zip_gtfs.open(nombre) as crudo:
        yield from csv.DictReader(io.TextIOWrapper(crudo, encoding="utf-8-sig"))


def _forma_de_cada_sentido(zip_gtfs):
    """
    (route_id, direction_id) -> shape_id más repetido entre sus viajes.

    El más repetido y no el primero: una línea puede tener variantes cortas
    (a cocheras, servicios parciales) y la que se quiere dibujar es la que
    hace casi todo el servicio.
    """
    cuentas = {}
    for viaje in _leer_csv(zip_gtfs, "trips.txt"):
        if viaje.get("shape_id"):
            clave = (viaje["route_id"], viaje.get("direction_id") or "0")
            cuentas.setdefault(clave, Counter())[viaje["shape_id"]] += 1
    return {clave: cuenta.most_common(1)[0][0] for clave, cuenta in cuentas.items()}


def _puntos_de_las_formas(zip_gtfs, que_interesan):
    """shape_id -> [(lat, lon)] en orden, solo de las formas pedidas."""
    puntos = {}
    for fila in _leer_csv(zip_gtfs, "shapes.txt"):
        if fila["shape_id"] in que_interesan:
            puntos.setdefault(fila["shape_id"], []).append(
                (int(fila["shape_pt_sequence"]), float(fila["shape_pt_lat"]), float(fila["shape_pt_lon"]))
            )
    return {
        forma: [(lat, lon) for _, lat, lon in sorted(lista)]
        for forma, lista in puntos.items()
    }


def simplificar(puntos, tolerancia=None):
    """
    Douglas-Peucker en metros. Las coordenadas se pasan a un plano local
    corrigiendo la longitud por el coseno de la latitud (en Madrid un grado
    de longitud mide 0,76 de uno de latitud); para tramos de pocos km el
    error de esa aproximación es despreciable frente a la tolerancia.
    Iterativo y no recursivo: las formas del interurbano pasan de 5.000
    puntos y la recursión de Python se quedaría corta.
    """
    if tolerancia is None:
        tolerancia = TOLERANCIA_METROS
    if len(puntos) < 3:
        return list(puntos)

    coseno = math.cos(math.radians(puntos[0][0]))
    plano = [(lat * METROS_POR_GRADO, lon * METROS_POR_GRADO * coseno) for lat, lon in puntos]

    conservar = [False] * len(puntos)
    conservar[0] = conservar[-1] = True
    pendientes = [(0, len(puntos) - 1)]

    while pendientes:
        inicio, fin = pendientes.pop()
        (ay, ax), (by, bx) = plano[inicio], plano[fin]
        largo = math.hypot(bx - ax, by - ay)

        peor, indice = 0.0, None
        for i in range(inicio + 1, fin):
            py, px = plano[i]
            if largo == 0:
                distancia = math.hypot(px - ax, py - ay)
            else:
                distancia = abs((bx - ax) * (ay - py) - (ax - px) * (by - ay)) / largo
            if distancia > peor:
                peor, indice = distancia, i

        if indice is not None and peor > tolerancia:
            conservar[indice] = True
            pendientes.append((inicio, indice))
            pendientes.append((indice, fin))

    return [punto for punto, sigue in zip(puntos, conservar) if sigue]


def formas_de_la_fuente(ruta_zip, prefijo):
    with zipfile.ZipFile(ruta_zip) as zip_gtfs:
        por_sentido = _forma_de_cada_sentido(zip_gtfs)
        puntos = _puntos_de_las_formas(zip_gtfs, set(por_sentido.values()))

    formas = {}
    for (route_id, sentido), forma in por_sentido.items():
        if forma in puntos:
            formas.setdefault(f"{prefijo}-{route_id}", {})[sentido] = [
                [round(lat, DECIMALES), round(lon, DECIMALES)]
                for lat, lon in simplificar(puntos[forma])
            ]
    return formas


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    argumentos.add_argument("--emt", required=True, help="zip del GTFS de la EMT")
    argumentos.add_argument("--crtm", required=True, help="zip del GTFS de autobuses interurbanos")
    rutas = argumentos.parse_args()

    formas = {
        **formas_de_la_fuente(rutas.emt, "EMT"),
        **formas_de_la_fuente(rutas.crtm, "CRTM"),
    }

    SALIDA.write_text(json.dumps(formas, separators=(",", ":")), encoding="utf-8")

    puntos = sum(len(p) for sentidos in formas.values() for p in sentidos.values())
    print(f"{len(formas)} líneas, {puntos} puntos, {SALIDA.stat().st_size / 1e6:.2f} MB -> {SALIDA}")


if __name__ == "__main__":
    main()

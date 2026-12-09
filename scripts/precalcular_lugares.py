"""
Precalcula los lugares y las calles de la Comunidad de Madrid para el destino
del planificador («llegar a un sitio, no a una parada»).

    pip install osmium          # solo para este script, no lo usa la web
    python -m scripts.precalcular_lugares --pbf RUTA/madrid-latest.osm.pbf

El .pbf es el extracto de OpenStreetMap de Geofabrik (86 MB el 2026-12-07):

    https://download.geofabrik.de/europe/spain/madrid-latest.osm.pbf

POR QUÉ UN ARCHIVO Y NO UN BUSCADOR EN EL SERVIDOR (decisión de Abril,
2026-12-09): la búsqueda se hace en el navegador, así que lo que escribes no
sale del móvil, igual que el paseo a la estación. Son ~2,8 MB, 0,8 MB
comprimidos, y se piden solo al buscar un destino. Los números de portal no
están: para eso se preguntará a CartoCiudad.

Salida, frontend/datos/lugares.json:

    {"zonas": ["Sol", "Alcalá de Henares", ...],
     "lugares": [[nombre, lat, lon, tipo, índice de zona(, 1)], ...]}

El 1 final solo va en los sitios con Wikipedia o Wikidata (ver conocido()).
El buscador los sube.

`tipo` es una de las claves de TIPOS (o "calle"). La zona es el barrio o el
pueblo más cercano: sin ella, las 46.000 calles tendrían cientos de «Calle
Mayor» imposibles de distinguir.

Las calles con el mismo nombre se juntan si están a menos de ~1 km: es la
misma calle partida en tramos. Más lejos, son calles distintas de pueblos
distintos.
"""

import argparse
import json
import math
import os
import unicodedata

import osmium

SALIDA = os.path.join(os.path.dirname(__file__), "..", "frontend", "datos", "lugares.json")

# Qué cuenta como lugar al que alguien quiere ir, por tipo. Se dejaron fuera
# a propósito supermercados (1.776, casi todos «Mercadona», «Dia»...),
# residencias, parques de bomberos y escuelas infantiles: ruido que tapaba a
# lo que se busca. Editable.
TIPOS = {
    "museo": {"tourism": {"museum", "gallery"}, "amenity": {"arts_centre"}},
    "monumento": {"historic": None, "tourism": {"attraction", "viewpoint"}},
    "parque": {"leisure": {"park", "garden"}, "tourism": {"zoo", "theme_park", "aquarium"}},
    "hospital": {"amenity": {"hospital", "clinic"}, "building": {"hospital"}},
    "educacion": {"amenity": {"university", "college", "school", "library"}, "building": {"university"}},
    "deporte": {"leisure": {"stadium", "sports_centre", "water_park", "swimming_pool"}, "building": {"stadium"}},
    "cultura": {"amenity": {"theatre", "cinema", "conference_centre", "exhibition_centre", "community_centre"}},
    "compras": {"shop": {"mall", "department_store"}, "amenity": {"marketplace"}},
    "hotel": {"tourism": {"hotel"}},
    "gobierno": {"amenity": {"townhall", "courthouse", "police", "post_office", "embassy"}, "office": {"government"}, "building": {"government"}},
    "culto": {"amenity": {"place_of_worship"}},
    "transporte": {"aeroway": {"aerodrome", "terminal"}, "amenity": {"bus_station"}},
}

VIAS = {
    "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
    "living_street", "pedestrian", "service", "footway", "track", "road",
}

# Barrios y pueblos que hacen de «zona». Sin "city": Madrid es un solo nodo
# en Sol y robaría la zona a medio municipio.
ZONAS = {"suburb", "quarter", "neighbourhood", "town", "village", "hamlet"}


def tipo_de(tags):
    for tipo, claves in TIPOS.items():
        for clave, valores in claves.items():
            valor = tags.get(clave)
            if valor and (valores is None or valor in valores):
                return tipo
    return None


def conocido(tags):
    """Si tiene artículo en Wikipedia o ficha en Wikidata: la mejor señal que
    trae OpenStreetMap de que es un sitio que la gente busca. Con «prado»
    sube el museo por encima de una placa; con «atocha», la estación."""
    return bool(tags.get("wikidata") or tags.get("wikipedia"))


def _centro(puntos):
    return sum(p[0] for p in puntos) / len(puntos), sum(p[1] for p in puntos) / len(puntos)


class Lector(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.lugares = []  # (nombre, lat, lon, tipo, conocido)
        self.tramos = {}  # nombre de calle -> [(lat, lon)]
        self.zonas = []  # (nombre, lat, lon)

    def node(self, n):
        nombre = n.tags.get("name")
        if not nombre:
            return
        if n.tags.get("place") in ZONAS:
            self.zonas.append((nombre, n.location.lat, n.location.lon))
        tipo = tipo_de(n.tags)
        if tipo:
            self.lugares.append((nombre, n.location.lat, n.location.lon, tipo, conocido(n.tags)))

    def way(self, w):
        nombre = w.tags.get("name")
        if not nombre:
            return
        puntos = [(nd.lat, nd.lon) for nd in w.nodes if nd.location.valid()]
        if not puntos:
            return
        lat, lon = _centro(puntos)
        tipo = tipo_de(w.tags)
        if tipo:
            self.lugares.append((nombre, lat, lon, tipo, conocido(w.tags)))
        elif w.tags.get("highway") in VIAS:
            self.tramos.setdefault(nombre, []).append((lat, lon))

    def area(self, a):
        # Solo polígonos compuestos (relaciones): los de una vía ya salen en
        # way(). El Prado, el Retiro o Faunia están dibujados así, y sin esto
        # no aparecían.
        if a.from_way():
            return
        nombre, tipo = a.tags.get("name"), tipo_de(a.tags)
        if not (nombre and tipo):
            return
        puntos = [(n.lat, n.lon) for anillo in a.outer_rings() for n in anillo if n.location.valid()]
        if puntos:
            self.lugares.append((nombre, *_centro(puntos), tipo, conocido(a.tags)))


def _juntar(puntos, umbral_lat, umbral_lon):
    """Agrupa puntos cercanos; devuelve el primero de cada grupo."""
    grupos = []
    for lat, lon in puntos:
        if not any(abs(g[0] - lat) < umbral_lat and abs(g[1] - lon) < umbral_lon for g in grupos):
            grupos.append((lat, lon))
    return grupos


class Zonas:
    """El barrio o pueblo más cercano, con una rejilla de 0,1° para no mirar los 2.000 cada vez."""

    def __init__(self, zonas):
        self.nombres = sorted({nombre for nombre, _, _ in zonas})
        indice = {nombre: i for i, nombre in enumerate(self.nombres)}
        self.rejilla = {}
        for nombre, lat, lon in zonas:
            self.rejilla.setdefault((int(lat * 10), int(lon * 10)), []).append((lat, lon, indice[nombre]))

    def de(self, lat, lon):
        celda = (int(lat * 10), int(lon * 10))
        candidatas = [
            z for dlat in (-1, 0, 1) for dlon in (-1, 0, 1)
            for z in self.rejilla.get((celda[0] + dlat, celda[1] + dlon), [])
        ]
        if not candidatas:
            return None
        # Un grado de longitud en Madrid mide 0,76 de uno de latitud.
        return min(candidatas, key=lambda z: (z[0] - lat) ** 2 + ((z[1] - lon) * 0.76) ** 2)[2]


def normalizar(texto):
    sin = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin if not unicodedata.combining(c))


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    argumentos.add_argument("--pbf", required=True, help="extracto de Madrid de Geofabrik")
    pbf = argumentos.parse_args().pbf

    lector = Lector()
    lector.apply_file(pbf, locations=True)
    zonas = Zonas(lector.zonas)

    filas = []
    vistos = {}
    # Los conocidos primero: si un sitio está dos veces y solo una lleva
    # Wikidata (el nodo sí, el polígono no), se queda esa.
    for nombre, lat, lon, tipo, es_conocido in sorted(lector.lugares, key=lambda l: not l[4]):
        # El mismo sitio dibujado dos veces (nodo y polígono, o dos edificios
        # de un hospital con el mismo nombre): a menos de ~200 m, uno.
        clave = normalizar(nombre)
        if any(abs(a - lat) < 0.002 and abs(o - lon) < 0.0026 for a, o in vistos.get(clave, [])):
            continue
        vistos.setdefault(clave, []).append((lat, lon))
        fila = [nombre, round(lat, 5), round(lon, 5), tipo, zonas.de(lat, lon)]
        # Sexta columna solo si es conocido: así no pesa en los demás.
        filas.append(fila + [1] if es_conocido else fila)

    for nombre, tramos in lector.tramos.items():
        for lat, lon in _juntar(tramos, 0.01, 0.013):
            filas.append([nombre, round(lat, 4), round(lon, 4), "calle", zonas.de(lat, lon)])

    filas.sort(key=lambda f: normalizar(f[0]))
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as archivo:
        json.dump({"zonas": zonas.nombres, "lugares": filas}, archivo, ensure_ascii=False, separators=(",", ":"))

    calles = sum(1 for f in filas if f[3] == "calle")
    print(f"{SALIDA}: {len(filas) - calles} lugares y {calles} calles, "
          f"{os.path.getsize(SALIDA) / 1e6:.2f} MB, {len(zonas.nombres)} zonas")
    sin_zona = sum(1 for f in filas if f[4] is None)
    if sin_zona:
        print(f"Aviso: {sin_zona} sin zona (lejos de cualquier barrio o pueblo).")


if __name__ == "__main__":
    main()

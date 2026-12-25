"""
Genera frontend/datos/provincias.json: el contorno de las provincias, para
tapar en gris las que Moom aún no cubre (frontend/js/provincias.js).

    python -m scripts.precalcular_provincias

Sale de es-atlas (licencia MIT), que es el equipamiento geográfico de
referencia del Instituto Geográfico Nacional ya simplificado: unos 200 m de
precisión, de sobra para verse de lejos. El IGN permite el uso libre citándolo;
la cita va en la atribución del mapa.

Los límites no cambian con los volcados: basta con ejecutarlo una vez.
"""

import json
import pathlib

import requests

URL = "https://unpkg.com/es-atlas@0.6.0/es/provinces.json"
DESTINO = pathlib.Path(__file__).parent.parent / "frontend/datos/provincias.json"
# 52 con Ceuta y Melilla.
PROVINCIAS = 52


def _arcos(topologia):
    """Los arcos de TopoJSON, que vienen en diferencias, como [lat, lon]."""
    (escala_x, escala_y), (origen_x, origen_y) = topologia["transform"]["scale"], topologia["transform"]["translate"]
    for arco in topologia["arcs"]:
        x = y = 0
        puntos = []
        for dx, dy in arco:
            x, y = x + dx, y + dy
            puntos.append([round(y * escala_y + origen_y, 3), round(x * escala_x + origen_x, 3)])
        yield puntos


def leer(topologia):
    """{nombre: [polígono]}; cada polígono, [contorno, hueco, ...]."""
    arcos = list(_arcos(topologia))

    def anillo(indices):
        puntos = []
        for i in indices:
            # Un índice negativo es el mismo arco recorrido al revés.
            arco = arcos[i] if i >= 0 else arcos[~i][::-1]
            puntos += arco[1:] if puntos else arco
        return puntos

    provincias = {}
    for g in topologia["objects"]["provinces"]["geometries"]:
        # Gibraltar viene como «Territorio no asociado a ninguna provincia».
        if not g.get("arcs") or "no asociado" in g["properties"]["name"]:
            continue
        poligonos = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        # Al simplificar, los islotes se quedan en dos puntos: no se dibujan.
        anillos = [[a for a in map(anillo, p) if len(a) > 3] for p in poligonos]
        provincias[g["properties"]["name"]] = [p for p in anillos if p]
    return provincias


if __name__ == "__main__":
    respuesta = requests.get(URL, timeout=(5, 30))
    respuesta.raise_for_status()
    provincias = leer(respuesta.json())
    if len(provincias) != PROVINCIAS or not all(provincias.values()):
        raise SystemExit(f"se esperaban {PROVINCIAS} provincias con contorno y hay {len(provincias)}")
    DESTINO.write_text(json.dumps(provincias, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{DESTINO.name}: {len(provincias)} provincias, {DESTINO.stat().st_size / 1024:.0f} KB")

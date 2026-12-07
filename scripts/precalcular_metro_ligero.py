"""
Precalcula Metro Ligero a partir del GTFS del CRTM:

    python -m scripts.precalcular_metro_ligero [--zip RUTA]

Escribe backend/data/precalculado/metro_ligero.json con estaciones, líneas y
colores. Se versiona, como cercanias.json, y se regenera a mano cuando el CRTM
publique un volcado nuevo. Sin --zip lo descarga (400 KB, sin clave).

LO QUE SE COMPROBÓ ANTES DE ESCRIBIR ESTO (2026-12-07, volcado 20261118).
Una sola tanda de consultas, el lunes hacia las 18:00: lo que dependa de la
hora o del día está SIN MEDIR y se dice en cada punto.

- Cuatro líneas: ML1, ML2, ML3 y la ML4, el tranvía de Parla, que el CRTM
  publica dentro de Metro Ligero. Calendario hasta el 18-11-2027.
- La API de widgets del CRTM responde con el modo 10 (codStop "10_20") igual
  que con Metro, así que se reutiliza todo su camino: codAnden, /metro/parada
  y la agrupación por destino. En los trasbordos devuelve también los trenes
  de Metro: Colonia Jardín trae los de la 10, Pinar de Chamartín los de la 4.
- En esa consulta la ML1 vino muy pobre (Fuente de la Mora vacía, Pinar de
  Chamartín sin ningún tranvía, Antonio Saura con uno), y la ML2, la ML3 y la
  ML4 respondieron. POR INVESTIGAR: si es la API, la hora o algo puntual.
- POR INVESTIGAR: si los tiempos son en vivo o de horario. codIssue viene
  vacío, como en Metro, y la ML2 y la ML3 salieron cada 15 min exactos, lo
  que apunta a horario, pero no está comprobado.
- GetLineLocation devolvió una lista vacía en la ML2 y, minutos después, un
  tranvía en Colonia Jardín: hay posiciones a ratos, sin medir con qué cobertura.
- Misma jerarquía que el GTFS de Metro, así que vale cargar_paradas_metro():
  14 estaciones por prefijo, 1 andén con parent_station (el de la ML3 en
  Colonia Jardín) y 42 andenes huérfanos, a los que se fabrica estación.
- «Cocheras» sale en mitad de los viajes normales de la ML3 (no solo en los
  de entrada o salida), así que se trata como estación. Sin contrastar con el
  plano oficial.
- `wheelchair_boarding` vale 2 («no accesible») en los 57 andenes. No se usa:
  en Metro ese campo resultó no ser fiable (ver
  scripts/precalcular_accesibilidad.py). Para Metro Ligero está SIN CONTRASTAR
  con la lista oficial, así que no se enseña ningún dato de accesibilidad.
- Los nombres vienen en mayúsculas y sin tildes agudas ("CHAMARTIN"). Se
  reponen palabra a palabra con TILDES, más abajo: son una docena y se pueden
  revisar a ojo, que es lo que hay que hacer si un volcado trae una nueva.
"""

import argparse
import csv
import io
import json
import os
import re
import tempfile
import zipfile

import requests

from backend.gtfs_loader import (
    DECIMALES_COORDENADAS,
    _andenes_a_estaciones,
    _estacion_de_cada_anden,
    _recorridos_de_la_fuente,
    cargar_paradas_metro,
)

# El portal de datos abiertos del CRTM (ArcGIS), el mismo enlace que da
# Mobility Database (mdb-2802) como fuente oficial.
URL_GTFS = "https://www.arcgis.com/sharing/rest/content/items/aaed26cc0ff64b0c947ac0bc3e033196/data"

SALIDA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "backend", "data", "precalculado", "metro_ligero.json",
)

# Mayúsculas a mayúsculas: titular() se encarga después de la caja, y respeta
# las tildes que encuentre.
TILDES = {
    "ALVAREZ": "ÁLVAREZ",
    "ANGELES": "ÁNGELES",
    "BELGICA": "BÉLGICA",
    "CATOLICOS": "CATÓLICOS",
    "CHAMARTIN": "CHAMARTÍN",
    "ESTACION": "ESTACIÓN",
    "IBAÑEZ": "IBÁÑEZ",
    "JARDIN": "JARDÍN",
    "JOSE": "JOSÉ",
    "MARIA": "MARÍA",
    "MONTEPRINCIPE": "MONTEPRÍNCIPE",
    "POLIGONO": "POLÍGONO",
}


def con_tildes(nombre):
    return re.sub(r"[^\W\d_]+", lambda m: TILDES.get(m.group(0), m.group(0)), nombre)


def precalcular(carpeta):
    paradas = cargar_paradas_metro(carpeta)
    for parada in paradas:
        parada["nombre"] = con_tildes(parada["nombre"])
        parada["lat"] = round(parada["lat"], DECIMALES_COORDENADAS)
        parada["lon"] = round(parada["lon"], DECIMALES_COORDENADAS)
        parada["ligero"] = True

    recorridos = _andenes_a_estaciones(
        _recorridos_de_la_fuente(carpeta, "utf-8-sig"),
        _estacion_de_cada_anden(carpeta, "utf-8-sig"),
    )
    for sentidos in recorridos.values():
        for sentido in sentidos:
            sentido["destino"] = con_tildes(sentido["destino"])

    with open(f"{carpeta}/routes.txt", encoding="utf-8-sig") as archivo:
        rutas = list(csv.DictReader(archivo))

    lineas = [
        {
            # Prefijo METRO- y no otro: los chips de línea de una estación
            # construyen el id así a partir del codLine de la API.
            "id": f"METRO-{fila['route_id']}",
            "numero": fila["route_short_name"],
            "nombre": fila["route_long_name"],
            "fuente": "METRO",
            "ligero": True,
            "color": fila["route_color"] or None,
            "colorTexto": fila["route_text_color"] or None,
            "sentidos": recorridos.get(fila["route_id"], []),
        }
        for fila in rutas
    ]

    colores = {
        fila["route_id"]: {
            "numero": fila["route_short_name"],
            "color": fila["route_color"],
            "color_texto": fila["route_text_color"],
        }
        for fila in rutas
    }

    return {"paradas": paradas, "lineas": lineas, "colores": colores}


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    argumentos.add_argument("--zip", help="GTFS ya descargado, en vez de bajarlo")
    opciones = argumentos.parse_args()

    if opciones.zip:
        with open(opciones.zip, "rb") as archivo:
            contenido = archivo.read()
    else:
        respuesta = requests.get(URL_GTFS, timeout=(5, 60))
        respuesta.raise_for_status()
        contenido = respuesta.content

    with tempfile.TemporaryDirectory() as carpeta:
        zipfile.ZipFile(io.BytesIO(contenido)).extractall(carpeta)
        datos = precalcular(carpeta)

    sin_recorrido = [l["numero"] for l in datos["lineas"] if not l["sentidos"]]
    print(
        f"{len(datos['paradas'])} estaciones, {len(datos['lineas'])} líneas"
        + (f", SIN RECORRIDO: {', '.join(sin_recorrido)}" if sin_recorrido else "")
    )

    with open(SALIDA, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()

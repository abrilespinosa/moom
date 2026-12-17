"""
Precalcula los autobuses urbanos de otros municipios (Aranjuez, Getafe...).

    python -m scripts.precalcular_urbanos [--zip RUTA]     # desde la raíz

Sin --zip baja el GTFS «Red de Autobuses Urbanos» del CRTM (9 MB, sin clave).
Escribe dos archivos de backend/data/precalculado/:

- urbanos.json: las paradas que faltaban, las líneas con su recorrido, su
  trazado por las calles y sus horarios. Lo mezclan cargar_todas_las_paradas(),
  cargar_lineas(), cargar_formas() y cargar_horarios() de gtfs_loader.
- planificador_urbanos.json: su horario para el planificador, con el mismo
  formato y los mismos arreglos que el interurbano (precalcular_bus_crtm).

Volcado del 05-12-2026, vigente hasta el 04-01-2028: 117 líneas de 35
municipios. Lo comprobado el 2026-12-17:

- Paran en las paradas par_8_ del interurbano: de las 3.079 con viajes, 3.067
  ya estaban. Aquí solo se añaden las que faltan.
- La API del CRTM ya devolvía sus llegadas en esas paradas (codMode "9",
  codLine "9__1__013_"), así que con ids CRTM-<route_id> el panel y el
  planificador las enlazan sin tocar nada. Si son en vivo o de horario, no se
  sabe: lo mismo que el interurbano (ver metro_client.py).
- Las imágenes de horario del CRTM siguen la regla del interurbano
  (9__1__013_ -> 91013H1.png, 200 en tres probadas).
- El GTFS les da color rojo E60003; van en el verde del interurbano (decisión
  de Abril, 2026-12-17), porque el rojo se confunde con Cercanías y Metro
  Ligero, y salen con su chip.

Hay que volver a ejecutarlo con cada volcado nuevo.
"""

import argparse
import csv
import json
import os
import re
import tempfile
import zipfile

import requests

from backend.gtfs_loader import (
    DECIMALES_COORDENADAS,
    DIRECTORIO_PRECALCULADO,
    _leer_precalculado,
    _lineas_desde_gtfs,
)
from scripts import precalcular_bus_crtm, precalcular_horarios
from scripts.precalcular_formas import formas_de_la_fuente

URL_GTFS = "https://crtm.maps.arcgis.com/sharing/rest/content/items/357e63c2904f43aeb5d8a267a64346d8/data"

# El del interurbano: decisión de Abril, 2026-12-17.
COLOR, COLOR_TEXTO = "8EBF42", "FFFFFF"

# Los tres dígitos del final del route_id ("9__1__013_") son el código INE del
# municipio dentro de la provincia 28. Comprobado contra el diccionario de
# municipios del INE de 2026 (diccionario26.xlsx) y contra los nombres de las
# líneas («CIRCULAR PINTO» es 113, «CIRCULAR ARROYOMOLINOS» 015). El INE
# escribe «Escorial, El»; aquí van en orden de lectura.
MUNICIPIOS = {
    "005": "Alcalá de Henares", "006": "Alcobendas", "007": "Alcorcón",
    "009": "Algete", "013": "Aranjuez", "014": "Arganda del Rey",
    "015": "Arroyomolinos", "022": "Boadilla del Monte", "038": "Cercedilla",
    "040": "Ciempozuelos", "045": "Colmenar Viejo", "047": "Collado Villalba",
    "049": "Coslada", "054": "El Escorial", "065": "Getafe",
    "068": "Guadarrama", "074": "Leganés", "080": "Majadahonda",
    "092": "Móstoles", "096": "Navalcarnero", "104": "Paracuellos de Jarama",
    "106": "Parla", "108": "Pedrezuela", "113": "Pinto",
    "115": "Pozuelo de Alarcón", "123": "Rivas-Vaciamadrid",
    "127": "Las Rozas de Madrid", "130": "San Fernando de Henares",
    "131": "San Lorenzo de El Escorial", "132": "San Martín de la Vega",
    "134": "San Sebastián de los Reyes", "148": "Torrejón de Ardoz",
    "152": "Torrelodones", "161": "Valdemoro", "903": "Tres Cantos",
}


def municipio(route_id):
    """'9__1__013_' -> 'Aranjuez'. KeyError si el volcado trae uno nuevo: mejor parar que enseñar un código."""
    return MUNICIPIOS[re.search(r"(\d{3})_$", route_id).group(1)]


def paradas_que_faltan(carpeta):
    """Las paradas con viajes que no están ya en paradas.json, con el formato de cargar_paradas_crtm()."""
    ya = {p["id"] for p in _leer_precalculado("paradas.json")}
    usadas = set()
    with open(f"{carpeta}/stop_times.txt", encoding="utf-8-sig") as archivo:
        lector = csv.reader(archivo)
        i_parada = next(lector).index("stop_id")
        usadas.update(fila[i_parada] for fila in lector)

    with open(f"{carpeta}/stops.txt", encoding="utf-8-sig") as archivo:
        return [
            {
                "id": fila["stop_id"],
                "nombre": fila["stop_name"],
                "lat": round(float(fila["stop_lat"]), DECIMALES_COORDENADAS),
                "lon": round(float(fila["stop_lon"]), DECIMALES_COORDENADAS),
                "fuente": "CRTM",
            }
            for fila in csv.DictReader(archivo)
            if fila["stop_id"] in usadas - ya and fila.get("location_type") != "1"
        ]


def lineas(carpeta):
    resultado = _lineas_desde_gtfs([("CRTM", carpeta, "utf-8-sig")])
    for linea in resultado:
        linea["color"], linea["colorTexto"] = COLOR, COLOR_TEXTO
        linea["municipio"] = municipio(linea["id"].removeprefix("CRTM-"))
    return resultado


def _escribir(nombre, datos):
    ruta = os.path.join(DIRECTORIO_PRECALCULADO, nombre)
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, separators=(",", ":"))
    return f"{ruta}: {os.path.getsize(ruta) / 1e6:.2f} MB"


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    argumentos.add_argument("--zip", help="GTFS ya descargado, en vez de bajarlo")
    opciones = argumentos.parse_args()

    with tempfile.TemporaryDirectory() as carpeta:
        ruta_zip = opciones.zip
        if not ruta_zip:
            respuesta = requests.get(URL_GTFS, timeout=(5, 120))
            respuesta.raise_for_status()
            ruta_zip = os.path.join(carpeta, "gtfs.zip")
            with open(ruta_zip, "wb") as archivo:
                archivo.write(respuesta.content)
        zipfile.ZipFile(ruta_zip).extractall(carpeta)

        horarios, _ = precalcular_horarios.construir([("CRTM", carpeta, "utf-8-sig")])
        datos = {
            "paradas": paradas_que_faltan(carpeta),
            "lineas": lineas(carpeta),
            "formas": formas_de_la_fuente(ruta_zip, "CRTM"),
            "horarios": horarios,
        }
        print(_escribir("urbanos.json", datos))
        sin_recorrido = sum(1 for l in datos["lineas"] if not l["sentidos"])
        print(
            f"  {len(datos['paradas'])} paradas nuevas, {len(datos['lineas'])} líneas "
            f"({sin_recorrido} sin recorrido) de {len({l['municipio'] for l in datos['lineas']})} "
            f"municipios, {len(datos['formas'])} con trazado, {len(horarios)} con horario"
        )

        # Después de urbanos.json: el planificador necesita las coordenadas de
        # las paradas nuevas, y las lee con cargar_todas_las_paradas().
        planificador = precalcular_bus_crtm.precalcular(carpeta)
        print(_escribir("planificador_urbanos.json", planificador))
        print(
            f"  {len(planificador['patrones'])} patrones, vigente hasta "
            f"{max(s['hasta'] for s in planificador['servicios'].values())}"
        )


if __name__ == "__main__":
    main()

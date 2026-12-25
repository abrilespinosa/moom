"""
Precalcula los autobuses urbanos de Fuenlabrada (EMTF).

    python -m scripts.precalcular_fuenlabrada [--zip RUTA]     # desde la raíz

Escribe backend/data/precalculado/fuenlabrada.json, con el formato de
urbanos.json: paradas que faltaban, líneas, trazados y horarios. Son lo que se
enseña; los viajes de cada día y el directo los baja backend/fuenlabrada.py,
porque la EMTF solo publica unas dos semanas.

Volcado del 25-12-2026: 8 líneas y 173 paradas, 104 de ellas ya del CRTM con el
mismo código (la que más se separa, 17 m). Las otras 69 también llevan
numeración del CRTM (su API conocía 8 de las 10 que se miraron), así que van
con el mismo prefijo, par_8_.

Hay que volver a ejecutarlo si cambian las líneas o las paradas. FUERA de
Navidad y verano: los horarios salen de los servicios Laborable, Sábado y
Domingo de esas dos semanas.
"""

import argparse
import csv
import os
import tempfile
import zipfile

import requests

from backend.fuenlabrada import EMPRESA, URL, id_de_linea, id_de_parada
from backend.gtfs_loader import _leer_precalculado, _lineas_desde_gtfs, titular
from scripts import precalcular_horarios
from scripts.precalcular_formas import formas_de_la_fuente
from scripts.precalcular_urbanos import COLOR, COLOR_TEXTO, _escribir, paradas_que_faltan

DIAS = {"Laborable": "1111100", "Sabado": "0000010", "Domingo": "0000001"}
COLUMNAS_DIAS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

# Así viene en el volcado.
ERRATAS = {"Noctura": "Nocturna"}


def adaptar(origen, destino):
    """
    Una copia del GTFS con los ids de las demás urbanas y un calendar.txt, que
    este no trae: así sirven las mismas funciones. Solo quedan los tres
    servicios corrientes; los de fechas sueltas (Nochebuena) no son el horario
    de la línea.
    """
    def filas(nombre):
        with open(f"{origen}/{nombre}", encoding="utf-8-sig") as archivo:
            return list(csv.DictReader(archivo))

    def escribir(nombre, filas):
        with open(f"{destino}/{nombre}", "w", encoding="utf-8", newline="") as archivo:
            escritor = csv.DictWriter(archivo, filas[0].keys())
            escritor.writeheader()
            escritor.writerows(filas)

    fechas = [f["service_id"] for f in filas("calendar_dates.txt")]
    # De cada tipo, el que más días circula («Laborable Invierno» y no «... miercoles»).
    servicios = {
        max((s for s in fechas if s.startswith(tipo)), key=fechas.count): patron for tipo, patron in DIAS.items()
    }
    escribir("calendar.txt", [
        {"service_id": s, **dict(zip(COLUMNAS_DIAS, patron)), "start_date": "20260101", "end_date": "20991231"}
        for s, patron in servicios.items()
    ])

    viajes = [f for f in filas("trips.txt") if f["service_id"] in servicios]
    ids = {f["trip_id"] for f in viajes}
    escribir("trips.txt", [{**f, "route_id": id_de_linea(f["route_id"]).removeprefix("CRTM-")} for f in viajes])
    escribir("stop_times.txt", [
        {**f, "stop_id": id_de_parada(f["stop_id"])} for f in filas("stop_times.txt") if f["trip_id"] in ids
    ])
    escribir("stops.txt", [{**f, "stop_id": id_de_parada(f["stop_id"])} for f in filas("stops.txt")])
    escribir("shapes.txt", filas("shapes.txt"))
    escribir("routes.txt", [
        {**f, "route_id": id_de_linea(f["route_id"]).removeprefix("CRTM-")} for f in filas("routes.txt")
    ])


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    argumentos.add_argument("--zip", help="GTFS ya descargado, en vez de bajarlo")
    opciones = argumentos.parse_args()

    with tempfile.TemporaryDirectory() as carpeta:
        crudo, adaptado = f"{carpeta}/crudo", f"{carpeta}/adaptado"
        os.mkdir(crudo)
        os.mkdir(adaptado)
        ruta_zip = opciones.zip
        if not ruta_zip:
            respuesta = requests.get(f"{URL}/gtfs", params=EMPRESA, timeout=(5, 60))
            respuesta.raise_for_status()
            ruta_zip = f"{carpeta}/gtfs.zip"
            with open(ruta_zip, "wb") as archivo:
                archivo.write(respuesta.content)
        zipfile.ZipFile(ruta_zip).extractall(crudo)
        adaptar(crudo, adaptado)

        zip_adaptado = f"{carpeta}/adaptado.zip"
        with zipfile.ZipFile(zip_adaptado, "w") as archivo:
            for nombre in os.listdir(adaptado):
                archivo.write(f"{adaptado}/{nombre}", nombre)

        lineas = _lineas_desde_gtfs([("CRTM", adaptado, "utf-8")])
        for linea in lineas:
            for errata, bien in ERRATAS.items():
                linea["nombre"] = linea["nombre"].replace(errata, bien)
            linea.update(color=COLOR, colorTexto=COLOR_TEXTO, municipio="Fuenlabrada")

        ya = {p["id"] for p in _leer_precalculado("urbanos.json")["paradas"]}
        horarios, _ = precalcular_horarios.construir([("CRTM", adaptado, "utf-8")])
        datos = {
            "paradas": [p for p in paradas_que_faltan(adaptado) if p["id"] not in ya],
            "lineas": lineas,
            "formas": formas_de_la_fuente(zip_adaptado, "CRTM"),
            "horarios": horarios,
        }
    print(_escribir("fuenlabrada.json", datos))
    print({k: len(v) for k, v in datos.items()})
    for linea in lineas:
        print(linea["id"], titular(linea["nombre"]), [(s["destino"], len(s["paradas"])) for s in linea["sentidos"]])


if __name__ == "__main__":
    main()

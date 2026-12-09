"""
Precalcula los autobuses interurbanos del CRTM para el planificador.

    python -m scripts.precalcular_bus_crtm      # desde la raíz

Lee el GTFS crudo de backend/data/crtm/ y escribe
backend/data/precalculado/planificador_crtm.json.

Con su HORARIO real, no por frecuencia como la EMT (decisión de Abril,
2026-12-09): muchos interurbanos pasan cada 30 o 60 minutos, y suponer que
acabas de perderlo inventaba esperas de una hora. Mismo trato que Metro
Ligero y Cercanías: se sube al primero que salga después de estar listo.

Volcado: el del 29-07-2026 (vigente hasta agosto de 2027). El del 17-11
trae 11 líneas sin viajes; cuando haya uno sano, cambiarlo y regenerar.

Son 49.000 viajes y 1,2 millones de horas de paso. Guardarlas todas
pesaba megas, así que cada viaje es [salida, perfil, servicio]: la hora en
la primera parada, cuál de los perfiles del patrón (segundos desde la
primera parada hasta cada una; muchos viajes comparten el mismo) y el índice
de su service_id en "nombres_servicio".
"""

import csv
import json
import os

from backend.gtfs_loader import DIRECTORIO_PRECALCULADO

CARPETA = "backend/data/crtm"
SALIDA = os.path.join(DIRECTORIO_PRECALCULADO, "planificador_crtm.json")


def _segundos(hora):
    """'25:03:10' -> 90190. Pasadas las 24 h es el mismo día de servicio."""
    h, m, s = hora.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def _filas(nombre):
    with open(f"{CARPETA}/{nombre}", encoding="utf-8") as archivo:
        yield from csv.DictReader(archivo)


def precalcular():
    viajes = {f["trip_id"]: (f["route_id"], f["service_id"]) for f in _filas("trips.txt")}

    # csv.reader y no DictReader: son 96 MB y 1,2 millones de filas.
    paradas_de = {}
    with open(f"{CARPETA}/stop_times.txt", encoding="utf-8") as archivo:
        lector = csv.reader(archivo)
        cabecera = next(lector)
        i_viaje, i_hora, i_parada, i_orden = (
            cabecera.index(c) for c in ("trip_id", "departure_time", "stop_id", "stop_sequence")
        )
        for fila in lector:
            paradas_de.setdefault(fila[i_viaje], []).append(
                (int(fila[i_orden]), fila[i_parada], _segundos(fila[i_hora]))
            )

    nombres_servicio = sorted({servicio for _, servicio in viajes.values()})
    indice_servicio = {s: i for i, s in enumerate(nombres_servicio)}

    patrones = {}
    for viaje, paradas in paradas_de.items():
        if viaje not in viajes:
            continue
        paradas.sort()
        linea, servicio = viajes[viaje]
        cero = paradas[0][2]
        perfil = tuple(h - cero for _, _, h in paradas)
        patron = patrones.setdefault((linea, tuple(p for _, p, _ in paradas)), {"perfiles": {}, "viajes": []})
        n = patron["perfiles"].setdefault(perfil, len(patron["perfiles"]))
        patron["viajes"].append([cero, n, indice_servicio[servicio]])

    resultado = [
        {
            "linea": f"CRTM-{linea}",
            "paradas": list(secuencia),
            "perfiles": [list(p) for p in patron["perfiles"]],
            "viajes": sorted(patron["viajes"]),
        }
        for (linea, secuencia), patron in sorted(patrones.items())
    ]

    dias = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    servicios = {
        f["service_id"]: {
            "dias": [i for i, d in enumerate(dias) if f[d] == "1"],
            "desde": f["start_date"],
            "hasta": f["end_date"],
        }
        for f in _filas("calendar.txt")
    }
    excepciones = {}
    for f in _filas("calendar_dates.txt"):
        clave = "anade" if f["exception_type"] == "1" else "quita"
        excepciones.setdefault(f["date"], {"anade": [], "quita": []})[clave].append(f["service_id"])

    return {
        "servicios": servicios,
        "excepciones": excepciones,
        "nombres_servicio": nombres_servicio,
        "patrones": resultado,
    }


def main():
    datos = precalcular()
    with open(SALIDA, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, separators=(",", ":"))
    lineas = {p["linea"] for p in datos["patrones"]}
    hasta = max(s["hasta"] for s in datos["servicios"].values())
    print(
        f"{len(datos['patrones'])} patrones de {len(lineas)} líneas, "
        f"{sum(len(p['viajes']) for p in datos['patrones'])} viajes, "
        f"{sum(len(p['perfiles']) for p in datos['patrones'])} perfiles, vigente hasta {hasta}, "
        f"{os.path.getsize(SALIDA) / 1024:.0f} KB"
    )


if __name__ == "__main__":
    main()

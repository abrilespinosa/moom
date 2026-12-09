"""
Precalcula los accesos de Metro para el paseo del planificador.

    python -m scripts.precalcular_accesos      # desde la raíz

Escribe frontend/datos/accesos_metro.json:
{estación: [[lat, lon, nombre, abre, cierra], ...]}, con abre y cierra en
segundos desde la medianoche de Madrid (null si abre lo que abre Metro).

Para qué: el paseo hasta una estación iba a su punto central, que en las
grandes está a 100 o 200 m de alguna boca, y no sabía que hay accesos que
cierran antes (Moncloa, Princesa pares, a las 21:40). Ahora el navegador
anda hasta el acceso abierto más cercano.

De dónde salen:
- Los accesos: el GTFS de Metro (backend/data/metro/stops.txt, que sí está en
  el repositorio), location_type=2. Son 520 y NO están todos: Moncloa tiene
  6, pero Méndez Álvaro solo 1 (comprobado el 2026-12-09 contra los planos
  del CRTM). El servidor de mapas de Metro tiene otros (744), pero sus
  condiciones de uso están sin comprobar y no casan uno a uno con estos.
- Los horarios: backend/data/ajustes_metro/accesos_horario.csv, a mano.
"""

import csv
import json
import os

from backend.gtfs_loader import DECIMALES_COORDENADAS, cargar_todas_las_paradas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STOPS_METRO = os.path.join(RAIZ, "backend", "data", "metro", "stops.txt")
HORARIOS = os.path.join(RAIZ, "backend", "data", "ajustes_metro", "accesos_horario.csv")
SALIDA = os.path.join(RAIZ, "frontend", "datos", "accesos_metro.json")


def _segundos(hora):
    """'21:40' -> 78000; '24:30' -> 88200."""
    h, m = hora.split(":")
    return int(h) * 3600 + int(m) * 60


def leer_horarios(ruta=HORARIOS):
    with open(ruta, encoding="utf-8") as archivo:
        filas = (l for l in archivo if l.strip() and not l.startswith("#"))
        return {
            f["acceso"].strip(): (_segundos(f["abre"].strip()), _segundos(f["cierra"].strip()))
            for f in csv.DictReader(filas)
        }


def precalcular():
    estaciones = {p["id"] for p in cargar_todas_las_paradas() if p["fuente"] == "METRO"}
    horarios = leer_horarios()
    accesos = {}
    with open(STOPS_METRO, encoding="utf-8-sig") as archivo:
        for f in csv.DictReader(archivo):
            if f["location_type"] != "2" or f["parent_station"] not in estaciones:
                continue
            abre, cierra = horarios.pop(f["stop_id"], (None, None))
            accesos.setdefault(f["parent_station"], []).append([
                round(float(f["stop_lat"]), DECIMALES_COORDENADAS),
                round(float(f["stop_lon"]), DECIMALES_COORDENADAS),
                f["stop_name"],
                abre,
                cierra,
            ])
    if horarios:
        # Un acceso del CSV que ya no está en el GTFS: el horario no se aplica
        # y nadie se enteraría.
        raise SystemExit(f"accesos_horario.csv nombra accesos que no están en el GTFS: {sorted(horarios)}")
    return accesos


def main():
    accesos = precalcular()
    with open(SALIDA, "w", encoding="utf-8") as archivo:
        json.dump(accesos, archivo, ensure_ascii=False, separators=(",", ":"))
    especiales = sum(1 for lista in accesos.values() for a in lista if a[3] is not None)
    print(
        f"{sum(map(len, accesos.values()))} accesos de {len(accesos)} estaciones, "
        f"{especiales} con horario especial, {os.path.getsize(SALIDA) / 1024:.0f} KB"
    )


if __name__ == "__main__":
    main()

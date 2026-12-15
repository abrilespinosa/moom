"""
Precalcula los autobuses de la EMT para el planificador multimodal.

    python -m scripts.precalcular_bus_emt      # desde la raíz

Lee el GTFS crudo de backend/data/emt/ (bajarlo a mano: la URL está en
scripts/precalcular_formas.py) y escribe
backend/data/precalculado/planificador_emt.json.

La EMT SÍ publica la hora teórica de cada autobús (comprobado el 2026-12-09
en el volcado del 2026-12-05): cada viaje de trips.txt es un autobús real
(la 27 sale de cabecera a las 5:25, 5:31, 5:37…). frequencies.txt solo
repite el intervalo de cada hora en cada viaje de esa hora, así que NO se usa:
contar sus franjas multiplicaba los autobuses (salía la 27 cada 4 s).

Aun así el planificador la trata como Metro (decisión de Abril, 2026-12-09):
espera del intervalo entero, llegada aproximada, y en la fase 2 se afina con
los tiempos en vivo de la EMT. Un autobús va con el tráfico y su hora
teórica promete más de lo que se cumple.

Un patrón es una línea con una secuencia fija de paradas, igual que en
Metro Ligero. Para cada uno se guarda:
- acumulado: segundos desde la primera parada hasta cada una, la mediana de
  todos sus viajes.
- factores, por servicio: cuánto se escala ese acumulado según la hora de
  salida de cabecera (ver factores_por_hora).
- por servicio (LA laborable, SA sábado, FE festivo, LJ, VV y especiales):
  cuándo sale el primero y el último de cabecera, y el intervalo medio de
  8:00 a 20:00 (o de todo el día si no circula en esa franja, como los
  búhos), contando la salida de cada viaje.

calendar.txt y calendar_dates.txt se guardan tal cual, como en Metro Ligero:
el backend decide con la fecha que le manda el navegador. Los festivos ya
vienen bien en calendar_dates.txt (el 25-12 quita LA y pone FE).
"""

import csv
import json
import math
import os
import statistics

from backend.gtfs_loader import DIRECTORIO_PRECALCULADO

CARPETA = "backend/data/emt"
SALIDA = os.path.join(DIRECTORIO_PRECALCULADO, "planificador_emt.json")

# La franja en la que se mide el intervalo, la misma que en Metro.
DESDE_INTERVALO = 8 * 3600
HASTA_INTERVALO = 20 * 3600


def _segundos(hora):
    """'25:03:10' -> 90190. Pasadas las 24 h es el mismo día de servicio."""
    h, m, s = hora.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def _filas(nombre):
    with open(f"{CARPETA}/{nombre}", encoding="utf-8") as archivo:
        yield from csv.DictReader(archivo)


def intervalo_medio(horas):
    """
    Segundos medios entre salidas de 8:00 a 20:00; si no sale ninguna en esa
    franja (búhos, refuerzos), los de todo su horario.
    """
    de_dia = [h for h in horas if DESDE_INTERVALO <= h < HASTA_INTERVALO]
    if len(de_dia) >= 2:
        return round((HASTA_INTERVALO - DESDE_INTERVALO) / len(de_dia))
    if len(horas) >= 2:
        return round((max(horas) - min(horas)) / (len(horas) - 1))
    # Una sola salida al día: no hay intervalo que medir. Esperar un día
    # entero haría el patrón inútil, que es lo correcto para un viaje suelto.
    return 24 * 3600


def factores_por_hora(totales, total_mediano):
    """
    [factor por hora de salida de cabecera, desde las 0:00], o None en las
    horas sin salidas. El factor multiplica el acumulado: lo que tarda el
    autobús a esa hora frente a la mediana del día.

    El horario de la EMT ya trae el tráfico típico: la 27 en laborable tarda
    40 min saliendo a las 6:00, 49 a las 8:00 y 34 a las 23:00 (volcado del
    2026-12-05). Con una sola mediana para todo el día, de noche sobraban
    hasta 13 min. Mediana ALTA de cada hora y redondeo hacia arriba: tirar
    alto, mejor llegar pronto (decisión de Abril, 2026-12-15).
    """
    por_hora = {}
    for cero, total in totales:
        por_hora.setdefault(cero // 3600, []).append(total)
    factores = [None] * (max(por_hora) + 1)
    for hora, lista in por_hora.items():
        lista.sort()
        factores[hora] = math.ceil(lista[len(lista) // 2] / total_mediano * 100) / 100
    return factores


def precalcular():
    viajes = {f["trip_id"]: (f["route_id"], f["service_id"]) for f in _filas("trips.txt")}

    # csv.reader y no DictReader: son 100 MB y 2 millones de filas.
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

    patrones = {}
    for viaje, paradas in paradas_de.items():
        paradas.sort()
        linea, servicio = viajes[viaje]
        secuencia = tuple(p for _, p, _ in paradas)
        cero = paradas[0][2]
        patron = patrones.setdefault((linea, secuencia), {"tiempos": [], "salidas": {}, "totales": {}})
        patron["tiempos"].append([h - cero for _, _, h in paradas])
        patron["salidas"].setdefault(servicio, []).append(cero)
        patron["totales"].setdefault(servicio, []).append((cero, paradas[-1][2] - cero))

    resultado = []
    for (linea, secuencia), patron in sorted(patrones.items()):
        acumulado = [round(statistics.median(columna)) for columna in zip(*patron["tiempos"])]
        resultado.append({
            "linea": f"EMT-{linea}",
            "paradas": list(secuencia),
            "acumulado": acumulado,
            # ponytail: un intervalo por servicio (la media de 8:00 a 20:00).
            # En hora punta pasan más y de noche menos; las salidas exactas
            # por hora están en frequencies.txt si hace falta afinarlo.
            "servicios": {
                servicio: {
                    "abre": min(horas),
                    "cierra": max(horas),
                    "intervalo": intervalo_medio(horas),
                    **({"factores": factores_por_hora(patron["totales"][servicio], acumulado[-1])} if acumulado[-1] else {}),
                }
                for servicio, horas in sorted(patron["salidas"].items())
            },
        })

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

    return {"servicios": servicios, "excepciones": excepciones, "patrones": resultado}


def main():
    datos = precalcular()
    with open(SALIDA, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, separators=(",", ":"))
    lineas = {p["linea"] for p in datos["patrones"]}
    hasta = max(s["hasta"] for s in datos["servicios"].values())
    print(
        f"{len(datos['patrones'])} patrones de {len(lineas)} líneas, vigente hasta {hasta}, "
        f"{os.path.getsize(SALIDA) / 1024:.0f} KB"
    )


if __name__ == "__main__":
    main()

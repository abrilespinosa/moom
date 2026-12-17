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
import math
import os
import statistics
from collections import Counter

from backend.gtfs_loader import DIRECTORIO_PRECALCULADO, cargar_todas_las_paradas

CARPETA = "backend/data/crtm"
SALIDA = os.path.join(DIRECTORIO_PRECALCULADO, "planificador_crtm.json")


def _segundos(hora):
    """'25:03:10' -> 90190. Pasadas las 24 h es el mismo día de servicio."""
    h, m, s = hora.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def _filas(nombre, carpeta=CARPETA):
    with open(f"{carpeta}/{nombre}", encoding="utf-8") as archivo:
        yield from csv.DictReader(archivo)


def _km(a, b):
    """En línea recta. Un grado de longitud en Madrid mide 0,76 de uno de latitud."""
    dy = (a["lat"] - b["lat"]) * 111.2
    dx = (a["lon"] - b["lon"]) * 111.2 * math.cos(math.radians(40.4))
    return math.hypot(dx, dy)


def _bueno(perfil):
    """
    Que el autobús avance: horas que nunca bajan y que no acaban en 0.
    Una sola parada no tiene trayecto y vale tal cual.
    """
    return len(perfil) == 1 or (perfil[-1] > 0 and all(a <= b for a, b in zip(perfil, perfil[1:])))


# Más de una hora entre dos paradas seguidas a menos de esto no es un tramo:
# es el autobús parado. Medido en el volcado del 29-07-2026: los 27 saltos
# así van a ≤ 4,6 km/h y los 224 reales (expresos como la 337, 35 km en
# 80 min) a ≥ 6,9 km/h.
VELOCIDAD_MINIMA = 5  # km/h


def _trozos(secuencia, horas, paradas):
    """
    [(desde, hasta)] en que se parte un viaje del CRTM, arreglando antes
    `horas` en su sitio. Dos defectos del volcado:

    - Una parada suelta con la hora de otra vuelta (la 529H pasa por una a
      las 23:38:54 entre las 00:38 y las 00:40; 96 paradas así): toma la
      hora intermedia entre sus vecinas.
    - Varias vueltas del mismo autobús en un solo trip_id (la 551 sale a las
      05:00, vuelve a su cabecera y sigue a las 15:00; el planificador decía
      que estabas nueve horas en el autobús): se parte en el hueco. Un trozo
      de una sola parada (la espera en cabecera antes de salir) se tira.
    """
    for k in range(1, len(horas) - 1):
        if not horas[k - 1] <= horas[k] <= horas[k + 1] and horas[k - 1] <= horas[k + 1]:
            horas[k] = (horas[k - 1] + horas[k + 1]) // 2
    cortes = [0]
    for k in range(len(horas) - 1):
        a, b = secuencia[k], secuencia[k + 1]
        segundos = horas[k + 1] - horas[k]
        if segundos > 3600 and a in paradas and b in paradas:
            if _km(paradas[a], paradas[b]) / (segundos / 3600) < VELOCIDAD_MINIMA:
                cortes.append(k + 1)
    cortes.append(len(horas))
    return [(a, b) for a, b in zip(cortes, cortes[1:]) if b - a > 1 or len(horas) == 1]


# Ventana para comparar un viaje con sus vecinos del mismo patrón y servicio.
VENTANA_VECINOS = 3600  # s


def _sin_optimistas(viajes):
    """
    [(cero, perfil, servicio)] con cada perfil subido a la mediana ALTA de
    los viajes que salen a ±VENTANA_VECINOS con las mismas paradas y el
    mismo servicio. Subir sí, bajar nunca.

    El GTFS del CRTM alterna perfiles que se contradicen: el 193 exprés a
    las 7:10 tarda 40 min hasta San Agustín y a las 7:15, 27 (Abril: «unos
    35 sin tráfico»). La API del CRTM da ese mismo 27, así que no es solo el
    volcado viejo. Decisión de Abril, 2026-12-15: tirar alto, mejor llegar
    pronto que tarde. La mediana y no el más lento: un viaje defectuoso de
    51 min en la 512 arrastraba a todos sus vecinos de 15.
    """
    resultado = []
    for cero, perfil, servicio in viajes:
        vecinos = sorted(
            (p for c, p, s in viajes if s == servicio and abs(c - cero) <= VENTANA_VECINOS),
            key=lambda p: p[-1],
        )
        alta = vecinos[len(vecinos) // 2]
        resultado.append((cero, alta if alta[-1] > perfil[-1] else perfil, servicio))
    return resultado


def precalcular(carpeta=CARPETA):
    """
    `carpeta`: el GTFS que se lee. Además del interurbano, lo usa
    scripts/precalcular_urbanos.py con el de los urbanos de otros municipios,
    que es del mismo CRTM y tiene los mismos defectos.
    """
    viajes = {f["trip_id"]: (f["route_id"], f["service_id"]) for f in _filas("trips.txt", carpeta)}

    # csv.reader y no DictReader: son 96 MB y 1,2 millones de filas.
    paradas_de = {}
    with open(f"{carpeta}/stop_times.txt", encoding="utf-8") as archivo:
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

    paradas = {p["id"]: p for p in cargar_todas_las_paradas()}

    por_patron = {}
    for viaje, filas in paradas_de.items():
        if viaje not in viajes:
            continue
        filas.sort()
        linea, servicio = viajes[viaje]
        secuencia = [p for _, p, _ in filas]
        horas = [h for _, _, h in filas]
        for desde, hasta in _trozos(secuencia, horas, paradas):
            cero = horas[desde]
            por_patron.setdefault((linea, tuple(secuencia[desde:hasta])), []).append(
                (cero, tuple(h - cero for h in horas[desde:hasta]), indice_servicio[servicio])
            )

    # 954 de los 49.398 viajes del volcado del 29-07-2026 traen la MISMA hora
    # en todas sus paradas (p. ej. la 713 y la 430): el planificador decía
    # «0 min» de autobús. Su salida sí vale; lo que tarda se toma del perfil
    # más usado de su mismo patrón. Lo mismo con los que tienen una parada
    # fuera de orden (la 151 pasa por una a −2.162 s de la salida): darían
    # tramos negativos o de una hora.
    #
    # Si el patrón no tiene ninguno bueno (480 viajes; la N204, la 199A, la
    # 640, la 666, la 667, la 669A, la 911 y la 912 enteras), se estima por
    # distancia en línea recta con la velocidad mediana de los viajes buenos
    # (108 s/km en este volcado, ~33 km/h) y el patrón va "estimada": el
    # planificador lo enseña como aproximado. Decisión de Abril, 2026-12-14:
    # mejor un «≈» que quitar esas líneas. Medido sobre los viajes buenos
    # enteros: mediana sin sesgo, pero del −46 % al +65 % entre p10 y p90.
    # Recta con término por parada no sirvió (coeficientes absurdos).

    def km_de(secuencia):
        return [_km(paradas[a], paradas[b]) for a, b in zip(secuencia, secuencia[1:])]

    # Un perfil por patrón, el más usado: contar cada perfil distinto pesa
    # de más los urbanos con muchas variantes, más lentos (salía 142 s/km).
    muestras = []
    for (_, secuencia), lista in por_patron.items():
        buenos = Counter(perfil for _, perfil, _ in lista if _bueno(perfil))
        if buenos and all(p in paradas for p in secuencia) and sum(km_de(secuencia)) > 0.5:
            muestras.append(buenos.most_common(1)[0][0][-1] / sum(km_de(secuencia)))
    segundos_por_km = statistics.median(muestras)

    patrones = {}
    estimados = descartados = 0
    for clave, lista in por_patron.items():
        buenos = Counter(perfil for _, perfil, _ in lista if _bueno(perfil))
        patron = {"perfiles": {}, "viajes": []}
        if not buenos and len(clave[1]) > 1:
            if not all(p in paradas for p in clave[1]):
                descartados += len(lista)
                continue
            acumulado, perfil = 0, [0]
            for km in km_de(clave[1]):
                acumulado += km * segundos_por_km
                perfil.append(round(acumulado))
            buenos = Counter({tuple(perfil): 1})
            patron["estimada"] = True
            estimados += len(lista)
        arreglados = [
            (cero, perfil if _bueno(perfil) else buenos.most_common(1)[0][0], servicio)
            for cero, perfil, servicio in lista
        ]
        for cero, perfil, servicio in _sin_optimistas(arreglados):
            n = patron["perfiles"].setdefault(perfil, len(patron["perfiles"]))
            patron["viajes"].append([cero, n, servicio])
        patrones[clave] = patron
    print(f"{estimados} viajes estimados a {segundos_por_km:.0f} s/km; {descartados} descartados (paradas sin coordenadas)")

    resultado = [
        {
            "linea": f"CRTM-{linea}",
            "paradas": list(secuencia),
            "perfiles": [list(p) for p in patron["perfiles"]],
            "viajes": sorted(patron["viajes"]),
            **({"estimada": True} if patron.get("estimada") else {}),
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
        for f in _filas("calendar.txt", carpeta)
    }
    excepciones = {}
    for f in _filas("calendar_dates.txt", carpeta):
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

"""
Precalcula Metro Ligero a partir del GTFS del CRTM:

    python -m scripts.precalcular_metro_ligero [--zip RUTA]

Escribe backend/data/precalculado/metro_ligero.json con estaciones, líneas y
colores, y metro_ligero_horario.json con el horario para el planificador. Se versiona, como cercanias.json, y se regenera a mano cuando el CRTM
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

SALIDA_HORARIO = os.path.join(
    os.path.dirname(__file__), "..", "backend", "data", "precalculado", "metro_ligero_horario.json"
)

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


# Las horas de stop_times van UNA HORA POR DETRÁS de la realidad. En los 3.001
# viajes del volcado 20261118, la hora que lleva el propio trip_id
# ("..._04:55:00_...") es exactamente 60 min más tarde que la primera de
# stop_times, y la buena es la del trip_id: el primer tranvía de la ML1 en
# Pinar de Chamartín sale hacia las 6:05 (lo confirmó Abril, que lo usa), y
# stop_times decía 5:05. Parece exportado en UTC.
#
# ¿Y en verano serían 2 h? No con este volcado (comprobado el 2026-12-09):
# sus cuatro servicios cubren de noviembre de 2026 a noviembre de 2027 con
# los MISMOS viajes, así que la diferencia es la misma todo el año. Lo que sí
# podría pasar es que un volcado exportado en verano llegue con 2 h. Por eso
# el desfase no es una constante: se mide en cada volcado contra el trip_id,
# y si no es el mismo en todos los viajes el script se para.


def desfase_del_volcado(paradas_de):
    """
    Segundos que hay que sumar a stop_times para llegar a la hora real: la
    del trip_id menos la primera de stop_times, igual en todos los viajes.
    """
    desfases = set()
    for viaje, paradas in paradas_de.items():
        hora_del_nombre = _segundos(viaje.split("_")[3])
        desfases.add((hora_del_nombre - min(paradas)[2]) % (24 * 3600))
    if len(desfases) != 1:
        raise SystemExit(
            f"El desfase entre el trip_id y stop_times no es único: {sorted(desfases)}. "
            "Revisar el volcado antes de generar el horario."
        )
    return desfases.pop()


# Un viaje que, ya corregido, empieza antes de esta hora es de la noche
# anterior (la ML1 cierra hacia la 1:40) y no del amanecer. Se pasa al
# formato GTFS de "pasadas las 24": 1:01 -> 25:01 del mismo día de servicio.
# El primer tranvía del día (Parla) sale a las 4:44.
CORTE_MADRUGADA = 4 * 3600


def _segundos(hora):
    """'25:03:10' -> 90190. Pasadas las 24 h es el mismo día de servicio."""
    h, m, s = hora.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def horario(carpeta):
    """
    El horario de Metro Ligero agrupado como lo necesita el planificador.

    A diferencia de Metro, este GTFS trae la hora de cada tranvía (comprobado
    el 2026-12-08: frequencies.txt vacío, horas con segundos), y la llegada y
    la salida coinciden en todas las paradas, así que basta una hora por
    parada.

    Un "patrón" es una línea con una secuencia concreta de estaciones. Todos
    sus viajes paran en las mismas estaciones en el mismo orden, que es lo
    que RAPTOR necesita para recorrerlos de una vez. Una misma línea puede
    tener varios (viajes cortos, entradas a cocheras).

    Los días: calendar.txt da cuatro tipos (lunes a jueves, viernes, sábado y
    domingo) y calendar_dates.txt los cambia en los festivos. Se guardan tal
    cual y el backend decide con la fecha que le mande el navegador, porque
    el backend no sabe qué día es en Madrid (sin tzdata en Vercel).
    """
    estacion_de = _estacion_de_cada_anden(carpeta, "utf-8-sig")

    def filas(nombre):
        with open(f"{carpeta}/{nombre}", encoding="utf-8-sig") as archivo:
            yield from csv.DictReader(archivo)

    viajes = {f["trip_id"]: (f["route_id"], f["service_id"]) for f in filas("trips.txt")}

    paradas_de = {}
    for f in filas("stop_times.txt"):
        paradas_de.setdefault(f["trip_id"], []).append(
            (int(f["stop_sequence"]), estacion_de[f["stop_id"]], _segundos(f["departure_time"]))
        )

    desfase_volcado = desfase_del_volcado(paradas_de)
    print(f"Desfase de stop_times: {desfase_volcado // 60} min")

    patrones = {}
    for viaje, paradas in paradas_de.items():
        paradas.sort()
        estaciones, horas = [], []
        desfase = desfase_volcado
        if paradas[0][2] + desfase < CORTE_MADRUGADA:
            desfase += 24 * 3600
        for _, estacion, hora in paradas:
            hora += desfase
            # Dos andenes seguidos de la misma estación son un solo punto.
            if estaciones and estaciones[-1] == estacion:
                continue
            estaciones.append(estacion)
            horas.append(hora)
        linea, servicio = viajes[viaje]
        patron = patrones.setdefault(
            (linea, tuple(estaciones)),
            {"linea": f"METRO-{linea}", "paradas": estaciones, "viajes": {}},
        )
        patron["viajes"].setdefault(servicio, []).append(horas)

    # ponytail: se supone que dentro de un patrón ningún tranvía adelanta a
    # otro (ordenar por la primera hora ordena todas). Es lo normal en una
    # vía; si un volcado lo rompe, RAPTOR daría llegadas algo peores, nunca
    # imposibles.
    for patron in patrones.values():
        for lista in patron["viajes"].values():
            lista.sort()

    dias = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    servicios = {
        f["service_id"]: {
            "dias": [i for i, d in enumerate(dias) if f[d] == "1"],
            "desde": f["start_date"],
            "hasta": f["end_date"],
        }
        for f in filas("calendar.txt")
    }
    excepciones = {}
    for f in filas("calendar_dates.txt"):
        clave = "anade" if f["exception_type"] == "1" else "quita"
        excepciones.setdefault(f["date"], {"anade": [], "quita": []})[clave].append(f["service_id"])

    with open(f"{carpeta}/feed_info.txt", encoding="utf-8-sig") as archivo:
        version = next(csv.DictReader(archivo))["feed_version"]

    return {
        "version": version,
        "servicios": servicios,
        "excepciones": excepciones,
        "patrones": list(patrones.values()),
    }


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
        datos_horario = horario(carpeta)

    sin_recorrido = [l["numero"] for l in datos["lineas"] if not l["sentidos"]]
    print(
        f"{len(datos['paradas'])} estaciones, {len(datos['lineas'])} líneas"
        + (f", SIN RECORRIDO: {', '.join(sin_recorrido)}" if sin_recorrido else "")
    )

    with open(SALIDA, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, separators=(",", ":"))

    viajes = sum(len(v) for p in datos_horario["patrones"] for v in p["viajes"].values())
    print(f"horario: {len(datos_horario['patrones'])} patrones, {viajes} viajes")
    with open(SALIDA_HORARIO, "w", encoding="utf-8") as archivo:
        json.dump(datos_horario, archivo, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()

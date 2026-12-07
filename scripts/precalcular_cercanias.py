"""
Precalcula Cercanías Madrid a partir del GTFS de Renfe. Dos usos:

    python -m scripts.precalcular_cercanias [--zip RUTA]
        Estaciones y líneas -> backend/data/precalculado/cercanias.json.
        Se versiona, como paradas.json y lineas.json, y se regenera a mano
        cuando cambie la red (estaciones nuevas, líneas renombradas).

    python -m scripts.precalcular_cercanias --horario SALIDA [--zip RUTA]
        Los viajes de hoy y de los dos días siguientes, con la hora de paso
        por cada estación. Lo ejecuta CADA MADRUGADA GitHub Actions
        (.github/workflows/horario-cercanias.yml) y lo publica en la rama
        `datos`, de donde lo lee el backend.

Sin --zip descarga el volcado de Renfe (15 MB, sin clave, licencia CC BY 4.0).

POR QUÉ EL HORARIO NO SE PUEDE VERSIONAR COMO LO DEMÁS (medido el 2026-12-05):
el GTFS de Renfe se regenera cada madrugada y trae 30 días, uno por
service_id (1038S es el 5-12-2026, 1039D el 6...). Cada día lleva sus obras
aplicadas, pero las de última hora entran con pocos días de antelación:
comparando el volcado archivado del 17-11 con el del 5-12, el corte de la C5
del día 5 no estaba (210 trenes pasando por tres estaciones cerradas) y los
laborables del 9 al 16 tenían ~450 de ~1.210 viajes distintos. Un horario de
hace dos semanas enseña trenes que no pasan.

POR QUÉ HORAS ABSOLUTAS (epoch) Y NO "17:42": el backend corre en Vercel y no
debe depender de tzdata para saber qué hora es en Madrid (mismo criterio que
la afluencia). La conversión se hace aquí, donde la zona horaria sí está, y
allí basta con comparar con time.time() y con las marcas del directo, que ya
vienen en epoch.
"""

import argparse
import csv
import datetime
import io
import json
import os
import zipfile
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

import requests

URL_GTFS = "https://ssl.renfe.com/ftransit/Fichero_CER_FOMENTO/fomento_transit.zip"

SALIDA_ESTATICA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "backend", "data", "precalculado", "cercanias.json",
)

# El volcado es de toda España. Los route_id del núcleo de Madrid empiezan
# por "10T" ("10T0001C1"), y sus viajes y service_id por "10".
PREFIJO_MADRID = "10T"

# Los ids de estación son los códigos de Adif, de 5 cifras ("10000" es
# Príncipe Pío). Sin prefijo chocarían con los ids numéricos de la EMT.
PREFIJO_ID = "cer_"

MADRID = ZoneInfo("Europe/Madrid")
DIAS_DE_HORARIO = 3

# Un sábado normal tiene ~1.050 viajes en Madrid y un laborable ~1.300. Por
# debajo de esto el volcado viene roto, y es mejor que la tarea falle y siga
# valiendo el horario de ayer que publicar uno medio vacío.
MINIMO_VIAJES_POR_DIA = 500

DECIMALES = 5


def _nombre(estacion):
    """
    "Madrid-Atocha Cercanías" -> "Atocha Cercanías".

    Renfe antepone "Madrid-" a las 9 estaciones de la capital. En un mapa de
    Madrid no dice nada y alarga fichas y destinos. Solo se quita el prefijo
    exacto: "Alcalá de Henares" o "Majadahonda" no lo llevan.
    """
    return estacion["stop_name"].removeprefix("Madrid-")


def _luminancia(hexadecimal):
    canales = [int(hexadecimal[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lineal = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * lineal[0] + 0.7152 * lineal[1] + 0.0722 * lineal[2]


def _contraste(a, b):
    claro, oscuro = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


TINTA = "1F2937"  # --texto de style.css


def _texto_sobre(fondo):
    """
    Blanco o tinta, el que mejor se lea sobre el color de la línea.

    Renfe pone texto blanco a TODAS sus líneas, incluidas la C5 amarilla
    (FECB00, 1,6:1), la C10 lima (BCCF00, 1,9:1) y la C1 celeste (75B6E0,
    2,2:1): ilegibles en el distintivo. El color de la línea no se toca, que
    es el que el viajero ve en los planos; solo el del número encima.
    """
    if not fondo:
        return None
    return max(("FFFFFF", TINTA), key=lambda texto: _contraste(fondo, texto))


def _abrir_zip(ruta):
    if ruta:
        return zipfile.ZipFile(ruta)
    # requests y no urllib: en esta máquina urllib no encuentra el almacén de
    # certificados (ver precalcular_nombres_metro.py).
    respuesta = requests.get(URL_GTFS, timeout=(10, 120))
    respuesta.raise_for_status()
    return zipfile.ZipFile(io.BytesIO(respuesta.content))


def _filas(zip_gtfs, nombre):
    """
    Filas de un CSV del volcado como listas, con los espacios quitados.

    Renfe rellena TODOS los campos con espacios hasta un ancho fijo, cabecera
    incluida ("stop_id,stop_name ..."), así que sin el strip ni siquiera se
    encuentran las columnas por su nombre.
    """
    with zip_gtfs.open(nombre) as crudo:
        lector = csv.reader(io.TextIOWrapper(crudo, encoding="utf-8-sig"))
        cabecera = [campo.strip() for campo in next(lector)]
        yield cabecera
        for fila in lector:
            yield [campo.strip() for campo in fila]


def _tabla(zip_gtfs, nombre):
    filas = _filas(zip_gtfs, nombre)
    cabecera = next(filas)
    for fila in filas:
        yield dict(zip(cabecera, fila))


def _segundos(hora):
    # Las horas del GTFS pueden pasar de 24 ("24:35:00" es de madrugada del
    # día siguiente pero del servicio de hoy), así que no sirve strptime.
    h, m, s = hora.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def _inicio_del_dia(fecha):
    """
    El "cero" de las horas del GTFS de ese día, en epoch.

    La especificación lo define como el mediodía menos 12 horas, no como la
    medianoche: solo cambia algo los dos días de cambio de hora, que es
    justo cuando un error aquí movería todos los trenes una hora.
    """
    mediodia = datetime.datetime(fecha.year, fecha.month, fecha.day, 12, tzinfo=MADRID)
    return int(mediodia.timestamp()) - 12 * 3600


def leer(zip_gtfs, dias=()):
    """
    Una sola pasada por stop_times.txt (1,8 M de filas, 270 MB sin comprimir)
    para todo lo que se necesita de Madrid.
    """
    servicios_por_dia = defaultdict(set)
    calendario = list(_tabla(zip_gtfs, "calendar.txt"))
    nombres_dia = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for dia in dias:
        texto = dia.strftime("%Y%m%d")
        for fila in calendario:
            if (
                fila["start_date"] <= texto <= fila["end_date"]
                and fila[nombres_dia[dia.weekday()]] == "1"
            ):
                servicios_por_dia[dia].add(fila["service_id"])

    rutas = {f["route_id"]: f for f in _tabla(zip_gtfs, "routes.txt") if f["route_id"].startswith(PREFIJO_MADRID)}

    viajes = {}  # trip_id -> (route_id, service_id)
    for fila in _tabla(zip_gtfs, "trips.txt"):
        if fila["route_id"] in rutas:
            viajes[fila["trip_id"]] = (fila["route_id"], fila["service_id"])

    pasos = defaultdict(list)  # trip_id -> [(orden, stop_id, segundos)]
    filas = _filas(zip_gtfs, "stop_times.txt")
    cabecera = next(filas)
    i_viaje, i_llegada, i_parada, i_orden = (
        cabecera.index(c) for c in ("trip_id", "arrival_time", "stop_id", "stop_sequence")
    )
    for fila in filas:
        if fila[i_viaje] in viajes:
            pasos[fila[i_viaje]].append((int(fila[i_orden]), fila[i_parada], _segundos(fila[i_llegada])))

    for lista in pasos.values():
        lista.sort()

    estaciones = {f["stop_id"]: f for f in _tabla(zip_gtfs, "stops.txt")}
    return rutas, viajes, pasos, estaciones, servicios_por_dia


def _orden_de_linea(par):
    """C1, C2... C4, C4a, C4b... C10, que es como las numera Renfe en sus planos."""
    nombre = par[0]
    cifras = "".join(c for c in nombre if c.isdigit())
    return (int(cifras or 0), nombre)


def estaticos(rutas, viajes, pasos, estaciones):
    """
    Estaciones y líneas con la misma forma que las de las otras redes (ver
    _lineas_desde_gtfs en gtfs_loader), para que el mapa, el buscador y la
    vista de línea no necesiten saber que Cercanías existe.
    """
    usadas = {parada for lista in pasos.values() for _, parada, _ in lista}
    paradas = [
        {
            "id": PREFIJO_ID + parada,
            "nombre": _nombre(estaciones[parada]),
            "lat": round(float(estaciones[parada]["stop_lat"]), DECIMALES),
            "lon": round(float(estaciones[parada]["stop_lon"]), DECIMALES),
            "fuente": "CERCANIAS",
        }
        for parada in sorted(usadas)
    ]

    # Una línea por nombre visible (C1, C4a...). Renfe da un route_id por
    # sentido y por variante: la C7 tiene seis. Cada route_id es un "sentido"
    # con su recorrido más repetido; dos route_id con el mismo recorrido
    # exacto se quedan en uno.
    secuencias = defaultdict(Counter)  # route_id -> Counter(tupla de paradas)
    for viaje, (ruta, _) in viajes.items():
        # len >= 2: el volcado trae viajes de UNA sola estación (62 de la C8b
        # en Cercedilla), que no son un recorrido.
        if len(pasos.get(viaje, ())) >= 2:
            secuencias[ruta][tuple(p for _, p, _ in pasos[viaje])] += 1

    por_nombre = defaultdict(list)
    for ruta_id, ruta in sorted(rutas.items()):
        por_nombre[ruta["route_short_name"]].append(ruta_id)

    lineas = []
    for nombre, ids in sorted(por_nombre.items(), key=_orden_de_linea):
        sentidos, vistos, cubiertas = [], set(), set()
        # Primero las variantes con más servicio: la que abre la vista de
        # línea es la que hace casi todo el recorrido, no un ramal.
        for ruta_id in sorted(ids, key=lambda r: -sum(secuencias[r].values())):
            if not secuencias[ruta_id]:
                continue
            recorrido = secuencias[ruta_id].most_common(1)[0][0]
            # Los dos primeros son ida y vuelta. Los demás (variantes y
            # ramales) solo entran si llevan alguna estación nueva: la C7
            # tenía seis botones "Hacia...", dos de ellos repetidos, y todas
            # sus estaciones ya están en los dos principales. Sí entran el
            # ramal de Santa María de la Alameda y la lanzadera de Las Rozas
            # de la C8a, porque sin ellos esas estaciones perdían su línea.
            if recorrido in vistos or (len(sentidos) >= 2 and set(recorrido) <= cubiertas):
                continue
            vistos.add(recorrido)
            cubiertas.update(recorrido)
            sentidos.append(
                {
                    # El route_id de Renfe hace de sentido: es lo único que los
                    # distingue, y lo que tiene la forma en shapes.txt.
                    "sentido": ruta_id,
                    "destino": _nombre(estaciones[recorrido[-1]]),
                    "paradas": [PREFIJO_ID + p for p in recorrido],
                }
            )

        principal = sentidos[0]["paradas"] if sentidos else []
        ruta = rutas[ids[0]]
        lineas.append(
            {
                "id": f"CERCANIAS-{nombre}",
                "numero": nombre,
                # El route_long_name de Renfe viene sin tildes y con guiones
                # sueltos ("Principe Pio -Aeropuerto-T4"); los extremos del
                # recorrido principal dan lo mismo y bien escrito.
                "nombre": (
                    f"{_nombre(estaciones[principal[0][len(PREFIJO_ID):]])} - "
                    f"{_nombre(estaciones[principal[-1][len(PREFIJO_ID):]])}"
                    if principal
                    else ruta["route_long_name"]
                ),
                "fuente": "CERCANIAS",
                "color": ruta["route_color"] or None,
                "colorTexto": _texto_sobre(ruta["route_color"]),
                "sentidos": sentidos,
            }
        )

    return {"paradas": paradas, "lineas": lineas}


def horario(rutas, viajes, pasos, servicios_por_dia):
    """
    {"viajes": {trip_id: {"l": "CERCANIAS-C3", "p": [[estación, epoch], ...]}}}

    El trip_id es el mismo que usa el directo de Renfe, y por eso se guarda
    tal cual: es la única forma de cruzar los dos.
    """
    salida, por_dia = {}, {}
    for dia, servicios in servicios_por_dia.items():
        cero = _inicio_del_dia(dia)
        n = 0
        for viaje, (ruta, servicio) in viajes.items():
            if servicio not in servicios or len(pasos.get(viaje, ())) < 2:
                continue
            salida[viaje] = {
                "l": f"CERCANIAS-{rutas[ruta]['route_short_name']}",
                "p": [[PREFIJO_ID + parada, cero + seg] for _, parada, seg in pasos[viaje]],
            }
            n += 1
        por_dia[dia.isoformat()] = n

    for dia, n in por_dia.items():
        if n < MINIMO_VIAJES_POR_DIA:
            raise SystemExit(
                f"Solo {n} viajes de Madrid el {dia} (mínimo {MINIMO_VIAJES_POR_DIA}). "
                f"El volcado parece incompleto: no se publica."
            )

    return {
        "generado": datetime.datetime.now(MADRID).isoformat(timespec="seconds"),
        "viajesPorDia": por_dia,
        # Hasta cuándo cubre. Si la tarea diaria deja de funcionar, el backend
        # lo sabe sin tener que calcular la fecha de Madrid y deja de enseñar
        # un horario que ya no vale, en vez de enseñar trenes de anteayer.
        "hasta": max(hora for v in salida.values() for _, hora in v["p"]),
        "viajes": salida,
    }


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    argumentos.add_argument("--zip", help="GTFS de Renfe ya descargado")
    argumentos.add_argument("--horario", help="escribe el horario de los próximos días aquí")
    args = argumentos.parse_args()

    hoy = datetime.datetime.now(MADRID).date()
    dias = [hoy + datetime.timedelta(days=i) for i in range(DIAS_DE_HORARIO)] if args.horario else []

    with _abrir_zip(args.zip) as zip_gtfs:
        rutas, viajes, pasos, estaciones, servicios = leer(zip_gtfs, dias)

    if args.horario:
        datos, ruta = horario(rutas, viajes, pasos, servicios), args.horario
        resumen = f"{len(datos['viajes'])} viajes {datos['viajesPorDia']}"
    else:
        datos, ruta = estaticos(rutas, viajes, pasos, estaciones), SALIDA_ESTATICA
        resumen = f"{len(datos['paradas'])} estaciones, {len(datos['lineas'])} líneas"

    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, separators=(",", ":"))
    print(f"{ruta}: {resumen}, {os.path.getsize(ruta) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()

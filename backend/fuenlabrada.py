"""
Los autobuses urbanos de Fuenlabrada (EMTF), con su directo.

El GTFS de urbanos del CRTM trae 35 municipios y no este: la EMTF es una
empresa municipal y publica lo suyo aparte, en la plataforma de Optibus, sin
clave. Dos cosas, las dos de aquí:

- El GTFS (0,9 MB, 0,4 s). Solo cubre unas dos semanas, así que el horario no
  se versiona: se baja en caliente y se guarda una hora. Paradas, líneas y
  trazados cambian poco y sí van en el repositorio
  (scripts/precalcular_fuenlabrada.py).
- El GTFS-RT, en protobuf: retraso en cada parada y posición. Medido el
  2026-12-17: 26 autobuses, 24 movidos entre 34 y 498 m en 60 s; el 93 % de
  las llegadas con retraso distinto de 0. Es directo de verdad.

El CRTM conoce estas líneas («9__4__058_») y sus paradas, pero en las que se
miraron el 2026-12-25 de madrugada no daba sus tiempos. Si algún día los da,
se descartan: estos son mejores.
"""

import csv
import datetime
import io
import struct
import time
import zipfile
from functools import lru_cache

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from backend.comun import (
    LINEAS_POR_ID,
    LINEAS_POR_PARADA,
    PARADAS_POR_ID,
    dia_de_madrid,
    medianoche_de_madrid,
)
from backend.http_acotado import leer_acotado
from backend.planificador import ordenar_viajes

URL = "https://api.control.optibus.co/opendata/v1"
EMPRESA = {"uid": "c-5cfcd2d1"}

# (conectar, leer). Responde en 0,2-0,5 s; /ruta espera a esto, así que corto.
TIMEOUT_SEGUNDOS = (3, 5)

SEGUNDOS_VALIDEZ_HORARIO = 3600
SEGUNDOS_VALIDEZ_DIRECTO = 15
# Si falla, lo que se tarda en volver a probar: sin esto, con la EMTF caída
# cada ruta esperaría el plazo entero.
SEGUNDOS_SIN_REINTENTAR = 60
# Un directo más viejo que esto no es directo.
MAXIMA_ANTIGUEDAD = 300
# Descomprimido ocupa 8 MB el 2026-12-25.
MAXIMO_DESCOMPRIMIDO = 60 * 1024 * 1024

# El código INE de Fuenlabrada, como en las demás urbanas (precalcular_urbanos).
SUFIJO = "__058_"

_sesion = requests.Session()
_sesion.mount("https://", HTTPAdapter(max_retries=Retry(total=1, connect=1, read=0, backoff_factor=0.2)))


def id_de_linea(route_id):
    return f"CRTM-9__{route_id}{SUFIJO}"


def id_de_parada(stop_id):
    """El código de la marquesina es el del CRTM: '7751' -> 'par_8_07751'."""
    return f"par_8_{stop_id.zfill(5)}"


def es_de_fuenlabrada(linea):
    return linea.endswith(SUFIJO)


def para_en(parada):
    return any(es_de_fuenlabrada(l) for l in LINEAS_POR_PARADA.get(parada, ()))


# --- DESCARGA ---

_cache = {}  # ruta -> (instante, datos)
_fallos = {}  # ruta -> instante


def _pedir(ruta, validez, leer):
    """Lo de `ruta` ya leído, de la caché si es reciente. RequestException si no hay."""
    ahora = time.time()
    guardado = _cache.get(ruta)
    if guardado and ahora - guardado[0] < validez:
        return guardado[1]
    if ahora - _fallos.get(ruta, 0) < SEGUNDOS_SIN_REINTENTAR:
        raise requests.RequestException("la EMTF acaba de fallar")
    try:
        respuesta = _sesion.get(f"{URL}/{ruta}", params=EMPRESA, timeout=TIMEOUT_SEGUNDOS, stream=True)
        respuesta.raise_for_status()
        datos = leer(leer_acotado(respuesta, sum(TIMEOUT_SEGUNDOS)))
    except requests.RequestException:
        _fallos[ruta] = ahora
        raise
    except (ValueError, KeyError, IndexError, TypeError, struct.error, zipfile.BadZipFile) as error:
        _fallos[ruta] = ahora
        raise requests.RequestException(f"respuesta inesperada de la EMTF al pedir {ruta}") from error
    _cache[ruta] = (ahora, datos)
    return datos


# --- HORARIO ---


def _segundos(hora):
    """'25:03:10' -> 90190."""
    h, m, s = hora.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def leer_gtfs(cuerpo):
    """
    {"dias": {"20261225": {servicios}}, "viajes": [{id, servicio, linea,
    sentido, destino, paradas, horas}]}. Las horas, en segundos del día de
    servicio. Sin las paradas ni las líneas que aún no conocemos: no se
    sabría dónde están.
    """
    with zipfile.ZipFile(io.BytesIO(cuerpo)) as archivo:
        if sum(i.file_size for i in archivo.infolist()) > MAXIMO_DESCOMPRIMIDO:
            raise ValueError("el GTFS ocupa demasiado")

        def filas(nombre):
            return csv.DictReader(io.StringIO(archivo.read(nombre).decode("utf-8-sig")))

        dias = {}
        for fila in filas("calendar_dates.txt"):
            if fila["exception_type"] == "1":
                dias.setdefault(fila["date"], set()).add(fila["service_id"])

        pasos = {}
        for fila in filas("stop_times.txt"):
            parada = id_de_parada(fila["stop_id"])
            if parada in PARADAS_POR_ID and fila["departure_time"]:
                pasos.setdefault(fila["trip_id"], []).append(
                    (int(fila["stop_sequence"]), parada, _segundos(fila["departure_time"]))
                )

        viajes = []
        for fila in filas("trips.txt"):
            suyos = sorted(pasos.get(fila["trip_id"], ()))
            if len(suyos) < 2 or id_de_linea(fila["route_id"]) not in LINEAS_POR_ID:
                continue
            viajes.append({
                "id": fila["trip_id"],
                "servicio": fila["service_id"],
                "linea": id_de_linea(fila["route_id"]),
                "sentido": int(fila["direction_id"] or 0),
                "destino": fila["trip_headsign"],
                "paradas": tuple(p for _, p, _ in suyos),
                "horas": [h for _, _, h in suyos],
            })
    if not viajes:
        raise ValueError("el GTFS no trae viajes")
    return {"dias": dias, "viajes": viajes}


def _id_de_viaje(dia, id_):
    # Con el día: el mismo viaje «Laborable» circula ayer y hoy.
    return f"{dia:%Y%m%d}|{id_}"


# Hoy y, en el planificador, mañana. Con la clave en el instante de descarga.
@lru_cache(maxsize=4)
def _patrones(dia, _descarga):
    gtfs = _cache["gtfs"][1]
    patrones = {}
    for dias_atras in (1, 0):
        # Los de ayer, por la nocturna (L5), que sale a las 24:01 y a las 28:55.
        de_servicio = dia - datetime.timedelta(days=dias_atras)
        base = medianoche_de_madrid(de_servicio)
        servicios = gtfs["dias"].get(f"{de_servicio:%Y%m%d}", set())
        for viaje in gtfs["viajes"]:
            if viaje["servicio"] not in servicios:
                continue
            patron = patrones.setdefault((viaje["linea"], viaje["destino"], viaje["sentido"], viaje["paradas"]), {
                "tipo": "horario",
                "linea": viaje["linea"],
                "destino": viaje["destino"],
                "sentido": viaje["sentido"],
                "paradas": list(viaje["paradas"]),
                # Qué columna del viaje entero es cada parada. Un corte quita
                # paradas del patrón y el retraso va por columnas.
                "columnas": list(range(len(viaje["paradas"]))),
                "viajes": [],
                "ids": [],
            })
            patron["viajes"].append([base + h for h in viaje["horas"]])
            patron["ids"].append(_id_de_viaje(de_servicio, viaje["id"]))
    for patron in patrones.values():
        ordenar_viajes(patron)
    return {f"{clave[0]}~f{n}": patron for n, (clave, patron) in enumerate(patrones.items())}


def patrones(dia):
    """Los patrones del planificador para `dia`. RequestException si no hay horario."""
    _pedir("gtfs", SEGUNDOS_VALIDEZ_HORARIO, leer_gtfs)
    return _patrones(dia, _cache["gtfs"][0])


def patrones_o_nada(dia):
    """Para /ruta: sin la EMTF se planifica igual, sin estas líneas."""
    try:
        return patrones(dia)
    except requests.RequestException:
        return {}


# --- DIRECTO ---


def leer_protobuf(cuerpo):
    """
    [(número de campo, valor)] de un mensaje: enteros, flotantes o bytes (que
    pueden ser texto u otro mensaje). Son veinte líneas y ahorra la
    dependencia de Google para leer tres mensajes.
    """
    campos, i = [], 0

    def entero():
        nonlocal i
        valor = desplazamiento = 0
        while True:
            byte = cuerpo[i]
            i += 1
            valor |= (byte & 127) << desplazamiento
            desplazamiento += 7
            if byte < 128:
                return valor
            if desplazamiento > 63:
                raise ValueError("entero demasiado largo")

    while i < len(cuerpo):
        clave = entero()
        tipo = clave & 7
        if tipo == 0:
            valor = entero()
            # Los negativos van en complemento a dos de 64 bits.
            valor = valor - (1 << 64) if valor >= 1 << 63 else valor
        elif tipo in (1, 5):
            largo, forma = (8, "<d") if tipo == 1 else (4, "<f")
            valor = struct.unpack(forma, cuerpo[i:i + largo])[0]
            i += largo
        elif tipo == 2:
            largo = entero()
            valor = cuerpo[i:i + largo]
            i += largo
            if len(valor) != largo:
                raise ValueError("mensaje cortado")
        else:
            raise ValueError(f"tipo {tipo} desconocido")
        campos.append((clave >> 3, valor))
    return campos


def _viaje_de(cuerpo):
    """TripDescriptor -> dict."""
    c = dict(leer_protobuf(cuerpo))
    return {
        "id": c.get(1, b"").decode(),
        "salida": c.get(2, b"").decode(),
        "fecha": c.get(3, b"").decode(),
        "cancelado": c.get(4) == 3,
        "ruta": c.get(5, b"").decode(),
        "sentido": c.get(6, 0),
    }


def leer_directo(cuerpo):
    """
    {"hora": epoch, "retrasos": [(viaje, [(parada, segundos)])],
    "posiciones": [(viaje, lat, lon)]} de un FeedMessage de GTFS-RT.
    Números de campo: https://gtfs.org/documentation/realtime/proto/
    """
    resultado = {"hora": 0, "retrasos": [], "posiciones": []}
    for numero, valor in leer_protobuf(cuerpo):
        if numero == 1:
            resultado["hora"] = dict(leer_protobuf(valor)).get(3, 0)
        if numero != 2:
            continue
        entidad = dict(leer_protobuf(valor))
        if 3 in entidad:
            campos = leer_protobuf(entidad[3])
            paradas = []
            for n, v in campos:
                if n != 2:
                    continue
                paso = dict(leer_protobuf(v))
                # La salida y, si no viene, la llegada.
                evento = dict(leer_protobuf(paso.get(3) or paso.get(2) or b""))
                if 4 in paso and 1 in evento:
                    paradas.append((id_de_parada(paso[4].decode()), evento[1]))
            resultado["retrasos"].append((_viaje_de(dict(campos)[1]), paradas))
        if 4 in entidad:
            vehiculo = dict(leer_protobuf(entidad[4]))
            if 1 in vehiculo and 2 in vehiculo:
                posicion = dict(leer_protobuf(vehiculo[2]))
                resultado["posiciones"].append((_viaje_de(vehiculo[1]), posicion[1], posicion[2]))
    return resultado


def _directo(ruta, ahora):
    datos = _pedir(f"gtfs-rt/{ruta}", SEGUNDOS_VALIDEZ_DIRECTO, leer_directo)
    if ahora - datos["hora"] > MAXIMA_ANTIGUEDAD:
        raise requests.RequestException("el directo de la EMTF está parado")
    return datos


def _buscador_de_viajes(patrones):
    """
    viaje del directo -> (id, patrón). Por su id y, si no está, por línea,
    sentido y hora de salida: la EMTF cambia los ids el mismo día («Navidad Ano
    nuevo_L5_T33_0200-NAN» pasa a ser «L5_1_02:00_NN_2026-12-24»), y el horario
    de hace una hora puede llevar los viejos.
    """
    por_id, por_salida = {}, {}
    for patron in patrones.values():
        for id_, viaje in zip(patron["ids"], patron["viajes"]):
            por_id[id_] = patron
            fecha = datetime.datetime.strptime(id_[:8], "%Y%m%d").date()
            salida = (id_[:8], patron["linea"], patron["sentido"], viaje[0] - medianoche_de_madrid(fecha))
            # Dos a la misma hora: no se sabe cuál es, así que ninguno.
            por_salida[salida] = None if salida in por_salida else (id_, patron)

    def buscar(viaje):
        id_ = f"{viaje['fecha']}|{viaje['id']}"
        if id_ in por_id:
            return id_, por_id[id_]
        try:
            salida = _segundos(viaje["salida"])
        except ValueError:
            return None
        return por_salida.get((viaje["fecha"], id_de_linea(viaje["ruta"]), viaje["sentido"], salida))

    return buscar


def _por_columnas(patron, pasos):
    """El retraso en cada columna del patrón. Donde no viene, vale el de la anterior."""
    columnas = [None] * len(patron["paradas"])
    desde = 0
    for parada, segundos in pasos:
        try:
            k = patron["paradas"].index(parada, desde)
        except ValueError:
            continue
        columnas[k] = segundos
        desde = k + 1
    actual = next(r for r in columnas if r is not None)
    for k, retraso in enumerate(columnas):
        actual = columnas[k] = actual if retraso is None else retraso
    return columnas


def retrasos(patrones, ahora=None):
    """
    {id de viaje: [retraso en cada columna], o None si está cancelado}. Vacío
    si el directo falla: queda el horario.
    """
    try:
        datos = _directo("trip-updates", ahora or time.time())
    except requests.RequestException:
        return {}
    buscar, resultado = _buscador_de_viajes(patrones), {}
    for viaje, pasos in datos["retrasos"]:
        encontrado = buscar(viaje)
        if not encontrado:
            continue
        id_, patron = encontrado
        if viaje["cancelado"]:
            resultado[id_] = None
        elif any(parada in patron["paradas"] for parada, _ in pasos):
            resultado[id_] = _por_columnas(patron, pasos)
    return resultado


def _posiciones(patrones, ahora):
    try:
        datos = _directo("vehicle-positions", ahora)
    except requests.RequestException:
        return {}
    buscar = _buscador_de_viajes(patrones)
    return {e[0]: (lat, lon) for viaje, lat, lon in datos["posiciones"] if (e := buscar(viaje))}


# --- LLEGADAS A UNA PARADA ---

# Como los huecos de la ML1 (endpoints/metro.py).
HORIZONTE = 3600
MAXIMO_POR_DESTINO = 3


def llegadas(parada, ahora):
    """
    (grupos como los de agrupar_llegadas(), autobuses para el mapa).

    En un grupo no se mezclan directo y horario: si hay alguno en vivo, solo
    esos; si no, los del horario marcados "programado".
    """
    todos = patrones(dia_de_madrid(ahora))
    en_vivo = retrasos(todos, ahora)
    grupos = {}
    for patron in todos.values():
        # En la última no se sube nadie. En las circulares la última es también
        # la primera, y ahí cuenta la salida.
        for i, p in enumerate(patron["paradas"][:-1]):
            if p != parada:
                continue
            for id_, viaje in zip(patron["ids"], patron["viajes"]):
                retraso = en_vivo.get(id_, 0)
                if retraso is None:
                    continue
                hora = viaje[i] + (retraso[i] if retraso else 0)
                if ahora <= hora <= ahora + HORIZONTE:
                    grupos.setdefault((patron["linea"], patron["destino"]), []).append((hora, id_, bool(retraso)))

    situados = _posiciones(todos, ahora) if any(vivo for g in grupos.values() for _, _, vivo in g) else {}
    resultado, autobuses = [], []
    for (linea, destino), pasos in grupos.items():
        vivos = sorted(p for p in pasos if p[2])
        elegidos = (vivos or sorted(pasos))[:MAXIMO_POR_DESTINO]
        numero = LINEAS_POR_ID[linea]["numero"]
        resultado.append({
            "codLine": linea.removeprefix("CRTM-"),
            "linea": numero,
            "destino": destino,
            "tiempos": [
                datetime.datetime.fromtimestamp(hora, datetime.timezone.utc).isoformat() for hora, _, _ in elegidos
            ],
            "programado": not vivos,
        })
        for hora, id_, _ in elegidos:
            if id_ in situados:
                lat, lon = situados[id_]
                autobuses.append({
                    "line": numero, "destination": destino, "estimateArrive": int(hora - ahora),
                    "lat": round(lat, 5), "lon": round(lon, 5),
                })
    return resultado, autobuses


if __name__ == "__main__":
    grupos, autobuses = llegadas("par_8_07751", int(time.time()))
    print(*grupos, *autobuses, sep="\n")

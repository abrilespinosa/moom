"""
bicimad_client.py

BiciMAD: el feed GBFS 2.3 público de la EMT, sin clave. Dos JSON con TODA la
red (679 estaciones el 7-12-2026): el catálogo (dónde está cada estación) y la
disponibilidad (cuántas bicis y anclajes libres hay). Licencia Creative
Commons No Comercial: si Moom llegara a tener uso comercial, esto tendría que
salir o negociarse con la EMT. Investigación completa en docs/bicimad.md.
"""

import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from backend.http_acotado import json_acotado

URL_CATALOGO = "https://madrid.publicbikesystem.net/customer/gbfs/v2/es/station_information"
URL_DISPONIBILIDAD = "https://madrid.publicbikesystem.net/customer/gbfs/v2/es/station_status"

_sesion = requests.Session()
# Mismo criterio que el CRTM y Renfe: se reintenta la conexión, que falla al
# instante, pero no la lectura; el frontend volverá a pedirlo de todas formas.
_sesion.mount(
    "https://",
    HTTPAdapter(max_retries=Retry(total=2, connect=2, read=0)),
)

# (conectar, leer). Toda llamada lo lleva: sin él, una conexión colgada
# retiene para siempre un hilo del pool de FastAPI.
TIMEOUT_SEGUNDOS = (5, 10)

# Las estaciones casi nunca cambian de sitio; la disponibilidad, sí. El feed
# declara una caché HTTP de 15 s, así que 30 s aquí no esconde nada que
# importe y evita bajar 290 KB por cada movimiento del mapa.
SEGUNDOS_VALIDEZ_CATALOGO = 3600
SEGUNDOS_VALIDEZ_DISPONIBILIDAD = 30

_cache = {}  # url -> (instante, datos)


def _pedir(url, validez):
    guardado = _cache.get(url)
    if guardado and time.time() - guardado[0] < validez:
        return guardado[1]

    respuesta = _sesion.get(url, timeout=TIMEOUT_SEGUNDOS, stream=True)
    respuesta.raise_for_status()
    datos = json_acotado(respuesta, sum(TIMEOUT_SEGUNDOS))
    _cache[url] = (time.time(), datos)
    return datos


def obtener_catalogo():
    return _pedir(URL_CATALOGO, SEGUNDOS_VALIDEZ_CATALOGO)


def obtener_disponibilidad():
    return _pedir(URL_DISPONIBILIDAD, SEGUNDOS_VALIDEZ_DISPONIBILIDAD)


if __name__ == "__main__":
    catalogo = obtener_catalogo()["data"]["stations"]
    estado = obtener_disponibilidad()["data"]["stations"]
    print(len(catalogo), "estaciones en el catálogo,", len(estado), "con disponibilidad")
    print(catalogo[0]["name"], estado[0]["num_bikes_available"], "bicis")

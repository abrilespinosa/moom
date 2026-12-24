"""
Lo que comparten las cachés en memoria de los clientes. Cada uno conserva su
diccionario y sus plazos; aquí solo está lo que hacían igual.
"""

import time

from backend.http_acotado import MAXIMO_BYTES, json_acotado

# Tope de entradas por caché. Las que guardan una por parada consultada no se
# podaban nunca. En Vercel apenas importa, porque las instancias se reciclan,
# pero un uvicorn de días sí las acumula, y hay unas 13.700 paradas.
#
# 500 sobra de largo para el uso real: una sesión mira unas pocas paradas, y
# aun con varias personas a la vez no se acerca. Se desaloja la entrada más
# ANTIGUA, no la menos usada: los diccionarios de Python conservan el orden de
# inserción, y reasignar una clave existente no la mueve al final. Es una poda
# tosca a propósito: lo que importa es que no crezca sin fin.
MAXIMO_ENTRADAS_CACHE = 500


def guardar_en_cache(cache, clave, valor):
    """Guarda una entrada sin dejar que el diccionario crezca sin límite."""
    if clave not in cache and len(cache) >= MAXIMO_ENTRADAS_CACHE:
        del cache[next(iter(cache))]

    cache[clave] = valor


def json_con_cache(sesion, cache, url, validez, timeout, maximo_bytes=MAXIMO_BYTES):
    """El JSON de `url`, guardado en `cache` durante `validez` segundos."""
    guardado = cache.get(url)
    if guardado and time.time() - guardado[0] < validez:
        return guardado[1]

    respuesta = sesion.get(url, timeout=timeout, stream=True)
    respuesta.raise_for_status()
    datos = json_acotado(respuesta, sum(timeout), maximo_bytes)
    cache[url] = (time.time(), datos)
    return datos

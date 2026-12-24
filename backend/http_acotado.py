"""
Leer el JSON de un proveedor con tope de tamaño y de tiempo.

Lo usan los seis clientes (EMT, CRTM, Renfe, BiciMAD, CartoCiudad y el
horario de Cercanías). Antes cada uno hacía respuesta.json(), que se lo baja
entero sin preguntar cuánto ocupa: una respuesta descomunal por un fallo del
proveedor se comía la memoria de la función (auditoría de seguridad,
hallazgo 14).

Y el plazo de lectura de requests no acota la descarga: cuenta el silencio
ENTRE trozos, así que un servidor que suelta un byte cada pocos segundos
podía alargarla sin fin. Aquí hay además un plazo total.

Hace falta pedir con stream=True; si no, requests ya se ha bajado todo antes
de llegar aquí.
"""

import json
import time

import requests

# Unas diez veces lo mayor medido el 2026-12-10 (catálogo de BiciMAD, 549 KB).
# El horario de Cercanías (1,5 MB ese día) pasa su propio tope.
MAXIMO_BYTES = 5 * 1024 * 1024

TROZO = 64 * 1024


def leer_acotado(respuesta, segundos, maximo_bytes=MAXIMO_BYTES):
    """Los bytes de la respuesta, o RequestException si pasa del tope.

    Los bytes se cuentan ya descomprimidos (iter_content deshace el gzip), que
    es lo que ocupa en memoria. RequestException porque main.py ya convierte
    esa familia en un 503.
    """
    limite = time.monotonic() + segundos
    trozos = []
    total = 0
    try:
        for trozo in respuesta.iter_content(TROZO):
            total += len(trozo)
            if total > maximo_bytes:
                raise requests.RequestException(
                    f"{respuesta.url.split('?')[0]}: más de {maximo_bytes} bytes"
                )
            if time.monotonic() > limite:
                raise requests.Timeout(
                    f"{respuesta.url.split('?')[0]}: más de {segundos} s descargando"
                )
            trozos.append(trozo)
    finally:
        respuesta.close()

    return b"".join(trozos)


def json_acotado(respuesta, segundos, maximo_bytes=MAXIMO_BYTES):
    """El JSON de la respuesta, con los topes de leer_acotado().

    Si no es JSON (una página de error servida con un 200) también lanza
    RequestException: el proveedor ha fallado igual que con un timeout. Un
    ValueError pelado se saltaba el 503 de main.py y tumbaba /ruta entera,
    que sin Cercanías puede seguir (auditoría del 2026-12-24).
    """
    cuerpo = leer_acotado(respuesta, segundos, maximo_bytes)
    # Como requests: con charset declarado se usa; sin él, json detecta UTF-8.
    try:
        return json.loads(cuerpo.decode(respuesta.encoding) if respuesta.encoding else cuerpo)
    except (ValueError, LookupError) as error:  # LookupError: un charset que no existe
        raise requests.RequestException(
            f"{respuesta.url.split('?')[0]}: no ha respondido con JSON", response=respuesta
        ) from error

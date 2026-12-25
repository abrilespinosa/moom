"""
Los avisos de la EMT que publica en GTFS-RT, sin clave.

No son los mismos que vienen con las llegadas (emt_client.incidencias_de()):
el 2026-12-25 este canal traía 9 y 7 no estaban allí, y allí había 31 que no
estaban aquí. Por eso se juntan. Está en la ficha de la EMT del Punto de Acceso
Nacional (nap.transportes.gob.es, conjunto 896).

Se devuelven con la forma de los otros, para que todo lo que ya los lee (el
panel, tus líneas, las paradas que quita el planificador) valga igual.
"""

import struct

import requests

from backend.comun import reloj_de_madrid
from backend.emt_client import BASE_URL
from backend.http_acotado import leer_acotado
from backend.protobuf import leer_protobuf

URL = f"{BASE_URL}/bus/servicealerts/proto"

# (conectar, leer). Más corto que el de las llegadas: /incidencias espera a los
# dos canales, y el planificador a /incidencias.
TIMEOUT_SEGUNDOS = (3, 7)


def _texto(cuerpo):
    """La primera traducción de un TranslatedString. Solo mandan una, en español."""
    return dict(leer_protobuf(dict(leer_protobuf(cuerpo))[1]))[1].decode()


def _fecha(epoch):
    return reloj_de_madrid(epoch).strftime("%d/%m/%Y %H:%M:%S") if epoch else ""


def leer_avisos(cuerpo):
    """
    Los avisos, uno por título y comienzo: el canal repite cada uno por línea
    (el 2026-12-25, 232 entradas para 9 avisos). Las líneas no se guardan
    porque el texto ya las nombra y de ahí las saca el frontend.
    """
    avisos = {}
    for numero, entidad in leer_protobuf(cuerpo):
        alerta = dict(leer_protobuf(entidad)).get(5) if numero == 2 else None
        if not alerta:
            continue
        campos = dict(leer_protobuf(alerta))
        periodo = dict(leer_protobuf(campos.get(1, b"")))
        aviso = {
            "title": _texto(campos[10]),
            "description": _texto(campos[11]) if 11 in campos else "",
            "rssFrom": _fecha(periodo.get(1)),
            "rssTo": _fecha(periodo.get(2)),
            "moreInfo": {"@url": _texto(campos[8]) if 8 in campos else None},
        }
        avisos[aviso["title"], aviso["rssFrom"]] = aviso
    return list(avisos.values())


def obtener_avisos():
    """RequestException si el canal falla o contesta algo que no se entiende."""
    respuesta = requests.get(URL, timeout=TIMEOUT_SEGUNDOS, stream=True)
    respuesta.raise_for_status()
    cuerpo = leer_acotado(respuesta, sum(TIMEOUT_SEGUNDOS))
    try:
        return leer_avisos(cuerpo)
    except (ValueError, KeyError, IndexError, TypeError, OverflowError, struct.error) as error:
        raise requests.RequestException("respuesta inesperada de la EMT al pedir sus avisos") from error

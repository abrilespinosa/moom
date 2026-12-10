"""
renfe_client.py

Cercanías Madrid: el directo de Renfe y el horario del día.

El directo son dos JSON públicos, sin clave, de TODA España (unos 130 KB cada
uno): las actualizaciones de viaje (retraso, cancelación, paradas suprimidas)
y las posiciones de los trenes. Licencia CC BY 4.0, de ahí la atribución en
las páginas de privacidad y condiciones.

Lo que se midió antes de usarlo (sábado 5-12-2026, 17:09-17:49, 80 muestras):

- De 53 trenes de Madrid que debían estar circulando, 51 traían dato.
- Publica también los puntuales, con delay 0: la ausencia de dato no se puede
  leer como "va en hora", y por eso el panel dice "sin confirmar".
- Cada viaje trae UN retraso, no uno por estación. Se aplica a todas las que
  le quedan, que es lo mismo que hace la app oficial.
- Acierta a ±2 min el 74% de las veces mirando 0-5 min antes y el 57% a
  5-15 min. Solo con el horario, el 28%: esa tarde el 40% de los trenes iba
  más de 5 min tarde.
- Las posiciones son GPS de verdad: los trenes parados están a menos de 61 m
  de su estación, y entre muestras de 30 s avanzan ~1 km. El feed llega con
  10 s de antigüedad típica, 20 como mucho.

El horario NO viene de aquí sino de la rama `datos` del propio repositorio,
donde lo deja cada madrugada GitHub Actions: ver la cabecera de
scripts/precalcular_cercanias.py para el porqué.
"""

import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from backend.http_acotado import MAXIMO_BYTES, json_acotado

URL_ACTUALIZACIONES = "https://gtfsrt.renfe.com/trip_updates.json"
URL_POSICIONES = "https://gtfsrt.renfe.com/vehicle_positions.json"
URL_AVISOS = "https://gtfsrt.renfe.com/alerts.json"
URL_HORARIO = "https://raw.githubusercontent.com/abrilespinosa/moom/datos/cercanias/horario.json"

_sesion = requests.Session()
# Mismo criterio que el CRTM (ver metro_client.py): se reintenta la conexión,
# que falla al instante y no cuesta nada, pero no la lectura, porque el
# frontend vuelve a preguntar en 20 s de todas formas.
_sesion.mount(
    "https://",
    HTTPAdapter(
        max_retries=Retry(
            total=2, connect=2, read=0, status=1, backoff_factor=0.3,
            status_forcelist=(502, 503, 504),
        )
    ),
)

# (conectar, leer). Toda llamada lo lleva: sin él, una conexión colgada
# retiene para siempre un hilo del pool de FastAPI.
TIMEOUT_SEGUNDOS = (5, 10)

# El feed tiene ~10 s de antigüedad cuando llega, así que guardarlo 15 s más
# no cambia lo que se ve y evita bajar 260 KB por cada estación abierta.
SEGUNDOS_VALIDEZ_DIRECTO = 15

# Los avisos son de toda España (68, 64 KB el 9-12-2026; 15 de Madrid) y el
# servidor los declara válidos 30 s. Un minuto aquí: un corte se anuncia con
# minutos de margen, no de segundos, y cada estación abierta los pide.
SEGUNDOS_VALIDEZ_AVISOS = 60

# El horario cambia una vez al día. Una hora en memoria basta para que una
# instancia que lleve viva desde ayer coja el nuevo por la mañana.
SEGUNDOS_VALIDEZ_HORARIO = 3600

_cache = {}  # url -> (instante, datos)


def _pedir(url, validez):
    guardado = _cache.get(url)
    if guardado and time.time() - guardado[0] < validez:
        return guardado[1]

    respuesta = _sesion.get(url, timeout=TIMEOUT_SEGUNDOS, stream=True)
    respuesta.raise_for_status()
    # El horario (1,5 MB el 2026-12-10) crece con los trenes del día: más
    # margen que el resto, que ronda los 150 KB.
    maximo = 20 * 1024 * 1024 if url == URL_HORARIO else MAXIMO_BYTES
    datos = json_acotado(respuesta, sum(TIMEOUT_SEGUNDOS), maximo)
    _cache[url] = (time.time(), datos)
    return datos


def obtener_actualizaciones():
    return _pedir(URL_ACTUALIZACIONES, SEGUNDOS_VALIDEZ_DIRECTO)


def obtener_posiciones():
    return _pedir(URL_POSICIONES, SEGUNDOS_VALIDEZ_DIRECTO)


def obtener_avisos():
    return _pedir(URL_AVISOS, SEGUNDOS_VALIDEZ_AVISOS)


def obtener_horario():
    return _pedir(URL_HORARIO, SEGUNDOS_VALIDEZ_HORARIO)


if __name__ == "__main__":
    actualizaciones = obtener_actualizaciones()
    madrid = [e for e in actualizaciones["entity"] if e["tripUpdate"]["trip"]["tripId"].startswith("10")]
    print(f"{len(madrid)} viajes de Madrid con dato en vivo; ejemplo:", madrid[:1])

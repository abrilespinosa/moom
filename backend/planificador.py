"""
Planificador multimodal: Metro, Metro Ligero y Cercanías.

Sustituirá a planificador_metro.py, que solo conoce Metro. Se construye por
partes; de momento, los pasillos entre redes.

PASILLOS. Cada red tiene sus propios ids de estación: Sol es una estación de
Metro (est_...) y otra de Cercanías (cer_18000), y para el planificador son
dos sitios que no se tocan. Un pasillo las une con el tiempo que se tarda
andando de una a otra. Se generan solos por distancia (toda pareja de redes
distintas a menos de RADIO_PASILLO) y se corrigen a mano en
backend/data/ajustes_metro/pasillos.csv. Dentro de una misma red no se crean:
los transbordos de Metro ya los da su grafo.
"""

import csv
import math
import os

# Hasta dónde se considera que dos estaciones de redes distintas están "en el
# mismo sitio". 300 m en línea recta son unos 5 min andando con el rodeo:
# más allá ya no es un transbordo sino un paseo que el viajero tiene que
# decidir, y uniría estaciones que en la calle no se ven una desde la otra.
RADIO_PASILLO = 300

# Los mismos que usa el frontend para «Cerca de ti» (app.js): el rodeo por
# las manzanas y el paso por ciudad. Si se tocan allí, tocarlos aquí.
RODEO_CALLEJERO = 1.25
VELOCIDAD_ANDANDO = 4500 / 3600  # metros por segundo

# Lo que cuesta cambiar de red aunque las dos estaciones compartan edificio:
# bajar del andén, pasar un torniquete y subir a otro andén. Es el mismo
# valor que planificador_metro usa para cambiar de andén dentro de Metro. El
# paseo por la calle va ENCIMA: con un máximo en vez de una suma, los 32
# pasillos salían a 240 s, el de 3 m igual que el de 228 m.
CAMBIO_DE_RED = 240

METROS_POR_GRADO = 111_195

ARCHIVO_AJUSTES = os.path.join(
    os.path.dirname(__file__), "data", "ajustes_metro", "pasillos.csv"
)


def red_de(estacion):
    """'cercanias', 'ligero' o 'metro'. None si no entra en el planificador."""
    if estacion["fuente"] == "CERCANIAS":
        return "cercanias"
    if estacion["fuente"] == "METRO":
        return "ligero" if estacion.get("ligero") else "metro"
    return None


def distancia_metros(a, b):
    """
    En línea recta. Aproximación plana: en lo que mide Madrid, el error
    frente a la fórmula del semiverseno es de centímetros.
    """
    dlat = (a["lat"] - b["lat"]) * METROS_POR_GRADO
    dlon = (a["lon"] - b["lon"]) * METROS_POR_GRADO * math.cos(math.radians(a["lat"]))
    return math.hypot(dlat, dlon)


def segundos_andando(metros):
    return CAMBIO_DE_RED + round(metros * RODEO_CALLEJERO / VELOCIDAD_ANDANDO)


def leer_ajustes(ruta=ARCHIVO_AJUSTES):
    """
    {(a, b): segundos o None}. None quita el pasillo. La pareja vale en los
    dos sentidos. Líneas vacías y comentarios (#) se ignoran.
    """
    ajustes = {}
    with open(ruta, encoding="utf-8") as archivo:
        filas = (linea for linea in archivo if linea.strip() and not linea.startswith("#"))
        for fila in csv.DictReader(filas):
            segundos = fila["segundos"].strip()
            ajustes[frozenset((fila["a"].strip(), fila["b"].strip()))] = (
                None if segundos == "-" else int(segundos)
            )
    return ajustes


def pasillos(estaciones, ajustes):
    """
    {estación: [(otra estación, segundos), ...]}, simétrico.

    estaciones: las de /paradas (con id, lat, lon, fuente y ligero).
    ajustes: lo que devuelve leer_ajustes(). Un ajuste con segundos crea el
      pasillo aunque las estaciones estén lejos, o cambia su tiempo; uno con
      None lo quita.
    """
    candidatas = [e for e in estaciones if red_de(e)]
    parejas = {}

    # ponytail: todas contra todas, ~80.000 parejas para ~400 estaciones, unos
    # milisegundos al arrancar. Si entran los autobuses (13.000 paradas),
    # cambiar por una rejilla de celdas como la de /paradas/cerca.
    for i, a in enumerate(candidatas):
        for b in candidatas[i + 1:]:
            if red_de(a) == red_de(b):
                continue
            metros = distancia_metros(a, b)
            if metros <= RADIO_PASILLO:
                parejas[frozenset((a["id"], b["id"]))] = segundos_andando(metros)

    for pareja, segundos in ajustes.items():
        if segundos is None:
            parejas.pop(pareja, None)
        else:
            parejas[pareja] = segundos

    resultado = {}
    for pareja, segundos in parejas.items():
        a, b = tuple(pareja)
        resultado.setdefault(a, []).append((b, segundos))
        resultado.setdefault(b, []).append((a, segundos))
    return resultado

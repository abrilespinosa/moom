"""
Planificador multimodal: Metro, Metro Ligero y Cercanías.

Sustituirá a planificador_metro.py, que solo conoce Metro. Se construye por
partes: de momento, los pasillos entre redes y el algoritmo (RAPTOR), que
aún no se alimenta con los datos reales.

PASILLOS. Cada red tiene sus propios ids de estación: Sol es una estación de
Metro (est_90_58) y otra de Cercanías (cer_18101), y para el planificador son
dos sitios que no se tocan. Un pasillo las une con el tiempo que se tarda
andando de una a otra. Se generan solos por distancia (toda pareja de redes
distintas a menos de RADIO_PASILLO) y se corrigen a mano en
backend/data/ajustes_metro/pasillos.csv. Dentro de una misma red no se crean:
cambiar de línea en la misma estación lo cubre CAMBIO_DE_ANDEN.

RAPTOR (Delling, Pajor y Werneck, Microsoft Research, 2012). Va por RONDAS:
la ronda k encuentra la llegada más temprana a cada estación usando como
mucho k trenes. La ronda 1 son los viajes directos desde el origen; la 2,
los que añaden un transbordo a lo que dejó la 1; y así. Al final de cada
ronda se apunta la llegada al destino, y solo se guarda si mejora la de las
rondas anteriores: así sale el frente de Pareto (más transbordos solo si se
llega antes).

En cada ronda se recorren solo los PATRONES (una línea con una secuencia
fija de estaciones) que pasan por alguna estación que mejoró en la anterior,
y cada patrón de una pasada, de principio a fin. Hay dos clases:

- "horario" (Metro Ligero, Cercanías): una lista de viajes con la hora de
  cada parada. Se sube al primero que salga después de estar listo.
- "frecuencia" (Metro): no hay horas, solo cada cuánto pasa un tren y lo que
  tarda entre estaciones. Se supone que acabas de perderlo y se espera el
  intervalo entero, para que un transbordo a un tren con hora exacta no se
  pierda por haber sido optimistas. Las llegadas que dependen de esto son
  aproximadas.

Todas las horas son segundos desde la medianoche del día de servicio
(25:30 = 91800, como en GTFS).
"""

import bisect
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


# Cambiar de línea en la misma estación: bajar de un andén y llegar a otro. El
# mismo valor que planificador_metro.py usa por defecto. Los pasillos entre
# redes ya lo llevan incluido (CAMBIO_DE_RED).
CAMBIO_DE_ANDEN = 240

# Más trenes que esto en un solo trayecto no los acepta nadie; y con un tope
# la búsqueda termina aunque la red tuviera ciclos raros.
MAXIMO_TRENES = 5

INFINITO = float("inf")


def _llegada_por_patron(patron, i, salida_de_referencia, viaje):
    """Hora a la que el patrón llega a su parada i, según cómo se subió."""
    if patron["tipo"] == "frecuencia":
        return salida_de_referencia + patron["acumulado"][i]
    return viaje[i]


def _primera_subida(patron, i, listo):
    """
    Cómo subir al patrón en su parada i estando listo a la hora `listo`.
    Devuelve (referencia, viaje) o None si ya no pasa ninguno.

    En "frecuencia", la referencia es la hora a la que el tren habría salido
    de la cabecera: así la llegada a cualquier parada es referencia +
    acumulado, sin rehacer la cuenta en cada una.
    """
    if patron["tipo"] == "frecuencia":
        return listo + patron["intervalo"] - patron["acumulado"][i], None
    viajes = patron["viajes"]
    j = bisect.bisect_left(viajes, listo, key=lambda viaje: viaje[i])
    return (None, viajes[j]) if j < len(viajes) else None


def raptor(patrones, pasillos, origenes, destinos, maximo_trenes=MAXIMO_TRENES):
    """
    Las mejores rutas entre origen y destino, una por número de trenes,
    solo si cada una llega antes que todas las que usan menos.

    patrones: {id: {"paradas": [...], "tipo": "horario", "viajes": [[hora
      por parada], ...] ordenados} o {..., "tipo": "frecuencia",
      "intervalo": s, "acumulado": [segundos desde la cabecera por parada]}}
    pasillos: {estación: [(otra, segundos), ...]}
    origenes: {estación: hora a la que se está listo allí}. Varias a la vez
      sirve para "desde donde estoy", con el paseo hasta cada una ya sumado.
    destinos: {estación: segundos que faltan desde allí hasta el final}.

    Devuelve una lista de {"llegada", "trenes", "pasos"}, de menos trenes a
    más. Cada paso es {"tipo": "tren", "patron", "desde", "hasta", "salida",
    "llegada"} o {"tipo": "pasillo", "desde", "hasta", "segundos"}.
    """
    por_parada = {}
    for id_, patron in patrones.items():
        for i, parada in enumerate(patron["paradas"]):
            por_parada.setdefault(parada, []).append((id_, i))

    # Por ronda: llegada a cada estación, hora en que se está listo para
    # subir a otro tren (llegada + CAMBIO_DE_ANDEN si se llegó en tren), y de
    # dónde se vino, para reconstruir la ruta al final.
    llegada = [dict(origenes)]
    listo = [dict(origenes)]
    de_donde = [{p: None for p in origenes}]
    mejor = dict(origenes)  # la mejor llegada en cualquier ronda

    marcadas = set(origenes)
    for parada in list(origenes):
        for otra, segundos in pasillos.get(parada, []):
            hora = origenes[parada] + segundos
            if hora < mejor.get(otra, INFINITO):
                mejor[otra] = llegada[0][otra] = listo[0][otra] = hora
                de_donde[0][otra] = ("pasillo", parada, segundos)
                marcadas.add(otra)

    rutas = []
    mejor_al_destino = INFINITO

    for k in range(1, maximo_trenes + 1):
        llegada.append({})
        listo.append({})
        de_donde.append({})

        # Cada patrón se recorre desde la primera de sus paradas marcadas.
        desde = {}
        for parada in marcadas:
            for id_, i in por_parada.get(parada, []):
                if i < desde.get(id_, INFINITO):
                    desde[id_] = i
        marcadas = set()

        for id_, inicio in desde.items():
            patron = patrones[id_]
            paradas = patron["paradas"]
            subida = None  # (referencia, viaje, índice y hora de subida)

            for i in range(inicio, len(paradas)):
                parada = paradas[i]

                if subida:
                    hora = _llegada_por_patron(patron, i, subida[0], subida[1])
                    # No sirve si ya se llega antes por otro lado, ni si es
                    # más tarde que lo que ya se tiene para el destino.
                    if hora < min(mejor.get(parada, INFINITO), mejor_al_destino):
                        mejor[parada] = llegada[k][parada] = hora
                        listo[k][parada] = hora + CAMBIO_DE_ANDEN
                        de_donde[k][parada] = ("tren", id_, subida[2], i, subida[3], hora)
                        marcadas.add(parada)

                # ¿Se puede coger aquí un tren anterior al que llevamos?
                preparado = listo[k - 1].get(parada)
                if preparado is None:
                    continue
                nueva = _primera_subida(patron, i, preparado)
                if nueva is None:
                    continue
                referencia, viaje = nueva
                sale = _llegada_por_patron(patron, i, referencia, viaje)
                if subida is None or sale < _llegada_por_patron(patron, i, subida[0], subida[1]):
                    subida = (referencia, viaje, i, sale)

        # Pasillos desde lo que se alcanzó en tren en esta ronda. Llevan ya
        # el cambio de red, así que se está listo nada más llegar.
        for parada in list(marcadas):
            for otra, segundos in pasillos.get(parada, []):
                hora = llegada[k][parada] + segundos
                if hora < min(mejor.get(otra, INFINITO), mejor_al_destino):
                    mejor[otra] = llegada[k][otra] = listo[k][otra] = hora
                    de_donde[k][otra] = ("pasillo", parada, segundos)
                    marcadas.add(otra)

        final = min(
            ((llegada[k][d] + extra, d) for d, extra in destinos.items() if d in llegada[k]),
            default=None,
        )
        if final and final[0] < mejor_al_destino:
            mejor_al_destino = final[0]
            rutas.append({"llegada": final[0], "trenes": k, "pasos": _reconstruir(de_donde, patrones, k, final[1])})

        if not marcadas:
            break

    return rutas


def _reconstruir(de_donde, patrones, k, parada):
    """Recorre los "de dónde" hacia atrás, de la ronda k a la 0."""
    pasos = []
    while True:
        origen = de_donde[k].get(parada)
        if origen is None:
            return pasos[::-1]
        if origen[0] == "pasillo":
            _, desde, segundos = origen
            pasos.append({"tipo": "pasillo", "desde": desde, "hasta": parada, "segundos": segundos})
            parada = desde
        else:
            _, id_, i_subida, i_bajada, salida, hora = origen
            desde = patrones[id_]["paradas"][i_subida]
            pasos.append({"tipo": "tren", "patron": id_, "desde": desde, "hasta": parada, "salida": salida, "llegada": hora})
            parada = desde
            k -= 1

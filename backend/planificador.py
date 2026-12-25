"""
Planificador multimodal: Metro, Metro Ligero, Cercanías, autobuses y BiciMAD.

Tiene tres partes: los pasillos entre redes, el algoritmo (RAPTOR) y los
adaptadores que convierten los datos de cada red en patrones. Lo sirve
backend/endpoints/ruta.py. Explicación completa, para leer sin código:
docs/planificador.md.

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

- "horario" (Metro Ligero, Cercanías, interurbanos): una lista de viajes con la hora de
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
import json
import math
import os
from functools import lru_cache

from backend.gtfs_loader import DIRECTORIO_PRECALCULADO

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

# En tren, dos estaciones de la misma red no se unen con un pasillo: el
# transbordo se hace dentro de la estación, que ya es un solo punto. En
# autobús, cada acera es una parada distinta y cambiar de línea es cruzar la
# calle: ahí sí hacen falta pasillos dentro de la misma red.
# BiciMAD también: entre dos de sus estaciones no se anda, se va en bici.
REDES_CON_ESTACIONES = {"metro", "ligero", "cercanias", "bicimad"}

ARCHIVO_AJUSTES = os.path.join(
    os.path.dirname(__file__), "data", "ajustes_metro", "pasillos.csv"
)


def red_de(estacion):
    """'cercanias', 'ligero', 'metro', 'emt', 'crtm' o 'bicimad'. None si no entra en el planificador."""
    if estacion["fuente"] == "CERCANIAS":
        return "cercanias"
    if estacion["fuente"] == "EMT":
        return "emt"
    if estacion["fuente"] == "CRTM":
        return "crtm"
    if estacion["fuente"] == "BICIMAD":
        return "bicimad"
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
    for pareja, fila in _filas_de_ajustes(ruta):
        segundos = (fila["segundos"] or "").strip()
        if segundos:  # vacío: la fila solo dice por dónde se va
            ajustes[pareja] = None if segundos == "-" else int(segundos)
    return ajustes


def leer_por_la_calle(ruta=ARCHIVO_AJUSTES):
    """
    {(a, b): True si hay que salir a la calle, False si se va por dentro}.
    Las parejas que no estén aquí no se saben, y la interfaz no afirma nada:
    decir «por dentro» donde no hay pasillo deja a alguien buscándolo.
    """
    return {
        pareja: fila["por"].strip() == "calle"
        for pareja, fila in _filas_de_ajustes(ruta)
        if (fila.get("por") or "").strip() in ("calle", "dentro")
    }


def leer_horarios(ruta=ARCHIVO_AJUSTES):
    """
    {(a, b): (abre, cierra)} en segundos desde la medianoche, de la columna
    horario. Solo los pasillos que cierran (el intercambiador de autobuses
    cierra de 0:00 a 6:00); los demás, siempre abiertos.
    """
    def segundos(hora):
        h, m = hora.split(":")
        return int(h) * 3600 + int(m) * 60

    horarios = {}
    for pareja, fila in _filas_de_ajustes(ruta):
        horario = (fila.get("horario") or "").strip()
        if horario:
            abre, cierra = horario.split("-")
            horarios[pareja] = (segundos(abre), segundos(cierra))
    return horarios


def pasillo_abierto(horario, segundos_del_dia):
    """
    (abre, cierra) en segundos desde la medianoche; un cierre pasada la
    medianoche se escribe como más de 24 h, así que la 0:10 se mira también
    como 24:10.
    """
    abre, cierra = horario
    return any(abre <= s < cierra for s in (segundos_del_dia, segundos_del_dia + 24 * 3600))


def _filas_de_ajustes(ruta):
    with open(ruta, encoding="utf-8") as archivo:
        filas = (linea for linea in archivo if linea.strip() and not linea.startswith("#"))
        for fila in csv.DictReader(filas):
            yield frozenset((fila["a"].strip(), fila["b"].strip())), fila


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

    # Rejilla de celdas de RADIO_PASILLO de lado: cada estación solo se compara
    # con las de su celda y las 8 de alrededor, en vez de todas contra todas
    # (~80.000 parejas hoy; con las 13.000 paradas de autobús serían 85
    # millones). El ancho en longitud se calcula con la latitud más al norte,
    # donde un grado mide menos: así ninguna celda baja de 300 m y no se
    # escapa ninguna pareja cercana.
    if not candidatas:
        return {}
    alto = RADIO_PASILLO / METROS_POR_GRADO
    ancho = alto / math.cos(math.radians(max(abs(e["lat"]) for e in candidatas)))
    celdas = {}
    for e in candidatas:
        celdas.setdefault((math.floor(e["lat"] / alto), math.floor(e["lon"] / ancho)), []).append(e)

    for (fila, columna), suyas in celdas.items():
        vecinas = [
            b
            for df in (-1, 0, 1)
            for dc in (-1, 0, 1)
            for b in celdas.get((fila + df, columna + dc), ())
        ]
        for a in suyas:
            for b in vecinas:
                if a["id"] >= b["id"] or red_de(a) == red_de(b) in REDES_CON_ESTACIONES:
                    continue  # cada pareja una vez; en tren, solo entre redes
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


def _desde_cabecera(patron, i, salida):
    """
    Segundos de la cabecera a la parada i de un "frecuencia" que salió de la
    cabecera a la hora `salida`. Con "factores" (la EMT), el acumulado se
    escala por la hora de salida: a las 8:00 se tarda más que a las 23:00.
    Una hora sin salidas toma el factor más alto del día: tirar alto.
    """
    factores = patron.get("factores")
    if not factores:
        return patron["acumulado"][i]
    hora = int((salida - patron["base"]) // 3600)
    factor = factores[hora] if 0 <= hora < len(factores) and factores[hora] else max(f for f in factores if f)
    return round(patron["acumulado"][i] * factor)


def _llegada_por_patron(patron, i, salida_de_referencia, viaje):
    """Hora a la que el patrón llega a su parada i, según cómo se subió."""
    if patron["tipo"] == "frecuencia":
        return salida_de_referencia + _desde_cabecera(patron, i, salida_de_referencia)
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
        # Fuera de horario (Metro cierra de 1:30 a 6:00) se espera a que
        # abra. Las ventanas son las horas en que sale algún tren DE LA
        # CABECERA; a la parada i llega acumulado[i] después. Sin correrlas,
        # a las 5:00 el primer autobús parecía pasar a 30 min de la cabecera
        # a la vez que salía de ella. Sin ventanas, abierto siempre (la red
        # de juguete).
        # ponytail: la hora del factor se calcula con el acumulado sin escalar;
        # solo cambia algo si la salida cae justo en el cambio de hora.
        desfase = _desde_cabecera(patron, i, listo - patron["acumulado"][i])
        for abre, cierra in patron.get("abierto", [(-INFINITO, INFINITO)]):
            salida = max(listo, abre + desfase) + patron["intervalo"]
            if salida - desfase <= cierra:
                return salida - desfase, None
        return None
    viajes = patron["viajes"]
    if patron.get("adelantan"):
        viaje = min((v for v in viajes if v[i] >= listo), key=lambda v: v[i], default=None)
        return viaje and (None, viaje)
    j = bisect.bisect_left(viajes, listo, key=lambda viaje: viaje[i])
    return (None, viajes[j]) if j < len(viajes) else None


def raptor(patrones, pasillos, origenes, destinos, maximo_trenes=MAXIMO_TRENES, cerrado=None, bici=None):
    """
    Las mejores rutas entre origen y destino, una por número de trenes,
    solo si cada una llega antes que todas las que usan menos.

    patrones: {id: {"paradas": [...], "tipo": "horario", "viajes": [[hora
      por parada], ...] ordenados} o {..., "tipo": "frecuencia",
      "intervalo": s, "acumulado": [segundos desde la cabecera por parada]}}
    pasillos: {estación: [(otra, segundos), ...]}
    cerrado: (a, b, hora) -> True si el pasillo de a a b no se puede usar
      empezando a esa hora (un intercambiador cerrado de madrugada). None:
      todos abiertos siempre.
    bici: {estación: [(otra, segundos), ...]}, trayectos en BiciMAD. Cuentan
      como un vehículo más, sin espera. No van como patrones porque son
      ~76.000 y RAPTOR los recorría todos en cada ronda: 0,15 s → 1,4–2,8 s
      por consulta (medido el 2026-12-09). Así solo se miran los que salen
      de una estación alcanzada. Su paso lleva patron «BICIMAD~a>b»: el
      patrón lo crea quien llama, solo para los que se usan.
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
            if cerrado and cerrado(parada, otra, origenes[parada]):
                continue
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
        anteriores = marcadas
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

        # La bici, desde lo alcanzado en la ronda anterior.
        for parada in anteriores if bici else ():
            for otra, segundos in bici.get(parada, ()):
                sale = listo[k - 1][parada]
                hora = sale + segundos
                if hora < min(mejor.get(otra, INFINITO), mejor_al_destino):
                    mejor[otra] = llegada[k][otra] = hora
                    listo[k][otra] = hora + CAMBIO_DE_ANDEN
                    de_donde[k][otra] = ("bici", parada, f"{PREFIJO_PATRON_BICI}{parada}>{otra}", sale, hora)
                    marcadas.add(otra)

        # Pasillos desde lo que se alcanzó en tren en esta ronda. Llevan ya
        # el cambio de red, así que se está listo nada más llegar.
        for parada in list(marcadas):
            for otra, segundos in pasillos.get(parada, []):
                if cerrado and cerrado(parada, otra, llegada[k][parada]):
                    continue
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
        if origen[0] == "bici":
            _, desde, id_, salida, hora = origen
            pasos.append({"tipo": "tren", "patron": id_, "desde": desde, "hasta": parada, "salida": salida, "llegada": hora})
            parada = desde
            k -= 1
        elif origen[0] == "pasillo":
            _, desde, segundos = origen
            pasos.append({"tipo": "pasillo", "desde": desde, "hasta": parada, "segundos": segundos})
            parada = desde
        else:
            _, id_, i_subida, i_bajada, salida, hora = origen
            desde = patrones[id_]["paradas"][i_subida]
            pasos.append({"tipo": "tren", "patron": id_, "desde": desde, "hasta": parada, "salida": salida, "llegada": hora})
            parada = desde
            k -= 1


# ---------------------------------------------------------------------------
# De los datos de cada red a patrones
#
# Todas las horas pasan a epoch (segundos desde 1970, como el horario de
# Cercanías): así las tres redes comparten reloj y no hay que saber cuándo
# empieza el día en Madrid, que el backend no sabe calcular (sin tzdata en
# Vercel). El navegador manda la fecha de Madrid y cuántos segundos han
# pasado desde su medianoche, y de ahí sale la medianoche en epoch.
# ---------------------------------------------------------------------------

UN_DIA = 24 * 3600

# Metro abre a las 6:00 y cierra a la 1:30 todos los días (frequencies.txt
# del GTFS: la primera franja empieza a las 6:05 y la última acaba a las
# 2:00 con el último tren de cabecera hacia la 1:30).
# ponytail: una sola ventana y un solo intervalo por línea (la media de 8:00
# a 20:00 en laborable). De noche y en festivo pasan menos trenes y la espera
# real es mayor; frequencies.txt tiene las franjas si hace falta afinarlo.
METRO_ABRE = 6 * 3600
METRO_CIERRA = 25 * 3600 + 30 * 60


def _ventanas_metro(medianoche):
    """La de anoche (por si se consulta de madrugada) y la de hoy."""
    return [
        (medianoche - UN_DIA + METRO_ABRE, medianoche - UN_DIA + METRO_CIERRA),
        (medianoche + METRO_ABRE, medianoche + METRO_CIERRA),
    ]


def _recorridos_de_servicio(tramos):
    """
    Las dos secuencias de estaciones (ida y vuelta) de un servicio del grafo
    de Metro, que solo guarda tramos sueltos. Comprobado el 2026-12-08: todos
    son líneas rectas (dos extremos) salvo la 6 y la 12, circulares.

    En las circulares la secuencia da DOS vueltas: un patrón no se puede
    recorrer más allá de su última parada, y así se puede subir en
    cualquier estación y viajar hasta una vuelta entera.
    """
    vecinos = {}
    for a, b, _ in tramos:
        vecinos.setdefault(a, set()).add(b)

    extremos = sorted(e for e, v in vecinos.items() if len(v) == 1)
    circular = not extremos
    inicio = extremos[0] if extremos else min(vecinos)

    secuencia = [inicio]
    anterior = None
    while True:
        siguientes = sorted(vecinos[secuencia[-1]] - {anterior})
        if not siguientes:
            break
        siguiente = siguientes[0]
        if circular and siguiente == inicio:
            break
        anterior = secuencia[-1]
        secuencia.append(siguiente)

    if circular:
        ida = secuencia * 2 + [inicio]
        vuelta = ([inicio] + secuencia[:0:-1]) * 2 + [inicio]
        return [ida, vuelta]
    return [secuencia, secuencia[::-1]]


def patrones_metro(grafo, medianoche):
    segundos = {}
    for id_, servicio in grafo["servicios"].items():
        for a, b, s in servicio["tramos"]:
            segundos[(id_, a, b)] = s

    patrones = {}
    for id_, servicio in grafo["servicios"].items():
        for n, paradas in enumerate(_recorridos_de_servicio(servicio["tramos"])):
            acumulado = [0]
            for a, b in zip(paradas, paradas[1:]):
                acumulado.append(acumulado[-1] + segundos[(id_, a, b)])
            patrones[f"{id_}>{n}"] = {
                "tipo": "frecuencia",
                "linea": f"METRO-{servicio['linea']}",
                "paradas": paradas,
                "intervalo": servicio["intervalo"],
                "acumulado": acumulado,
                "abierto": _ventanas_metro(medianoche),
                "estimada": servicio.get("estimada", False),
            }
    return patrones


def _factores_juntos(servicios):
    """Por hora, el factor más alto de los servicios del día (tirar alto). None si ninguno trae."""
    listas = [s["factores"] for s in servicios if s.get("factores")]
    if not listas:
        return None
    return [
        max((lista[h] for lista in listas if h < len(lista) and lista[h]), default=None)
        for h in range(max(map(len, listas)))
    ]


def patrones_emt(datos, fecha, medianoche):
    """
    Los autobuses de la EMT, por frecuencia como Metro (decisión de Abril,
    2026-12-09; ver scripts/precalcular_bus_emt.py). Los de ayer y los de
    hoy, por los búhos que salen pasada la medianoche (las 25:00 del día
    anterior), con el intervalo de su día: un domingo por la noche no pasa
    lo mismo que un lunes.
    """
    patrones = {}
    for dias_atras in (1, 0):
        dia = fecha.fromordinal(fecha.toordinal() - dias_atras)
        base = medianoche - dias_atras * UN_DIA
        activos = servicios_del_dia(datos, dia)
        for n, patron in enumerate(datos["patrones"]):
            servicios = [s for id_, s in patron["servicios"].items() if id_ in activos]
            if not servicios:
                continue
            patrones[f"{patron['linea']}>{n}@{dias_atras}"] = {
                "tipo": "frecuencia",
                "linea": patron["linea"],
                "paradas": patron["paradas"],
                "acumulado": patron["acumulado"],
                # ponytail: si el mismo día circulan dos servicios en un
                # patrón (LA y un especial), el intervalo del más frecuente.
                "intervalo": min(s["intervalo"] for s in servicios),
                "abierto": sorted((base + s["abre"], base + s["cierra"]) for s in servicios),
                "base": base,
                "factores": _factores_juntos(servicios),
            }
    return patrones


def ordenar_viajes(patron):
    """Los viajes de un patrón de autobús por hora de salida, con sus "ids" si los lleva."""
    if "ids" in patron:
        orden = sorted(range(len(patron["viajes"])), key=lambda k: patron["viajes"][k])
        patron["ids"] = [patron["ids"][k] for k in orden]
    viajes = patron["viajes"] = sorted(patron["viajes"])
    # Aquí sí hay autobuses que se adelantan (69 de 1.425 patrones y 15 de
    # los 289 urbanos el 22-12-2026), así que su columna de horas en una
    # parada no está en orden y la bisección se saltaba el primero: 3 min
    # de más de mediana y hasta 35 en 1 de cada 300 consultas. En esos se
    # miran todos los viajes. Partirlos en grupos sin adelantos no vale:
    # al afinar en vivo solo se vería el siguiente del mismo grupo.
    if any(b < a for antes, luego in zip(viajes, viajes[1:]) for a, b in zip(antes, luego)):
        patron["adelantan"] = True


def patrones_crtm(datos, fecha, medianoche):
    """
    Los autobuses interurbanos, con su horario real (decisión de Abril,
    2026-12-09; ver scripts/precalcular_bus_crtm.py). Los de ayer y los de
    hoy, por los que salen pasada la medianoche.
    """
    patrones = {}
    for dias_atras in (1, 0):
        dia = fecha.fromordinal(fecha.toordinal() - dias_atras)
        base = medianoche - dias_atras * UN_DIA
        activos = servicios_del_dia(datos, dia)
        indices = {i for i, s in enumerate(datos["nombres_servicio"]) if s in activos}
        for n, patron in enumerate(datos["patrones"]):
            viajes = [
                [base + salida + o for o in patron["perfiles"][perfil]]
                for salida, perfil, servicio in patron["viajes"]
                if servicio in indices
            ]
            if viajes:
                destino = patrones.setdefault(f"{patron['linea']}~{n}", {
                    "tipo": "horario",
                    "linea": patron["linea"],
                    "paradas": patron["paradas"],
                    "viajes": [],
                    # Tiempos de paso estimados por distancia: el GTFS no
                    # los trae (ver scripts/precalcular_bus_crtm.py).
                    "estimada": patron.get("estimada", False),
                })
                destino["viajes"].extend(viajes)
    for patron in patrones.values():
        ordenar_viajes(patron)
    return patrones


# --- BICIMAD ---
#
# La bici es un tramo más (decisión de Abril, 2026-12-09), y nunca la
# primera opción: /ruta calcula las rutas sin ella y aparte las que la usan.
# Cada trayecto posible de una estación a otra es un patrón de dos paradas,
# sin espera y con el tiempo en bici de scripts/precalcular_bici.py. Va «por
# frecuencia», así que el paso sale aproximado: el tiempo es una estimación.

PREFIJO_BICI = "bici_"


@lru_cache(maxsize=1)
def cargar_bicimad():
    """El de scripts/precalcular_bici.py."""
    with open(os.path.join(DIRECTORIO_PRECALCULADO, "bicimad_trayectos.json"), encoding="utf-8") as archivo:
        return json.load(archivo)


def estaciones_bicimad(datos):
    """Las estaciones como paradas del planificador: ids «bici_<station_id>»."""
    return [
        {"id": PREFIJO_BICI + id_, "nombre": nombre, "lat": lat, "lon": lon, "fuente": "BICIMAD"}
        for id_, (lat, lon, nombre) in datos["estaciones"].items()
    ]


PREFIJO_PATRON_BICI = "BICIMAD~"


def trayectos_bicimad(datos, con_bicis, con_anclajes):
    """
    Los trayectos que se pueden hacer ahora, para el parámetro bici de
    raptor(): de una estación con bicis a una con anclajes libres (conjuntos
    de station_id, del estado en vivo).
    """
    return {
        PREFIJO_BICI + a: [(PREFIJO_BICI + b, segundos) for b, segundos in trayectos if b in con_anclajes]
        for a, trayectos in datos["trayectos"].items()
        if a in con_bicis
    }


def patron_bici(id_, trayectos):
    """El patrón de un paso en bici de raptor() («BICIMAD~bici_a>bici_b»)."""
    a, b = id_[len(PREFIJO_PATRON_BICI):].split(">")
    segundos = dict(trayectos[a])[b]
    return {"tipo": "frecuencia", "linea": "BICIMAD", "paradas": [a, b], "acumulado": [0, segundos], "intervalo": 0}


@lru_cache(maxsize=1)
def cargar_crtm():
    """El de scripts/precalcular_bus_crtm.py. 2,5 MB, se lee una vez."""
    with open(os.path.join(DIRECTORIO_PRECALCULADO, "planificador_crtm.json"), encoding="utf-8") as archivo:
        return json.load(archivo)


@lru_cache(maxsize=1)
def cargar_urbanos():
    """
    Los urbanos de otros municipios, de scripts/precalcular_urbanos.py: mismo
    formato que cargar_crtm() y sus líneas también son CRTM-, así que pasan por
    patrones_crtm() y la hora del CRTM las afina igual. Archivo aparte porque
    sale de otro volcado, y sus service_id van por separado.
    """
    with open(os.path.join(DIRECTORIO_PRECALCULADO, "planificador_urbanos.json"), encoding="utf-8") as archivo:
        return json.load(archivo)


@lru_cache(maxsize=1)
def cargar_emt():
    """El de scripts/precalcular_bus_emt.py. 233 KB, se lee una vez."""
    with open(os.path.join(DIRECTORIO_PRECALCULADO, "planificador_emt.json"), encoding="utf-8") as archivo:
        return json.load(archivo)


@lru_cache(maxsize=1)
def cargar_grafo():
    """El de scripts/precalcular_grafo_metro.py: tiempos e intervalos de Metro. 16 KB."""
    with open(os.path.join(DIRECTORIO_PRECALCULADO, "grafo_metro.json"), encoding="utf-8") as archivo:
        return json.load(archivo)


@lru_cache(maxsize=1)
def cargar_horario_ligero():
    """El de scripts/precalcular_metro_ligero.py. 242 KB, se lee una vez."""
    with open(os.path.join(DIRECTORIO_PRECALCULADO, "metro_ligero_horario.json"), encoding="utf-8") as archivo:
        return json.load(archivo)


def servicios_del_dia(horario, fecha):
    """
    Los service_id del Metro Ligero que circulan en `fecha` (date): los de
    su día de la semana dentro de su vigencia, cambiados por los festivos.
    """
    clave = fecha.strftime("%Y%m%d")
    activos = {
        id_
        for id_, s in horario["servicios"].items()
        if fecha.weekday() in s["dias"] and s["desde"] <= clave <= s["hasta"]
    }
    cambio = horario["excepciones"].get(clave, {"anade": [], "quita": []})
    return (activos - set(cambio["quita"])) | set(cambio["anade"])


def patrones_ligero(horario, fecha, medianoche):
    """
    Los tranvías de ayer y de hoy. Los de ayer, por los que salen pasada la
    medianoche (25:30 del día anterior): sin ellos, a las 0:30 no habría
    Metro Ligero.
    """
    patrones = {}
    for dias_atras in (1, 0):
        dia = fecha.fromordinal(fecha.toordinal() - dias_atras)
        base = medianoche - dias_atras * UN_DIA
        servicios = servicios_del_dia(horario, dia)
        for n, patron in enumerate(horario["patrones"]):
            destino = patrones.setdefault(f"{patron['linea']}#{n}", {
                "tipo": "horario",
                "linea": patron["linea"],
                "paradas": patron["paradas"],
                "viajes": [],
            })
            for servicio, viajes in patron["viajes"].items():
                if servicio in servicios:
                    destino["viajes"].extend([base + h for h in viaje] for viaje in viajes)
    for patron in patrones.values():
        patron["viajes"].sort()
    return {k: v for k, v in patrones.items() if v["viajes"]}


def patrones_cercanias(horario):
    """
    Del horario diario de Renfe (rama datos), ya en epoch. Un patrón por
    línea y secuencia exacta de estaciones: un semidirecto que se salta
    paradas es otro patrón, y así ningún tren adelanta a otro dentro de uno.
    """
    patrones = {}
    for id_, viaje in horario["viajes"].items():
        paradas = tuple(p for p, _ in viaje["p"])
        clave = (viaje["l"], paradas)
        patron = patrones.setdefault(clave, {
            "tipo": "horario",
            "linea": viaje["l"],
            "paradas": list(paradas),
            "viajes": [],
            "ids": [],
        })
        patron["viajes"].append([h for _, h in viaje["p"]])
        patron["ids"].append(id_)
    resultado = {}
    for n, patron in enumerate(patrones.values()):
        # "ids" va emparejado con "viajes": se ordenan juntos.
        orden = sorted(range(len(patron["viajes"])), key=lambda k: patron["viajes"][k])
        patron["viajes"] = [patron["viajes"][k] for k in orden]
        patron["ids"] = [patron["ids"][k] for k in orden]
        resultado[f"{patron['linea']}#{n}"] = patron
    return resultado


# ---------------------------------------------------------------------------
# Fase 2: afinar con datos en vivo
#
# RAPTOR (fase 1) busca con lo guardado. Para las pocas rutas que salen se
# vuelve a recorrer cada una, paso a paso, con lo que se sabe AHORA:
#
# - Metro: a qué hora pasa de verdad el próximo tren de esa línea y sentido
#   en la estación donde subes (la API del CRTM da de 1 a 4 por sentido; si
#   el que te sirve no sale, se queda la espera supuesta de la fase 1).
# - EMT: lo mismo, con la llegada estimada de la API de la EMT en la parada
#   donde subes.
# - Cercanías: el retraso de cada tren, o si está cancelado.
#
# Al rehacer las horas, una ruta puede dejar de compensar (o dejar de ser
# posible), así que al final se vuelve a filtrar el frente de Pareto.
# ---------------------------------------------------------------------------

# Un Cercanías programado hasta esto ANTES de que estés listo todavía puede
# pasar después si va con retraso. Más de 30 min de retraso es raro y ese
# tren se pierde de vista.
MAXIMO_RETRASO = 30 * 60


def _siguiente_indice(paradas, desde, estacion):
    """La primera aparición de `estacion` después de la posición `desde`."""
    return paradas.index(estacion, desde + 1)


def _tren_en_vivo(patron, i, listo, en_vivo):
    """
    La hora del primer tren en vivo de esta línea y sentido que sale de la
    parada i a partir de `listo`, o None.

    en_vivo: {estación: [(línea, {estaciones posibles del destino}, hora)]}.
    El sentido se sabe porque el destino del tren aparece más adelante en el
    patrón. El destino puede casar con varias estaciones (mismo nombre en
    Metro y Metro Ligero), por eso es un conjunto. None en vez de conjunto:
    la línea pasa por esa parada en un solo sentido (la EMT), y vale.
    """
    linea = patron["linea"].removeprefix("METRO-")
    por_delante = set(patron["paradas"][i + 1:])
    horas = [
        hora
        for codigo, destinos, hora in en_vivo.get(patron["paradas"][i], [])
        if codigo == linea and (destinos is None or destinos & por_delante) and hora >= listo
    ]
    return min(horas, default=None)


def _subida_con_retrasos(patron, i, j, listo, retrasos):
    """
    (salida, llegada, en_vivo) del primer tren con horario que te sirve,
    contando retrasos y cancelaciones; None si no queda ninguno.

    retrasos: {trip_id: segundos, o None si está cancelado}. En Fuenlabrada,
    una lista: el retraso en cada columna del viaje entero ("columnas").
    """
    ids = patron.get("ids")
    mejor = None
    desordenados = patron.get("adelantan")
    inicio = 0 if desordenados else bisect.bisect_left(
        patron["viajes"], listo - MAXIMO_RETRASO, key=lambda v: v[i]
    )
    for k in range(inicio, len(patron["viajes"])):
        viaje = patron["viajes"][k]
        if mejor and not desordenados and viaje[i] - MAXIMO_RETRASO > mejor[0]:
            break  # ni con el máximo retraso adelantaría al que ya tenemos
        id_ = ids[k] if ids else None
        conocido = id_ in retrasos
        retraso = retrasos.get(id_, 0)
        if conocido and retraso is None:
            continue  # cancelado
        al_subir = al_bajar = retraso
        if isinstance(retraso, list):
            al_subir, al_bajar = (retraso[patron["columnas"][k]] for k in (i, j))
        salida = viaje[i] + al_subir
        if salida >= listo and (mejor is None or salida < mejor[0]):
            mejor = (salida, viaje[j] + al_bajar, conocido)
    return mejor


def afinar(ruta, patrones, salida, en_vivo, retrasos):
    """
    La misma ruta (mismas líneas, mismas estaciones) con las horas de ahora.
    Devuelve None si ya no se puede hacer (el último tren se ha ido).

    Cada paso de tren gana "enVivo" (la hora viene del dato en vivo) y
    "aproximado" (Metro sin dato en vivo: espera supuesta del intervalo
    entero). La ruta gana "aproximada" si algún paso lo es.
    """
    listo = salida
    pasos = []
    for paso in ruta["pasos"]:
        if paso["tipo"] == "pasillo":
            # Si se llega en tren, el pasillo ya incluye el cambio de red:
            # se cuenta desde la llegada, no desde "listo para otro tren".
            base = pasos[-1]["llegada"] if pasos and pasos[-1]["tipo"] == "tren" else listo
            listo = base + paso["segundos"]
            pasos.append(dict(paso, llegada=listo))
            continue

        patron = patrones[paso["patron"]]
        i = patron["paradas"].index(paso["desde"])
        j = _siguiente_indice(patron["paradas"], i, paso["hasta"])

        if patron["tipo"] == "frecuencia":
            vivo = _tren_en_vivo(patron, i, listo, en_vivo)
            if vivo is not None:
                sale, en_vivo_aqui = vivo, True
            else:
                subida = _primera_subida(patron, i, listo)
                if subida is None:
                    return None
                sale, en_vivo_aqui = subida[0] + _desde_cabecera(patron, i, subida[0]), False
            cabecera = sale - _desde_cabecera(patron, i, sale - patron["acumulado"][i])
            llega = sale + _desde_cabecera(patron, j, cabecera) - _desde_cabecera(patron, i, cabecera)
            aproximado = not en_vivo_aqui
        else:
            # Interurbano: la hora que da el CRTM, si trae uno de esta línea
            # y sentido, en vez de la del volcado. Sin «en vivo», porque no
            # se sabe si lo es (ver _salidas_crtm en endpoints/ruta.py). Lo
            # que tarda hasta la bajada, del viaje del horario más parecido.
            crtm = _tren_en_vivo(patron, i, listo, en_vivo) if patron["linea"].startswith("CRTM-") else None
            if crtm is not None:
                parecido = min(patron["viajes"], key=lambda v: abs(v[i] - crtm))
                sale, llega, en_vivo_aqui = crtm, crtm + parecido[j] - parecido[i], False
            else:
                subida = _subida_con_retrasos(patron, i, j, listo, retrasos)
                if subida is None:
                    return None
                sale, llega, en_vivo_aqui = subida
            aproximado = patron.get("estimada", False)

        pasos.append(dict(paso, salida=sale, llegada=llega, enVivo=en_vivo_aqui, aproximado=aproximado))
        listo = llega + CAMBIO_DE_ANDEN

    llegada = pasos[-1]["llegada"] if pasos else salida
    return {
        "llegada": llegada,
        "trenes": ruta["trenes"],
        "aproximada": any(p.get("aproximado") for p in pasos),
        "pasos": pasos,
    }


# --- CORTES: líneas cerradas y estaciones tachadas ---
#
# Obras, huelgas, una estación cerrada. Abril (2026-12-08): «poder marcar si
# una línea cierra x paradas o entera es esencial». Se aplican sobre los
# patrones antes de RAPTOR, así que el algoritmo no sabe nada de esto.


def aplicar_cortes(patrones, cerradas=(), tachadas=(), modo="corte"):
    """
    Una copia de `patrones` sin las líneas `cerradas` (ids como
    "METRO-4__2___") ni las estaciones `tachadas`. No toca el original, que
    viene de una caché.

    modo "corte": la vía queda cortada en la estación tachada y cada patrón se
      parte en los trozos de antes y de después; no se puede cruzar.
    modo "paso": los trenes pasan por ella sin parar; se quita la parada y
      el tiempo de recorrido se conserva.

    Cada trozo guarda sus columnas de horas (o su acumulado), así que las
    cuentas de RAPTOR siguen valiendo: solo cambia por dónde se puede subir.
    """
    cerradas, tachadas = set(cerradas), set(tachadas)
    resultado = {}
    for id_, patron in patrones.items():
        # "EMT" cierra la red entera (el chip «EMT» del planificador): son 238
        # líneas y no se quiere un chip por cada una.
        if patron["linea"] in cerradas or patron["linea"].split("-")[0] in cerradas:
            continue
        indices = [i for i, parada in enumerate(patron["paradas"]) if parada not in tachadas]
        if len(indices) == len(patron["paradas"]):
            resultado[id_] = patron
            continue
        if modo == "paso":
            trozos = [indices]
        else:
            # Índices seguidos: un hueco es una estación tachada.
            trozos, actual = [], []
            for i in indices:
                if actual and i != actual[-1] + 1:
                    trozos.append(actual)
                    actual = []
                actual.append(i)
            trozos.append(actual)
        resultado.update(_partir(id_, patron, trozos))
    return resultado


def saltar_paradas(patrones, saltos):
    """
    Una copia de `patrones` en la que cada línea de `saltos` ({línea:
    {paradas}}) pasa sin parar por esas paradas. Solo ella: en la misma parada
    pueden seguir parando otras.
    """
    resultado = {}
    for id_, patron in patrones.items():
        quitadas = saltos.get(patron["linea"])
        resultado.update(aplicar_cortes({id_: patron}, (), quitadas, "paso") if quitadas else {id_: patron})
    return resultado


def _partir(id_, patron, trozos):
    """Un patrón por cada trozo (lista de índices) con al menos dos paradas."""
    partes = {}
    for n, trozo in enumerate(t for t in trozos if len(t) >= 2):
        nuevo = {**patron, "paradas": [patron["paradas"][i] for i in trozo]}
        if patron["tipo"] == "frecuencia":
            nuevo["acumulado"] = [patron["acumulado"][i] for i in trozo]
        else:
            nuevo["viajes"] = [[viaje[i] for i in trozo] for viaje in patron["viajes"]]
        if "columnas" in patron:
            nuevo["columnas"] = [patron["columnas"][i] for i in trozo]
        partes[f"{id_}~{n}"] = nuevo
    return partes


def vias_del_tramo(patrones, linea, desde, hasta):
    """
    Los pares de paradas seguidas entre `desde` y `hasta` en esa línea, sin
    sentido (frozenset): un corte lo es para los dos. Vacío si ningún patrón
    pasa por las dos.

    En las circulares de Metro (6 y 12) hay dos caminos y se toma el de menos
    paradas, que es como se nombra un tramo. En Cercanías es al revés: el de
    menos sería el de un semidirecto, y los trenes que paran en todas
    seguirían cruzando. Allí se toma el que más para y se añaden los saltos de
    los semidirectos que pasan por alguna de sus vías, aunque no paren en los
    extremos del corte.
    """
    semidirectos = linea.startswith("CERCANIAS-")
    elegir = max if semidirectos else min
    recorridos = [patron["paradas"] for patron in patrones.values() if patron["linea"] == linea]
    pares = lambda trozo: {frozenset(par) for par in zip(trozo, trozo[1:])}
    caminos = {}
    for paradas in recorridos:
        for i in range(len(paradas)):
            for j in range(i + 1, len(paradas)):
                extremos = frozenset((paradas[i], paradas[j]))
                trozo = paradas[i:j + 1]
                caminos[extremos] = elegir(caminos.get(extremos, trozo), trozo, key=len)
    vias = pares(caminos.get(frozenset((desde, hasta)), []))
    if semidirectos:
        vias |= {salto for paradas in recorridos for salto in pares(paradas) if pares(caminos[salto]) & vias}
    return vias


def cortar_vias(patrones, linea, vias):
    """
    Una copia de `patrones` sin trenes de `linea` por esas `vias`. Los extremos
    del tramo siguen con servicio por su otro lado; las estaciones de en medio
    se quedan sin él, porque no les queda ninguna vía.
    """
    resultado = {}
    for id_, patron in patrones.items():
        paradas = patron["paradas"]
        cortes = [i for i in range(1, len(paradas)) if frozenset(paradas[i - 1:i + 1]) in vias]
        if patron["linea"] != linea or not cortes:
            resultado[id_] = patron
            continue
        limites = [0, *cortes, len(paradas)]
        resultado.update(_partir(id_, patron, [list(range(a, b)) for a, b in zip(limites, limites[1:])]))
    return resultado


def pasillos_sin(pasillos, tachadas):
    """Los pasillos sin las estaciones tachadas: cerrada, no se entra ni se sale."""
    tachadas = set(tachadas)
    if not tachadas:
        return pasillos
    return {
        estacion: [(otra, s) for otra, s in lista if otra not in tachadas]
        for estacion, lista in pasillos.items()
        if estacion not in tachadas
    }


def frente_de_pareto(rutas):
    """De menos trenes a más, solo las que llegan antes que todas las anteriores."""
    resultado = []
    for ruta in sorted(rutas, key=lambda r: (r["trenes"], r["llegada"])):
        if not resultado or ruta["llegada"] < resultado[-1]["llegada"]:
            resultado.append(ruta)
    return resultado

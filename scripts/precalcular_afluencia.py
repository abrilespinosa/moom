"""
Precalcula lo concurrida que suele ir cada línea de la EMT, hora a hora.

    python -m scripts.precalcular_afluencia [--cache CARPETA]

Baja él mismo todo lo que necesita de los portales de datos abiertos (con
--cache guarda las descargas y no las repite) y escribe:

    backend/data/precalculado/afluencia/EMT-027.json   uno por línea
    backend/data/precalculado/afluencia/_calendario.json

Qué se mide: VIAJEROS POR AUTOBÚS. Las validaciones de la línea en una hora
divididas entre los autobuses que circularon esa hora. Las dos cifras son
reales (las publica la EMT, la segunda como «dotación real»), pero el cociente
son SUBIDAS por autobús en una hora, no gente a bordo en un momento dado.
Comprobado el 2026-12-05 sobre 2023-2025: cuadran el 95 % de las horas (el
resto es octubre de 2025, que la EMT no publicó), mediana 50, p99 127.

Cómo se predice, decidido con un backtest (predecir 2025 con 2023-2024):

- Día normal: mediana de su semana ISO y las vecinas (una a cada lado en
  laborables, dos en fin de semana: ver RADIO_SEMANAS), mismo tipo de día.
  Error mediano 12-13 %. Comparar día a día daba 15 % y con la misma fecha
  25 %: un día suelto es ruido.
- Día especial: mediana del MISMO EVENTO en otros años, no de la misma fecha,
  porque el Jueves Santo cae en marzo un año y en abril otro. En Nochebuena
  la semana fallaba un 55 % y el mismo evento un 19 %.

Los días especiales, todos comprobados en los datos de 2023-2025:

- Festivos oficiales, del calendario laboral del Ayuntamiento. Los traslados
  («Traslado del día de la Constitución») cuentan como la fiesta original.
- Nochebuena, Nochevieja y el 5 de enero (cabalgata).
- Lunes a miércoles santo y lunes de Pascua, contados desde el Jueves Santo.
- Puentes: un laborable con festivo a un lado y festivo o fin de semana al otro.
- Orgullo y Maratón, de backend/data/ajustes_afluencia/eventos.csv (a mano).

Niveles: por línea, los terciles de todas sus horas normales. Así cada línea
se compara consigo misma.
"""

import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import statistics
import unicodedata
import zipfile
from collections import defaultdict

import requests

from backend.gtfs_loader import DIRECTORIO_PRECALCULADO

ANOS = (2023, 2024, 2025)

CARPETA_SALIDA = os.path.join(DIRECTORIO_PRECALCULADO, "afluencia")
EVENTOS_A_MANO = os.path.join(
    os.path.dirname(DIRECTORIO_PRECALCULADO), "ajustes_afluencia", "eventos.csv"
)

PORTAL_EMT = "https://datos.emtmadrid.es/api/3/action/package_show"
CONJUNTO_VIAJEROS = "demanda-diaria-viajeros-autobus"
CONJUNTO_OFERTA = "oferta-de-autobuses-diaria"
PORTAL_MADRID = "https://datos.madrid.es/api/3/action/package_show"
CONJUNTO_FESTIVOS = "300082-0-calendario_laboral"

TIMEOUT_SEGUNDOS = (5, 300)  # el ZIP de viajeros son 41 MB

HORAS_DE_SERVICIO = 31  # 0 a 30: los búhos siguen en su día pasada la medianoche
SEMANAS = 52

# Días mínimos para dar una mediana. Un día normal junta decenas (3 semanas ×
# 3 años); un evento solo tiene uno por año, así que con dos ya vale.
MINIMO_NORMAL = 5
MINIMO_ESPECIAL = 2

# Cuántas semanas a cada lado se juntan con la del día, por tipo de día.
# Medido el 2026-12-05 (aprender con 2023-2024, predecir 2025, nivel exacto):
#   laborables  ±1 66,4 %  ±2 66,1 %  ±3 66,0 %   cinco por semana: le sobra
#   sábados     ±1 63,7 %  ±2 64,2 %  ±3 64,6 %   uno por semana: le faltan
#   domingos    ±1 59,3 %  ±2 59,7 %  ±3 59,8 %
# ±2 en fin de semana se lleva casi toda la mejora sin mezclar mes y medio, y
# en diciembre no borra las compras de Navidad (sábados: 69,2 % -> 69,3 %).
RADIO_SEMANAS = {"LA": 1, "SA": 2, "FE": 2}

# Los eventos que cortan calles: el panel avisa en vez de fiarse del nivel.
CON_CORTES = {"orgullo", "maraton", "vispera-reyes"}


# --- DESCARGAS ---


def bajar(url, cache):
    """Los bytes de una URL, o de la caché si ya se bajó."""
    if cache:
        ruta = os.path.join(cache, re.sub(r"[^\w.-]", "_", url)[-150:])
        if os.path.exists(ruta):
            with open(ruta, "rb") as archivo:
                return archivo.read()
    print(f"Bajando {url}")
    respuesta = requests.get(url, timeout=TIMEOUT_SEGUNDOS)
    respuesta.raise_for_status()
    if cache:
        os.makedirs(cache, exist_ok=True)
        with open(ruta, "wb") as archivo:
            archivo.write(respuesta.content)
    return respuesta.content


def recursos(portal, conjunto):
    respuesta = requests.get(portal, params={"id": conjunto}, timeout=TIMEOUT_SEGUNDOS)
    respuesta.raise_for_status()
    return respuesta.json()["result"]["resources"]


def textos_de_viajeros(cache):
    """El CSV de cada año de ANOS, del ZIP de histórico (2019-2025)."""
    zip_ = next(r for r in recursos(PORTAL_EMT, CONJUNTO_VIAJEROS) if r["format"].upper() == "ZIP")
    with zipfile.ZipFile(io.BytesIO(bajar(zip_["url"], cache))) as archivo:
        return [
            archivo.read(nombre).decode("utf-8-sig")
            for nombre in archivo.namelist()
            if int(nombre[:4]) in ANOS
        ]


def textos_de_oferta(cache):
    """
    Un texto por mes. 2023 y 2024 vienen en un ZIP por año; 2025, en un CSV
    por mes (octubre está listado sin archivo: la EMT no lo publicó).
    """
    textos = []
    for recurso in recursos(PORTAL_EMT, CONJUNTO_OFERTA):
        url = recurso["url"]
        anual = re.search(r"autobusesemt(\d{4})\.zip$", url)
        mensual = re.search(r"/(\d{4})\d{2}ccr\.csv$", url)
        if anual and int(anual.group(1)) in ANOS:
            with zipfile.ZipFile(io.BytesIO(bajar(url, cache))) as archivo:
                textos += [archivo.read(n).decode("utf-8-sig", "replace") for n in archivo.namelist()]
        elif mensual and int(mensual.group(1)) in ANOS:
            textos.append(bajar(url, cache).decode("utf-8-sig", "replace"))
    return textos


def texto_de_festivos(cache):
    """Todos los CSV del calendario laboral: el histórico y los años sueltos."""
    return "\n".join(
        bajar(r["url"], cache).decode("utf-8-sig")
        for r in recursos(PORTAL_MADRID, CONJUNTO_FESTIVOS)
        if r["format"].upper() == "CSV"
    )


# --- LECTURA ---


def leer_viajeros(texto):
    """(fecha, linea, hora de servicio, viajeros), fila a fila. M00 es la hora 24."""
    for fila in csv.reader(io.StringIO(texto), delimiter=";"):
        if len(fila) == 4 and fila[3].isdigit():
            fecha, linea, franja, n = fila
            yield fecha, linea, int(franja[1:]) + (24 if franja[0] == "M" else 0), int(n)


# La EMT ha publicado la oferta en cuatro formatos según el mes: con ";" y
# fecha ISO, con ";" y fecha dd/mm/aaaa con la línea sin ceros («1»), en
# columnas de ancho fijo con un pie «(N filas afectadas)» de SQL Server, y con
# BOM o sin él. Una expresión que no depende del separador los lee todos.
FILA_DE_OFERTA = re.compile(
    r"^\s*(\d+)[;\s]+(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})[^;]*?[;\s]+[A-Z]{2}[;\s]+(\d+)[;\s]+(\d+)\s*$"
)


def leer_oferta(textos):
    """(fecha, linea, hora de servicio) -> autobuses en servicio."""
    coches = {}
    for texto in textos:
        for linea in texto.splitlines():
            encontrada = FILA_DE_OFERTA.match(linea)
            if encontrada:
                codigo, fecha, franja, n = encontrada.groups()
                if "/" in fecha:
                    fecha = f"{fecha[6:10]}-{fecha[3:5]}-{fecha[0:2]}"
                coches[(fecha, codigo.zfill(3), int(franja))] = int(n)
    return coches


def clave_de_festivo(nombre):
    """«Traslado del día de la Constitución Española» -> «constitucion-espanola»."""
    nombre = re.sub(r"^Traslado de(l día de)?( la festividad de)?( la| el)? ", "", nombre)
    nombre = re.sub(r"^Día de( la| el)? ", "", nombre)
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sin_tildes.lower()).strip("-")


def leer_festivos(texto):
    """fecha ISO -> (clave, nombre). Solo los festivos, no los domingos."""
    festivos = {}
    for fila in csv.reader(io.StringIO(texto), delimiter=";"):
        if len(fila) >= 5 and fila[2] == "festivo" and fila[4]:
            nombre = fila[4]
            # Las filas de 2026 del histórico vienen con la codificación doble
            # («AÃ±o Nuevo»); las de los demás años, bien.
            if "Ã" in nombre:
                nombre = nombre.encode("latin-1").decode("utf-8")
            fecha = f"{fila[0][6:10]}-{fila[0][3:5]}-{fila[0][0:2]}"
            festivos[fecha] = (clave_de_festivo(nombre), nombre)
    return festivos


def leer_eventos(ruta):
    """fecha ISO -> evento, del CSV a mano. Las líneas con # son comentarios."""
    with open(ruta, encoding="utf-8") as archivo:
        filas = csv.DictReader((l for l in archivo if not l.startswith("#")), delimiter=";")
        return {fila["fecha"]: fila["evento"] for fila in filas}


# --- QUÉ DÍAS SON ESPECIALES ---


def tipo_de_dia(fecha):
    return {5: "SA", 6: "FE"}.get(fecha.weekday(), "LA")


def dias_especiales(festivos, eventos, anos):
    """
    fecha ISO -> {"clave", "nombre"?} para cada día especial de esos años.

    El orden importa cuando dos coinciden: festivo, luego los eventos a mano,
    luego las fechas fijas, la Semana Santa y por último los puentes.
    """
    especiales = {}

    def marcar(fecha, clave, nombre=None):
        iso = fecha.isoformat()
        if fecha.year in anos and iso not in especiales:
            especiales[iso] = {"clave": clave, **({"nombre": nombre} if nombre else {})}

    for iso, (clave, nombre) in festivos.items():
        marcar(dt.date.fromisoformat(iso), clave, nombre)
    for iso, evento in eventos.items():
        marcar(dt.date.fromisoformat(iso), evento)
    for ano in anos:
        marcar(dt.date(ano, 12, 24), "nochebuena")
        marcar(dt.date(ano, 12, 31), "nochevieja")
        marcar(dt.date(ano, 1, 5), "vispera-reyes")
    for iso, (clave, _) in festivos.items():
        if clave == "jueves-santo":
            jueves = dt.date.fromisoformat(iso)
            for dias in (3, 2, 1):
                marcar(jueves - dt.timedelta(days=dias), "semana-santa")
            marcar(jueves + dt.timedelta(days=4), "lunes-de-pascua")

    def libre(fecha):
        return fecha.weekday() >= 5 or fecha.isoformat() in festivos

    for ano in anos:
        fecha = dt.date(ano, 1, 1)
        while fecha.year == ano:
            antes, despues = fecha - dt.timedelta(days=1), fecha + dt.timedelta(days=1)
            if not libre(fecha) and libre(antes) and libre(despues) and (
                antes.isoformat() in festivos or despues.isoformat() in festivos
            ):
                marcar(fecha, "puente")
            fecha = despues
    return especiales


# --- PERFILES ---


def semana(fecha):
    """La semana ISO, con la 53 de algunos años dentro de la 52."""
    return min(fecha.isocalendar()[1], SEMANAS)


def perfiles(viajeros, coches, especiales, radios=None):
    """
    linea -> {"normal": {tipo: [52 semanas][31 horas]}, "especiales": {clave: [31]},
    "umbrales": [t1, t2]}, en viajeros por autobús.

    viajeros: filas (fecha, linea, hora, n); coches: (fecha, linea, hora) -> n.
    """
    normal = defaultdict(list)  # (linea, tipo, semana, hora) -> valores
    especial = defaultdict(list)  # (linea, clave, hora) -> valores
    for iso, linea, hora, n in viajeros:
        autobuses = coches.get((iso, linea, hora))
        if not autobuses:
            continue
        valor = n / autobuses
        dia = especiales.get(iso)
        if dia:
            especial[(linea, dia["clave"], hora)].append(valor)
            continue
        fecha = dt.date.fromisoformat(iso)
        s, tipo = semana(fecha), tipo_de_dia(fecha)
        radio = (radios or RADIO_SEMANAS)[tipo]
        for vecina in range(s - radio, s + radio + 1):
            normal[(linea, tipo, (vecina - 1) % SEMANAS + 1, hora)].append(valor)

    def mediana(valores, minimo):
        return round(statistics.median(valores)) if len(valores) >= minimo else None

    resultado = defaultdict(lambda: {"normal": {}, "especiales": {}})
    for linea, tipo in {(k[0], k[1]) for k in normal}:
        resultado[linea]["normal"][tipo] = [
            [mediana(normal.get((linea, tipo, s, h), []), MINIMO_NORMAL) for h in range(HORAS_DE_SERVICIO)]
            for s in range(1, SEMANAS + 1)
        ]
    for linea, clave in {(k[0], k[1]) for k in especial}:
        resultado[linea]["especiales"][clave] = [
            mediana(especial.get((linea, clave, h), []), MINIMO_ESPECIAL) for h in range(HORAS_DE_SERVICIO)
        ]

    for linea, datos in resultado.items():
        todas = sorted(
            v for semanas in datos["normal"].values() for horas in semanas for v in horas if v is not None
        )
        datos["umbrales"] = (
            [todas[len(todas) // 3], todas[2 * len(todas) // 3]] if len(todas) >= 3 else None
        )
    return resultado


# --- SALIDA ---


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    argumentos.add_argument("--cache", help="carpeta donde guardar las descargas")
    cache = argumentos.parse_args().cache

    festivos = leer_festivos(texto_de_festivos(cache))
    eventos = leer_eventos(EVENTOS_A_MANO)

    coches = leer_oferta(textos_de_oferta(cache))
    viajeros = (fila for texto in textos_de_viajeros(cache) for fila in leer_viajeros(texto))

    especiales = dias_especiales(festivos, eventos, set(ANOS))
    lineas = perfiles(viajeros, coches, especiales)

    os.makedirs(CARPETA_SALIDA, exist_ok=True)
    for archivo in os.listdir(CARPETA_SALIDA):
        os.remove(os.path.join(CARPETA_SALIDA, archivo))
    for linea, datos in lineas.items():
        with open(os.path.join(CARPETA_SALIDA, f"EMT-{linea}.json"), "w", encoding="utf-8") as archivo:
            json.dump(datos, archivo, separators=(",", ":"))

    # Los días especiales de los años que vienen, para que el backend sepa que
    # el 24 de diciembre de 2026 es Nochebuena. Llega hasta el último año que
    # tenga festivos publicados.
    futuros = set(range(max(ANOS) + 1, int(max(festivos)[:4]) + 1))
    for ano in futuros:
        if not any(f.startswith(str(ano)) for f in eventos):
            print(f"AVISO: eventos.csv no tiene fechas de {ano} (Orgullo, Maratón)")
    calendario = {
        "desde": f"{min(ANOS)}-01-01",
        "hasta": f"{max(ANOS)}-12-31",
        "conCortes": sorted(CON_CORTES),
        "especiales": dias_especiales(festivos, eventos, futuros),
    }
    with open(os.path.join(CARPETA_SALIDA, "_calendario.json"), "w", encoding="utf-8") as archivo:
        json.dump(calendario, archivo, ensure_ascii=False, indent=1)

    peso = sum(os.path.getsize(os.path.join(CARPETA_SALIDA, a)) for a in os.listdir(CARPETA_SALIDA))
    print(
        f"{len(lineas)} líneas, {len(especiales)} días especiales en {ANOS}, "
        f"{len(calendario['especiales'])} en {sorted(futuros)}, {peso / 1e6:.1f} MB -> {CARPETA_SALIDA}"
    )


if __name__ == "__main__":
    main()

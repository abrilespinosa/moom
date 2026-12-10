"""
Direcciones con número de portal, para el origen y el destino del
planificador. Lo demás (lugares y calles sin número) se busca en el navegador.
"""

import re
import time

from fastapi import APIRouter, HTTPException, Query, Response

from backend.cartociudad_client import buscar_candidatos
from backend.comun import en_paralelo
from backend.gtfs_loader import DECIMALES_COORDENADAS, titular

router = APIRouter()

# Sin saber más, la dirección que se busca es la de Madrid capital: con
# «mayor 5», la Calle Mayor de Sol y no la Plaza Mayor de Las Rozas. La
# posición de quien busca no se manda (privacidad.html).
SOL = (40.4168, -3.7038)

MAXIMO_DIRECCIONES = 3

TIPOS_DE_VIA = (
    "calle", "avenida", "plaza", "paseo", "glorieta", "ronda", "camino", "carretera",
    "travesia", "travesía", "costanilla", "cuesta", "pasaje", "callejon", "callejón",
)

# Lo escrito con número cambia poco; una hora evita repedir mientras se
# borra y se reescribe. Acotada: cada consulta distinta es una entrada.
SEGUNDOS_VALIDEZ = 3600
MAXIMO_EN_CACHE = 500
_cache = {}  # texto normalizado -> (instante, direcciones)


def variantes(texto):
    """
    Las formas de preguntar a CartoCiudad. Tal cual, por si ya trae el
    municipio («mayor 5, alcalá de henares»); con «, Madrid», porque sin
    municipio busca en toda España; y con «calle» delante, porque «gran via
    28, madrid» no da ningún portal y «calle gran via 28, madrid» sí.
    """
    formas = [texto]
    if "," not in texto:
        formas.append(f"{texto}, madrid")
        if not texto.lower().startswith(TIPOS_DE_VIA):
            formas.append(f"calle {texto}, madrid")
    return formas


def numero_escrito(texto):
    """El número de portal: el último antes de la coma del municipio."""
    numeros = re.findall(r"\d+", texto.split(",")[0])
    return int(numeros[-1]) if numeros else None


def portales_de(candidatos, numero):
    """
    De los candidatos de todas las variantes, los portales de la Comunidad
    de Madrid con el número escrito, sin repetir y de más cerca a más lejos
    de Sol. Pura, para probarla sin red.
    """
    vistos = set()
    portales = []
    for candidato in candidatos:
        if (
            candidato.get("type") != "portal"
            or candidato.get("province") != "Madrid"
            or candidato.get("portalNumber") != numero
            or candidato.get("address") in vistos
        ):
            continue
        vistos.add(candidato["address"])
        # «CALLE GRAN VIA 28, Madrid»: la calle y el número delante de la
        # coma; el municipio va aparte, como el barrio de los lugares.
        calle = candidato["address"].split(",")[0]
        portales.append({
            "nombre": titular(calle),
            "zona": candidato.get("muni"),
            "lat": round(candidato["lat"], DECIMALES_COORDENADAS),
            "lon": round(candidato["lng"], DECIMALES_COORDENADAS),
        })
    # El número justo antes que sus variantes («28» antes que «28 B»), y luego
    # por cercanía a Sol. 0,76: un grado de longitud en Madrid mide eso de
    # uno de latitud.
    portales.sort(key=lambda p: (
        not p["nombre"].endswith(f" {numero}"),
        (p["lat"] - SOL[0]) ** 2 + ((p["lon"] - SOL[1]) * 0.76) ** 2,
    ))
    return portales[:MAXIMO_DIRECCIONES]


@router.get("/direcciones")
def direcciones(respuesta: Response, q: str = Query(..., min_length=3, max_length=100)):
    """
    Portales que casan con lo escrito («alcalá 120», «calle mayor 5, alcalá
    de henares»), sacados de CartoCiudad. Solo si lleva número: sin él, el
    navegador ya tiene las calles en su lista.
    """
    # Lo buscado y la ruta son de quien pregunta: ni el navegador ni el CDN
    # deben guardarlos (auditoría de seguridad, hallazgo 22).
    respuesta.headers["Cache-Control"] = "no-store"
    texto = " ".join(q.split())
    numero = numero_escrito(texto)
    if numero is None:
        raise HTTPException(status_code=422, detail="Falta el número de portal")

    clave = texto.lower()
    guardado = _cache.get(clave)
    if guardado and time.time() - guardado[0] < SEGUNDOS_VALIDEZ:
        return {"direcciones": guardado[1]}

    respuestas = en_paralelo(*[lambda forma=forma: buscar_candidatos(forma) for forma in variantes(texto)])
    resultado = portales_de([c for lista in respuestas for c in lista], numero)

    if len(_cache) >= MAXIMO_EN_CACHE:
        _cache.clear()
    _cache[clave] = (time.time(), resultado)
    return {"direcciones": resultado}

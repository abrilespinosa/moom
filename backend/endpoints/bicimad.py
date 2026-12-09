"""
BiciMAD: las estaciones con bicis y anclajes libres, para la capa del mapa.
"""

from fastapi import APIRouter, HTTPException, Response

from backend.bicimad_client import obtener_catalogo, obtener_disponibilidad
from backend.comun import en_paralelo
from backend.gtfs_loader import DECIMALES_COORDENADAS

router = APIRouter()


def estaciones_bicimad(catalogo, disponibilidad):
    """
    Une el catálogo y la disponibilidad de BiciMAD por station_id y se queda
    con lo que pinta el mapa. Pura, para poder probarla sin red.

    Una estación sin fila de disponibilidad sale con bicis y anclajes a None:
    «no se sabe» no es lo mismo que «hay 0», y quien llega a una base vacía
    por creerse un dato inventado pierde el viaje.
    """
    estado_por_id = {e["station_id"]: e for e in disponibilidad}
    estaciones = []

    for estacion in catalogo:
        estado = estado_por_id.get(estacion["station_id"], {})
        estaciones.append({
            "id": estacion["station_id"],
            "nombre": estacion.get("name", ""),
            "lat": round(estacion["lat"], DECIMALES_COORDENADAS),
            "lon": round(estacion["lon"], DECIMALES_COORDENADAS),
            "bicis": estado.get("num_bikes_available"),
            "anclajes": estado.get("num_docks_available"),
            # Por separado porque la API lo distingue: una base puede dejar
            # coger bicis y no admitir devoluciones. Las 13 fuera de servicio
            # del 7-12-2026 tenían las dos a False.
            "alquila": bool(estado.get("is_installed") and estado.get("is_renting")),
            "devuelve": bool(estado.get("is_installed") and estado.get("is_returning")),
            # Parking Recoletos (9-12-2026): sin anclajes, así que «0 anclajes
            # libres» se leía como base llena cuando no tiene ni uno.
            "virtual": bool(estacion.get("is_virtual_station")),
            # Última vez que la estación dio dato propio (epoch). La virtual
            # trae 0, que no es 1970 sino «no lo dice»: va como None.
            "reportado": estado.get("last_reported") or None,
        })

    return estaciones


@router.get("/bicimad")
def listar_estaciones_bicimad(respuesta: Response):
    """
    Las estaciones de BiciMAD con sus bicis y anclajes libres, para el mapa.

    Ejemplo de uso: GET /bicimad

    "actualizado" es la fecha del feed (epoch), que es la que avanza: el
    last_reported de cada estación llevaba horas fijo al medirlo.
    """
    catalogo, disponibilidad = en_paralelo(obtener_catalogo, obtener_disponibilidad)

    # Un JSON que no es GBFS (sin "data", o un error con forma de JSON) es un
    # fallo del proveedor como un timeout: 503 y no el 500 de un KeyError.
    # El no-JSON ya llega como 503, porque el JSONDecodeError de requests es
    # un RequestException.
    try:
        estaciones = estaciones_bicimad(
            catalogo["data"]["stations"], disponibilidad["data"]["stations"]
        )
    except (KeyError, TypeError) as error:
        raise HTTPException(503, "BiciMAD ha respondido con un formato inesperado") from error

    # Lo mismo que la caché del servidor: nadie gana pidiéndolo más a menudo.
    respuesta.headers["Cache-Control"] = "public, max-age=30"

    return {"actualizado": disponibilidad.get("last_updated"), "estaciones": estaciones}

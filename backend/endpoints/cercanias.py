"""
Cercanías: los trenes de una estación, con horario y directo de Renfe.
"""

import time

from fastapi import APIRouter, HTTPException

from backend.comun import en_paralelo, LINEAS_POR_ID, PARADAS_POR_ID
from backend.renfe_client import (
    obtener_actualizaciones,
    obtener_horario,
    obtener_posiciones,
)

router = APIRouter()


# --- CERCANÍAS ---
#
# El horario dice qué trenes pasan por cada estación; el directo de Renfe, si
# van con retraso, si se han cancelado y dónde están. Se cruzan por trip_id,
# que es el mismo en los dos (ver scripts/precalcular_cercanias.py).

# Cuánto hacia delante se miran trenes, y cuánto hacia atrás: un tren con 53
# minutos de retraso (se vio el 5-12) sigue por llegar aunque su hora del
# horario ya haya pasado.
VENTANA_CERCANIAS = 90 * 60
MAXIMO_TRENES_CERCANIAS = 10

# Se construye una vez por cada horario descargado, no en cada petición.
_indice_horario = (None, {})


def _pasos_por_estacion(horario):
    """estación -> [(hora programada, trip_id)], ordenado por hora."""
    global _indice_horario
    if _indice_horario[0] is not horario:
        indice = {}
        for viaje, datos in horario["viajes"].items():
            # Sin la última parada: es donde el tren acaba, y en el panel de
            # Atocha no pinta nada un tren al que nadie se puede subir.
            for estacion, hora in datos["p"][:-1]:
                indice.setdefault(estacion, []).append((hora, viaje))
        for pasos in indice.values():
            pasos.sort()
        _indice_horario = (horario, indice)
    return _indice_horario[1]


def _no_para_en(actualizacion, estacion):
    """El directo marca a veces una parada como suprimida en un tren que sí circula."""
    codigo = estacion.removeprefix("cer_")
    return any(
        paso.get("stopId") == codigo and paso.get("scheduleRelationship") == "SKIPPED"
        for paso in actualizacion.get("stopTimeUpdate", [])
    )


def retraso_de(actualizacion):
    """
    En segundos, o None si el directo no lo dice.

    Renfe trae el retraso del viaje entero en "delay", y casi siempre una sola
    parada en stopTimeUpdate. Se usa el del viaje para todas las estaciones
    que le quedan, como hace la app oficial.
    """
    if "delay" in actualizacion:
        return actualizacion["delay"]
    for paso in actualizacion.get("stopTimeUpdate", []):
        if "delay" in paso.get("arrival", {}):
            return paso["arrival"]["delay"]
    return None


def trenes_en_estacion(estacion, horario, actualizaciones, posiciones, ahora):
    """
    Los próximos trenes de una estación, del más cercano al más lejano.

    Cada tren lleva un "estado":
      - "en_vivo": el directo lo confirma; "estimada" es la hora con el retraso.
      - "programado": no hay dato en vivo (2 de 53 en la medición). Se enseña
        igual, avisando, porque esconderlo sería peor si sí viene.
      - "cancelado" / "no_para": el tren no viene, o pasa sin parar aquí. Se
        enseñan para que quien lo espera sepa que no tiene que esperarlo.
    """
    directo = {
        e["tripUpdate"]["trip"]["tripId"]: e["tripUpdate"]
        for e in actualizaciones.get("entity", [])
        if "tripUpdate" in e
    }
    donde = {
        e["vehicle"]["trip"]["tripId"]: e["vehicle"]["position"]
        for e in posiciones.get("entity", [])
        if "position" in e.get("vehicle", {})
    }

    trenes = []
    for programada, viaje in _pasos_por_estacion(horario).get(estacion, []):
        if programada < ahora - VENTANA_CERCANIAS:
            continue
        if programada > ahora + VENTANA_CERCANIAS:
            break

        datos = horario["viajes"][viaje]
        linea = LINEAS_POR_ID.get(datos["l"], {})
        actualizacion = directo.get(viaje)
        retraso = retraso_de(actualizacion) if actualizacion else None

        if actualizacion and actualizacion["trip"].get("scheduleRelationship") == "CANCELED":
            estado = "cancelado"
        elif actualizacion and _no_para_en(actualizacion, estacion):
            estado = "no_para"
        elif retraso is not None:
            estado = "en_vivo"
        else:
            estado = "programado"

        estimada = programada + retraso if estado == "en_vivo" else None
        # Lo que ya ha pasado sobra. Sin dato en vivo, solo se sabe por la
        # hora del horario; con él, por la estimada, con medio minuto de
        # margen para el que está entrando en el andén.
        if (estimada if estimada is not None else programada) < ahora - 30:
            continue

        posicion = donde.get(viaje) if estado == "en_vivo" else None
        trenes.append(
            {
                "viaje": viaje,
                "linea": datos["l"],
                "numero": linea.get("numero"),
                "color": linea.get("color"),
                "colorTexto": linea.get("colorTexto"),
                "destino": PARADAS_POR_ID.get(datos["p"][-1][0], {}).get("nombre"),
                "estado": estado,
                "programada": programada,
                "estimada": estimada,
                # En minutos: Renfe los da siempre redondos, y el panel dice
                # "Retraso de 5 min".
                "retraso": round(retraso / 60) if estado == "en_vivo" else None,
                "posicion": (
                    {"lat": posicion["latitude"], "lon": posicion["longitude"]}
                    if posicion
                    else None
                ),
            }
        )

    trenes.sort(key=lambda tren: tren["estimada"] or tren["programada"])
    return trenes[:MAXIMO_TRENES_CERCANIAS]


@router.get("/cercanias/estacion/{cod_estacion}")
def llegadas_cercanias(cod_estacion: str):
    """
    Próximos trenes de una estación de Cercanías, con su retraso y su posición.

    Ejemplo de uso: GET /cercanias/estacion/cer_18000   (Atocha)

    Una sola respuesta para el panel y para el mapa: las posiciones salen del
    mismo feed que ya se ha bajado, así que pedirlas aparte (como en Metro,
    donde cada cosa es una llamada distinta al CRTM) solo duplicaría sondeos.
    """
    estacion = PARADAS_POR_ID.get(cod_estacion)
    if estacion is None or estacion["fuente"] != "CERCANIAS":
        raise HTTPException(status_code=404, detail="Estación de Cercanías desconocida")

    horario, actualizaciones, posiciones = en_paralelo(
        obtener_horario, obtener_actualizaciones, obtener_posiciones
    )
    ahora = int(time.time())

    respuesta = {"estacion": estacion["nombre"], "codStop": cod_estacion, "ahora": ahora}

    # Si la tarea de cada madrugada lleva días sin funcionar, el horario no
    # cubre ya el momento actual. Mejor decirlo que enseñar trenes que quizá
    # no pasen: es el caso de las obras de última hora.
    if ahora > horario.get("hasta", 0):
        return {**respuesta, "horarioDisponible": False, "trenes": []}

    return {
        **respuesta,
        "horarioDisponible": True,
        "trenes": trenes_en_estacion(cod_estacion, horario, actualizaciones, posiciones, ahora),
    }

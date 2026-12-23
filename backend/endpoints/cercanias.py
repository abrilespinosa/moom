"""
Cercanías: los trenes de una estación, con horario y directo de Renfe.
"""

import re
import time

import requests
from fastapi import APIRouter, HTTPException, Response

from backend.comun import (
    en_paralelo,
    estaciones_citadas,
    LINEAS,
    LINEAS_POR_ID,
    LINEAS_POR_PARADA,
    PARADAS_POR_ID,
    plano,
)
from backend.renfe_client import (
    obtener_actualizaciones,
    obtener_avisos,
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


# --- AVISOS DE RENFE ---
#
# alerts.json trae los avisos de toda España, ya ligados a su línea (routeId)
# o a su estación (stopId): no hay que adivinarlos del texto como en la EMT.
# El 9-12-2026 eran 68, 15 de Madrid: 3 de línea (una avería en la C5, obras
# en la C9) y 12 de estación, casi todos ascensores fuera de servicio.
# Ninguno traía fecha de fin, y todos venían solo en español.

# 10T0047C5 → C5. El final es el número de línea; el medio, el sentido o el
# ramal, y hay ramales que el horario no tiene (10T0047C5 no está entre los
# sentidos guardados), así que no se puede buscar el routeId entero.
_LINEA_DE_RUTA = re.compile(r"^10T\d{4}(C\w+)$")
# «#MadC5 Debido a…»: la etiqueta de Twitter de Renfe, ruido en un panel.
_ETIQUETA = re.compile(r"^#\S+\s*")

NUMEROS_CERCANIAS = {l["numero"] for l in LINEAS if l["fuente"] == "CERCANIAS"}


def avisos_de_madrid(entidades, estaciones, numeros, ahora):
    """
    Los avisos de Renfe que tocan Madrid, ya limpios. Pura, para probarla sin red.

    Cada uno lleva sus líneas (números, «C5») y sus estaciones (ids «cer_»).
    Un aviso de línea es el que tiene alguna línea; los de estación (los
    ascensores) solo tienen estación. Los que ya han terminado se descartan
    y los que aún no empiezan salen como «programada».
    """
    avisos = []
    for entidad in entidades:
        aviso = entidad.get("alert") or {}
        afectados = aviso.get("informedEntity") or []

        lineas = set()
        for afectado in afectados:
            encaje = _LINEA_DE_RUTA.match(afectado.get("routeId", ""))
            if encaje and encaje.group(1) in numeros:
                lineas.add(encaje.group(1))
        paradas = {f"cer_{a['stopId']}" for a in afectados if "stopId" in a} & estaciones
        if not lineas and not paradas:
            continue

        periodo = (aviso.get("activePeriod") or [{}])[0]
        desde = int(periodo.get("start") or 0)
        hasta = int(periodo.get("end") or 0) or None
        if hasta is not None and hasta <= ahora:
            continue

        traducciones = (aviso.get("descriptionText") or {}).get("translation") or []
        texto = next((x["text"] for x in traducciones if x.get("language") == "es"), None)
        if texto is None and traducciones:
            texto = traducciones[0].get("text")
        if not texto:
            continue

        avisos.append({
            "id": entidad.get("id"),
            "texto": _ETIQUETA.sub("", texto.strip()),
            "lineas": sorted(lineas),
            "estaciones": sorted(paradas),
            "estado": "programada" if desde > ahora else "en_curso",
            "desde": desde or None,
            "hasta": hasta,
        })

    # Primero los de línea, que son los que cambian un viaje entero.
    avisos.sort(key=lambda a: (not a["lineas"], -(a["desde"] or 0)))
    return avisos


# Lo que dice que no hay trenes.
_SUSPENDIDO = re.compile(r"suspen|interrum|interrup|cortad|sin servicio|no circulan", re.I)
# Lo que dice que el corte no es entero: ya ha pasado, es solo un retraso, un
# sentido, unos trenes o unas horas. Ninguno se puede quitar de la red tal cual.
_CON_MATICES = re.compile(
    r"restablec|reanud|normaliz|finaliz|demora|retras|sentido|algun[oa]s|parcial|noche|fines? de semana|\d{1,2}[:.]\d{2}", re.I
)


def _nombres_de(estacion):
    """Renfe escribe «Atocha», «Chamartín» o «Villalba»; el volcado, el nombre entero."""
    nombre = plano(PARADAS_POR_ID[estacion]["nombre"])
    return {nombre, re.sub(r" (cercanias|clara campoamor|p v|de guadarrama)$", "", nombre)}


def cortes_de_renfe(aviso):
    """
    Los tramos sin servicio de un aviso, uno por línea: [{linea, desde, hasta}].

    Como corte_de_metro(): solo si se entiende del todo, y en la duda ninguno.
    Tiene que haber UNA frase que hable de suspender y diga «entre…», y sus
    estaciones, estar en la línea en ese mismo orden (a veces nombra también
    las de en medio: «entre Cercedilla-Puerto de Navacerrada-Los Cotos»).
    """
    if _CON_MATICES.search(aviso["texto"]):
        return []
    frases = [f for f in re.split(r"\.\s|[\r\n]+", aviso["texto"]) if _SUSPENDIDO.search(f) and re.search(r"\bentre\b", f, re.I)]
    if len(frases) != 1:
        return []
    trozos = re.split(r"\bentre\b", frases[0], flags=re.I)
    if len(trozos) != 2:
        return []

    cortes = []
    for linea in LINEAS:
        if linea["fuente"] != "CERCANIAS" or linea["numero"] not in aviso["lineas"]:
            continue
        recorridos = [s["paradas"] for s in linea["sentidos"]]
        estaciones = {e for paradas in recorridos for e in paradas if e in PARADAS_POR_ID}
        citadas = estaciones_citadas(trozos[1], {e: _nombres_de(e) for e in estaciones})
        if len(citadas) >= 2 and any([e for e in paradas if e in citadas] == citadas for paradas in recorridos):
            cortes.append({"linea": linea["id"], "desde": citadas[0], "hasta": citadas[-1]})
    return cortes


def _avisos_actuales():
    estaciones = {i for i, p in PARADAS_POR_ID.items() if p["fuente"] == "CERCANIAS"}
    return avisos_de_madrid(
        obtener_avisos().get("entity", []), estaciones, NUMEROS_CERCANIAS, int(time.time())
    )


def avisos_de_la_estacion(avisos, cod_estacion):
    """Los de sus líneas y los suyos propios (sus ascensores)."""
    numeros = {
        LINEAS_POR_ID[i]["numero"] for i in LINEAS_POR_PARADA.get(cod_estacion, []) if i in LINEAS_POR_ID
    }
    return [a for a in avisos if cod_estacion in a["estaciones"] or numeros & set(a["lineas"])]


@router.get("/cercanias/avisos")
def listar_avisos_cercanias(respuesta: Response):
    """
    Los avisos de Renfe de Cercanías Madrid: de línea y de estación.

    Ejemplo de uso: GET /cercanias/avisos

    "cortes" son los tramos sin servicio que evita el planificador (los manda
    el navegador en `tramos`, ver /ruta).
    """
    respuesta.headers["Cache-Control"] = "public, max-age=60"
    return {"avisos": [{**aviso, "cortes": cortes_de_renfe(aviso)} for aviso in _avisos_actuales()]}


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

    # Aparte de en_paralelo y con su propio try: sin avisos la estación sigue
    # sirviendo, y que falle alerts.json no debe dejar a nadie sin trenes.
    try:
        respuesta["avisos"] = avisos_de_la_estacion(_avisos_actuales(), cod_estacion)
    except (requests.RequestException, KeyError, TypeError, ValueError) as error:
        print("Avisos de Renfe no disponibles:", error, flush=True)
        respuesta["avisos"] = []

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

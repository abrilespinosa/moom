"""
Cercanías: el cruce del horario con el directo de Renfe.

Sin red: el horario y el directo son de mentira, con la forma de los reales
(ver backend/renfe_client.py). Cada caso se comprobó rompiendo a propósito la
lógica que vigila.
"""

import pytest
from fastapi.testclient import TestClient

from backend.endpoints import cercanias
from backend.endpoints.cercanias import trenes_en_estacion
from backend.main import app

AHORA = 1_800_000_000
ATOCHA, LAGUNA, FINAL = "cer_18000", "cer_18002", "cer_18004"


def _horario(*viajes):
    """Cada viaje: (trip_id, hora en Atocha relativa a AHORA)."""
    return {
        "hasta": AHORA + 86_400,
        "viajes": {
            viaje: {
                "l": "CERCANIAS-C3",
                "p": [[ATOCHA, AHORA + minutos * 60], [LAGUNA, AHORA + minutos * 60 + 180], [FINAL, AHORA + minutos * 60 + 600]],
            }
            for viaje, minutos in viajes
        },
    }


def _directo(*actualizaciones):
    return {"entity": [{"tripUpdate": a} for a in actualizaciones]}


def _con_retraso(viaje, segundos):
    return {"trip": {"tripId": viaje, "scheduleRelationship": "SCHEDULED"}, "delay": segundos}


def _trenes(horario, directo, posiciones=None, estacion=ATOCHA):
    return trenes_en_estacion(estacion, horario, directo, posiciones or {"entity": []}, AHORA)


def test_el_retraso_mueve_la_hora_y_se_da_en_minutos():
    (tren,) = _trenes(_horario(("A", 10)), _directo(_con_retraso("A", 300)))

    assert tren["estado"] == "en_vivo"
    assert tren["programada"] == AHORA + 600
    assert tren["estimada"] == AHORA + 900
    assert tren["retraso"] == 5
    assert tren["numero"] == "C3"
    assert tren["destino"]  # el nombre de la última estación del viaje


def test_un_tren_retrasado_sigue_saliendo_aunque_su_hora_haya_pasado():
    """Se vieron 53 min de retraso: la hora del horario no basta para descartarlo."""
    trenes = _trenes(_horario(("A", -20)), _directo(_con_retraso("A", 30 * 60)))

    assert [t["viaje"] for t in trenes] == ["A"]
    assert trenes[0]["estimada"] == AHORA + 600


def test_sin_dato_en_vivo_sale_como_programado_y_solo_si_no_ha_pasado():
    trenes = _trenes(_horario(("pasado", -5), ("futuro", 8)), _directo())

    assert [(t["viaje"], t["estado"], t["estimada"]) for t in trenes] == [("futuro", "programado", None)]


def test_cancelados_y_paradas_suprimidas_se_ensenan_marcados():
    cancelado = {"trip": {"tripId": "C", "scheduleRelationship": "CANCELED"}}
    sin_parada = {
        **_con_retraso("S", 0),
        "stopTimeUpdate": [{"stopId": "18000", "scheduleRelationship": "SKIPPED"}],
    }
    trenes = _trenes(_horario(("C", 5), ("S", 7)), _directo(cancelado, sin_parada))

    assert {t["viaje"]: t["estado"] for t in trenes} == {"C": "cancelado", "S": "no_para"}
    assert all(t["estimada"] is None for t in trenes)


def test_se_ordenan_por_la_hora_estimada_y_no_por_la_del_horario():
    trenes = _trenes(_horario(("tarde", 5), ("puntual", 8)), _directo(_con_retraso("tarde", 600), _con_retraso("puntual", 0)))

    assert [t["viaje"] for t in trenes] == ["puntual", "tarde"]


def test_la_estacion_donde_acaba_el_tren_no_lo_lista():
    """Nadie se sube en Atocha a un tren que termina en Atocha."""
    assert _trenes(_horario(("A", 10)), _directo(), estacion=FINAL) == []


def test_la_posicion_sale_del_mismo_viaje():
    posiciones = {"entity": [{"vehicle": {"trip": {"tripId": "A"}, "position": {"latitude": 40.4, "longitude": -3.7}}}]}
    (tren,) = _trenes(_horario(("A", 10)), _directo(_con_retraso("A", 0)), posiciones)

    assert tren["posicion"] == {"lat": 40.4, "lon": -3.7}


def test_el_endpoint_solo_acepta_estaciones_de_cercanias():
    cliente = TestClient(app)

    assert cliente.get("/cercanias/estacion/72").status_code == 404
    assert cliente.get("/cercanias/estacion/est_4_323").status_code == 404


def test_un_horario_caducado_no_ensena_trenes(monkeypatch):
    """Si la tarea diaria deja de funcionar, mejor decirlo que enseñar trenes de anteayer."""
    caducado = {**_horario(("A", 10)), "hasta": 0}
    monkeypatch.setattr(cercanias, "obtener_horario", lambda: caducado)
    monkeypatch.setattr(cercanias, "obtener_actualizaciones", lambda: _directo())
    monkeypatch.setattr(cercanias, "obtener_posiciones", lambda: {"entity": []})
    monkeypatch.setattr(cercanias, "obtener_avisos", lambda: {"entity": []})

    respuesta = TestClient(app).get(f"/cercanias/estacion/{ATOCHA}").json()

    assert respuesta["horarioDisponible"] is False
    assert respuesta["trenes"] == []


# --- Avisos de Renfe ---


def _aviso(id_, texto, rutas=(), paradas=(), desde=AHORA - 3600, hasta=None):
    periodo = {"start": str(desde)}
    if hasta:
        periodo["end"] = str(hasta)
    return {"id": id_, "alert": {
        "activePeriod": [periodo],
        "informedEntity": [{"routeId": r} for r in rutas] + [{"stopId": p} for p in paradas],
        "descriptionText": {"translation": [{"text": texto, "language": "es"}]},
    }}


AVISOS = [
    # Un ramal que el horario no tiene (10T0047C5): cuenta por su final, C5.
    _aviso("AVISO_1", "#MadC5 Avería entre Villaverde Alto y Atocha.", rutas=["10T0047C5", "10T0017C5"]),
    _aviso("INFO_2", "Ascensor de Nuevos Ministerios fuera de servicio.", paradas=["18002"]),
    # De Bilbao: ni su ruta ni su parada son de Madrid.
    _aviso("AVISO_3", "Obras en Bilbao.", rutas=["20T0001C1"], paradas=["13200"]),
    _aviso("AVISO_4", "Ya pasó.", rutas=["10T0001C1"], hasta=AHORA - 60),
    _aviso("AVISO_5", "Mañana.", rutas=["10T0001C1"], desde=AHORA + 3600),
]


def test_los_avisos_de_madrid_salen_limpios_y_ligados():
    avisos = cercanias.avisos_de_madrid(AVISOS, {"cer_18002", "cer_18000"}, {"C1", "C5"}, AHORA)
    por_id = {a["id"]: a for a in avisos}

    assert set(por_id) == {"AVISO_1", "INFO_2", "AVISO_5"}
    assert por_id["AVISO_1"]["lineas"] == ["C5"]
    # Sin la etiqueta de Twitter de Renfe.
    assert por_id["AVISO_1"]["texto"] == "Avería entre Villaverde Alto y Atocha."
    assert por_id["INFO_2"] == {**por_id["INFO_2"], "lineas": [], "estaciones": ["cer_18002"]}
    assert por_id["AVISO_5"]["estado"] == "programada"
    # Los de línea primero: cambian un viaje entero, un ascensor no.
    assert avisos[-1]["id"] == "INFO_2"


def test_la_estacion_trae_los_avisos_de_sus_lineas_y_los_suyos(monkeypatch):
    avisos = cercanias.avisos_de_madrid(AVISOS, {"cer_18002"}, {"C1", "C5"}, AHORA)
    # Atocha es de la C5 y no de la C1: le toca la avería, ni el aviso de la C1
    # ni el ascensor de otra estación.
    assert [a["id"] for a in cercanias.avisos_de_la_estacion(avisos, ATOCHA)] == ["AVISO_1"]
    assert "INFO_2" in [a["id"] for a in cercanias.avisos_de_la_estacion(avisos, LAGUNA)]


def test_sin_avisos_de_renfe_la_estacion_sigue_dando_trenes(monkeypatch):
    def caido():
        raise cercanias.requests.ConnectionError("alerts.json no responde")

    monkeypatch.setattr(cercanias, "obtener_horario", lambda: _horario(("T1", 300)))
    monkeypatch.setattr(cercanias, "obtener_actualizaciones", lambda: _directo())
    monkeypatch.setattr(cercanias, "obtener_posiciones", lambda: {"entity": []})
    monkeypatch.setattr(cercanias, "obtener_avisos", caido)

    respuesta = TestClient(app).get(f"/cercanias/estacion/{ATOCHA}")
    assert respuesta.status_code == 200
    assert respuesta.json()["avisos"] == []


C9 = "Por obras, se encuentra suspendido el servicio de trenes entre las estaciones de Cercedilla-Puerto de Navacerrada-Los Cotos. Se ha establecido un servicio de autobuses."


@pytest.mark.parametrize("lineas, texto, tramos", [
    # El único corte real de Madrid el 2026-12-23: nombra también la de en medio.
    (["C9"], C9, [("C9", "Cercedilla", "Los Cotos")]),
    # Un túnel compartido corta varias líneas, y Renfe acorta los nombres.
    (["C3", "C4a"], "Interrumpida la circulación entre Atocha y Chamartín.",
     [("C3", "Atocha Cercanías", "Chamartín-Clara Campoamor"), ("C4a", "Atocha Cercanías", "Chamartín-Clara Campoamor")]),
    # En la duda, no se corta nada.
    (["C9"], C9 + " Servicio restablecido.", []),
    (["C3"], "Demoras por interrupción de la señalización entre Atocha y Chamartín.", []),
    (["C3"], "Suspendido el servicio entre Atocha y Chamartín a partir de las 23:00.", []),
    (["C3"], "Suspendido el servicio entre Atocha y Chamartín en sentido norte.", []),
    (["C3"], "Los trenes circulan entre Atocha y Chamartín. Suspendido el resto de la línea.", []),
    (["C9"], "Suspendido el servicio entre Cercedilla y Atocha.", []),
    (["C5"], C9, []),
])
def test_solo_se_corta_en_cercanias_lo_que_se_entiende(lineas, texto, tramos):
    nombre = lambda id_: cercanias.PARADAS_POR_ID[id_]["nombre"]
    cortes = cercanias.cortes_de_renfe({"lineas": lineas, "texto": texto})
    assert [(c["linea"].removeprefix("CERCANIAS-"), nombre(c["desde"]), nombre(c["hasta"])) for c in cortes] == tramos

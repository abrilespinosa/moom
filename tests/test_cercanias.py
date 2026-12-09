"""
Cercanías: el cruce del horario con el directo de Renfe.

Sin red: el horario y el directo son de mentira, con la forma de los reales
(ver backend/renfe_client.py). Cada caso se comprobó rompiendo a propósito la
lógica que vigila.
"""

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

    respuesta = TestClient(app).get(f"/cercanias/estacion/{ATOCHA}").json()

    assert respuesta["horarioDisponible"] is False
    assert respuesta["trenes"] == []

"""
El endpoint /ruta del planificador multimodal. Sin red: el horario de
Cercanías, los tiempos en vivo del CRTM y los retrasos de Renfe se
sustituyen por datos de mentira.
"""

import datetime
import time

import pytest
from fastapi.testclient import TestClient

from backend import main

cliente = TestClient(main.app)


def _ahora_en_madrid():
    # Sin tzdata en el entorno de los tests no se puede preguntar a zoneinfo:
    # en diciembre Madrid va una hora por delante de UTC.
    madrid = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
    return madrid.date().isoformat(), madrid.hour * 3600 + madrid.minute * 60 + madrid.second


@pytest.fixture
def sin_red(monkeypatch):
    llamadas = []
    monkeypatch.setattr(main, "obtener_horario", lambda: {"generado": "prueba", "hasta": 0, "viajes": {}})
    monkeypatch.setattr(main, "obtener_actualizaciones", lambda: {"entity": []})

    def tiempos(cod):
        llamadas.append(cod)
        return []

    monkeypatch.setattr(main, "obtener_tiempos_espera", tiempos)
    return llamadas


@pytest.mark.parametrize("origen", ["no_existe", "72"])  # inventada y de autobús
def test_solo_estaciones_de_las_tres_redes(origen, sin_red):
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": origen, "destino": "est_90_58", "fecha": fecha, "segundos": segundos})
    assert r.status_code == 404
    assert not sin_red


@pytest.mark.parametrize("fecha, segundos", [("8-12-2026", 3600), ("2026-12-08", -1), ("2026-12-08", 999999)])
def test_fecha_y_segundos_se_validan(fecha, segundos, sin_red):
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos})
    assert r.status_code == 422


def test_una_ruta_de_metro_con_su_tren_en_vivo(monkeypatch, sin_red):
    # Sol -> Pinar de Chamartín por la 1. El CRTM dice que pasa uno hacia
    # Pinar de Chamartín dentro de 30 s: la ruta sale en vivo, no aproximada.
    fecha, segundos = _ahora_en_madrid()
    dentro_de_30 = datetime.datetime.fromtimestamp(time.time() + 30, datetime.timezone.utc).isoformat()
    monkeypatch.setattr(main, "obtener_tiempos_espera", lambda cod: [{
        "line": {"codLine": "4__1___"},
        "destination": "PINAR DE CHAMARTIN",
        "destinationStop": {"codStop": "4_263"},
        "time": dentro_de_30,
    }])
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos})
    if 1.5 * 3600 <= segundos <= 6 * 3600:
        pytest.skip("Metro cerrado a esta hora")
    directa = r.json()["rutas"][0]
    tren = directa["pasos"][-1]
    assert tren["linea"]["numero"] == "1" and tren["enVivo"] and not directa["aproximada"]
    assert r.json()["cercanias"] is False  # el horario de mentira está caducado


def test_si_el_crtm_no_contesta_la_ruta_sale_aproximada(monkeypatch, sin_red):
    fecha, segundos = _ahora_en_madrid()
    if 1.5 * 3600 <= segundos <= 6 * 3600:
        pytest.skip("Metro cerrado a esta hora")

    def caido(cod):
        raise main.requests.ConnectionError("sin red")

    monkeypatch.setattr(main, "obtener_tiempos_espera", caido)
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos})
    assert r.status_code == 200 and r.json()["rutas"][0]["aproximada"]

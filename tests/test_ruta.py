"""
El endpoint /ruta del planificador multimodal. Sin red: el horario de
Cercanías, los tiempos en vivo del CRTM y los retrasos de Renfe se
sustituyen por datos de mentira.
"""

import datetime
import time

import pytest
from fastapi.testclient import TestClient

import requests

from backend.comun import PARADAS_POR_ID
from backend.endpoints import ruta
from backend.main import app

cliente = TestClient(app)


def _ahora_en_madrid():
    # Sin tzdata en el entorno de los tests no se puede preguntar a zoneinfo:
    # en diciembre Madrid va una hora por delante de UTC.
    madrid = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
    return madrid.date().isoformat(), madrid.hour * 3600 + madrid.minute * 60 + madrid.second


@pytest.fixture
def sin_red(monkeypatch):
    llamadas = []
    monkeypatch.setattr(ruta, "obtener_horario", lambda: {"generado": "prueba", "hasta": 0, "viajes": {}})
    monkeypatch.setattr(ruta, "obtener_actualizaciones", lambda: {"entity": []})

    def tiempos(cod):
        llamadas.append(cod)
        return []

    monkeypatch.setattr(ruta, "obtener_tiempos_espera", tiempos)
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
    monkeypatch.setattr(ruta, "obtener_tiempos_espera", lambda cod: [{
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
    # El recorrido va de la estación de subida a la de bajada, para el mapa.
    assert tren["recorrido"][0] == tren["desde"]["id"] and tren["recorrido"][-1] == "est_4_263"
    assert len(tren["recorrido"]) == tren["paradas"] + 1
    assert r.json()["cercanias"] is False  # el horario de mentira está caducado


def test_si_el_crtm_no_contesta_la_ruta_sale_aproximada(monkeypatch, sin_red):
    fecha, segundos = _ahora_en_madrid()
    if 1.5 * 3600 <= segundos <= 6 * 3600:
        pytest.skip("Metro cerrado a esta hora")

    def caido(cod):
        raise requests.ConnectionError("sin red")

    monkeypatch.setattr(ruta, "obtener_tiempos_espera", caido)
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos})
    assert r.status_code == 200 and r.json()["rutas"][0]["aproximada"]


def test_la_rapida_avisa_de_lo_pendiente_y_la_completa_lo_espera(monkeypatch, sin_red):
    # Un CRTM que tarda más que el plazo: la rápida no lo espera y lo dice;
    # la completa sí, y ya no queda nada pendiente.
    fecha, segundos = _ahora_en_madrid()
    if 1.5 * 3600 <= segundos <= 6 * 3600:
        pytest.skip("Metro cerrado a esta hora")
    monkeypatch.setattr(ruta, "PLAZO_EN_VIVO", 0.05)

    def lento(cod):
        time.sleep(0.3)
        return []

    monkeypatch.setattr(ruta, "obtener_tiempos_espera", lento)
    parametros = {"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos}
    assert cliente.get("/ruta", params=parametros).json()["pendientes"] is True
    assert cliente.get("/ruta", params={**parametros, "completa": "true"}).json()["pendientes"] is False


def test_las_rutas_salen_de_la_que_llega_antes_a_la_que_llega_despues(monkeypatch, sin_red):
    # El frente de Pareto va de menos trenes a más; la respuesta, por hora
    # de llegada. Con datos reales casi nunca salen dos rutas solo con Metro,
    # así que se le dan dos desordenadas.
    lenta = {"llegada": 2000, "trenes": 1, "aproximada": False, "pasos": []}
    rapida = {"llegada": 1000, "trenes": 2, "aproximada": False, "pasos": []}
    monkeypatch.setattr(ruta, "frente_de_pareto", lambda rutas: [lenta, rapida])
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "est_4_323", "destino": "est_10_23", "fecha": fecha, "segundos": segundos})
    assert [ruta["llegada"] for ruta in r.json()["rutas"]] == [1000, 2000]


def test_el_paseo_retrasa_la_salida(sin_red):
    # Con 10 minutos andando hasta Sol, ningún tren puede salir antes de que
    # llegues: el de dentro de un minuto ya no te sirve.
    fecha, segundos = _ahora_en_madrid()
    if 1.5 * 3600 <= segundos <= 6 * 3600:
        pytest.skip("Metro cerrado a esta hora")
    antes = time.time()
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha,
                                     "segundos": segundos, "andando": 600})
    tren = next(p for p in r.json()["rutas"][0]["pasos"] if p["tipo"] == "tren")
    assert tren["salida"] >= antes + 600


def test_el_paseo_se_valida(sin_red):
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha,
                                     "segundos": segundos, "andando": -1})
    assert r.status_code == 422


def test_con_la_1_cerrada_no_se_va_por_la_1(sin_red):
    # Sol -> Pinar de Chamartín es la 1 de punta a punta. Cerrada, hay que
    # dar la vuelta por otras.
    fecha, segundos = _ahora_en_madrid()
    if 1.5 * 3600 <= segundos <= 6 * 3600:
        pytest.skip("Metro cerrado a esta hora")
    params = {"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos}
    lineas = lambda r: {p["linea"]["id"] for ruta in r.json()["rutas"] for p in ruta["pasos"] if p["tipo"] == "tren"}
    assert "METRO-4__1___" in lineas(cliente.get("/ruta", params=params))
    cerrada = cliente.get("/ruta", params={**params, "cerradas": "METRO-4__1___"})
    assert cerrada.json()["rutas"] and "METRO-4__1___" not in lineas(cerrada)


def test_una_estacion_tachada_no_sale_en_ninguna_ruta(sin_red):
    # Bilbao está en la 1 entre Sol y Pinar de Chamartín. Se busca por nombre
    # para no depender del id.
    fecha, segundos = _ahora_en_madrid()
    if 1.5 * 3600 <= segundos <= 6 * 3600:
        pytest.skip("Metro cerrado a esta hora")
    bilbao = next(i for i, p in PARADAS_POR_ID.items() if p["nombre"] == "Bilbao" and p["fuente"] == "METRO")
    params = {"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos,
              "tachadas": bilbao}
    for modo in ("corte", "paso"):
        r = cliente.get("/ruta", params={**params, "modo_tachadas": modo})
        assert r.status_code == 200
        for ruta in r.json()["rutas"]:
            for paso in ruta["pasos"]:
                if paso["tipo"] == "tren":
                    # Ni se sube ni se baja; con "paso" el tren sigue de largo.
                    assert bilbao not in paso["recorrido"]
                    assert paso["desde"]["id"] != bilbao and paso["hasta"]["id"] != bilbao
        if modo == "corte":
            # Cortada en Bilbao, la 1 no puede llevarte de Sol a Pinar.
            directas = [ruta for ruta in r.json()["rutas"] if ruta["trenes"] == 1]
            assert not directas


def test_los_cortes_se_validan(sin_red):
    fecha, segundos = _ahora_en_madrid()
    base = {"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos}
    assert cliente.get("/ruta", params={**base, "modo_tachadas": "otro"}).status_code == 422
    assert cliente.get("/ruta", params={**base, "tachadas": "72"}).status_code == 404
    assert cliente.get("/ruta", params={**base, "cerradas": ",".join(["x"] * 101)}).status_code == 422

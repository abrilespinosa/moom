"""
Un proveedor que contesta con un 200 y otra cosa dentro: 503, y nada guardado.

Antes salía un KeyError o un ValueError, que no son RequestException y se
saltaban el manejador de main.py (auditoría del 2026-12-24).
"""

import io

import pytest
import requests
from fastapi.testclient import TestClient

from backend import emt_client, metro_client, renfe_client
from backend.endpoints import bus, ruta
from backend.main import app

cliente = TestClient(app, raise_server_exceptions=False)


def _sesion_que_da(cuerpo):
    def pedir(url, **_):
        r = requests.Response()
        r.status_code = 200
        r.url = url
        r.raw = io.BytesIO(cuerpo)
        return r

    sesion = requests.Session()
    sesion.get = sesion.post = pedir
    return sesion


@pytest.mark.parametrize("cuerpo", [b"<html>", b"{}", b"[]", b'{"stops": null, "stopTimes": null, "lines": null}'])
@pytest.mark.parametrize("direccion", [
    "/metro/parada/est_4_323", "/metro/parada/est_4_323/lineas",
    "/metro/linea/4__2___/vehiculos", "/parada/par_8_06002",
])
def test_el_crtm_con_otra_forma_da_503(direccion, cuerpo, monkeypatch):
    monkeypatch.setattr(metro_client, "_sesion", _sesion_que_da(cuerpo))
    for cache in ("_cache_info_estacion", "_cache_info_linea", "_cache_tiempos_espera"):
        monkeypatch.setattr(metro_client, cache, {})
    assert cliente.get(direccion).status_code == 503


def test_con_renfe_roto_se_planifica_sin_cercanias(monkeypatch):
    rota = _sesion_que_da(b"<html>En obras</html>")
    monkeypatch.setattr(renfe_client, "_sesion", rota)
    monkeypatch.setattr(renfe_client, "_cache", {})
    monkeypatch.setattr(ruta, "time", type("Reloj", (), {"time": staticmethod(lambda: 1796806800)}))  # 9-12-2026, 10:00
    datos = cliente.get("/ruta", params={
        "origen": "est_4_323", "destino": "est_90_58", "fecha": "2026-12-09", "segundos": 36000,
        "para": "2026-12-09T12:00"}).json()
    assert datos["rutas"] and datos["cercanias"] is False


def test_un_fallo_de_la_emt_no_se_guarda_como_que_no_hay_avisos(monkeypatch):
    monkeypatch.setattr(bus, "_cache_incidencias", None)
    monkeypatch.setattr(emt_client, "_cache_paradas", {})
    monkeypatch.setattr(emt_client, "obtener_token", lambda: "token")

    for cuerpo in (b"{}", b'{"code": "99", "data": []}'):
        monkeypatch.setattr(emt_client, "_cache_paradas", {})
        monkeypatch.setattr(emt_client, "_sesion", _sesion_que_da(cuerpo))
        assert cliente.get("/incidencias").status_code == 503

    # Sin "Incident" pero con datos sí es «no hay ninguno».
    monkeypatch.setattr(emt_client, "_cache_paradas", {})
    monkeypatch.setattr(emt_client, "_sesion", _sesion_que_da(b'{"code": "00", "data": [{"Arrive": []}]}'))
    assert cliente.get("/incidencias").json()["incidencias"] == []


def test_la_primera_fecha_del_calendario_no_revienta_la_afluencia():
    assert cliente.get("/linea/EMT-027/afluencia?fecha=0001-01-01").status_code == 400

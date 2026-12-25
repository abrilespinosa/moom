"""Los avisos de la EMT en GTFS-RT, y cómo se juntan con los de las llegadas."""

import io

import pytest
import requests
from fastapi.testclient import TestClient

from backend import emt_avisos
from backend.comun import medianoche_de_madrid, dia_de_madrid
from backend.endpoints import bus
from backend.main import app

cliente = TestClient(app, raise_server_exceptions=False)
# 25-12-2026 a las 00:00 de Madrid.
NAVIDAD = medianoche_de_madrid(dia_de_madrid(1798182000))


def _entero(n):
    salida = b""
    while n > 127:
        salida += bytes([n & 127 | 128])
        n >>= 7
    return salida + bytes([n])


def _campo(numero, valor):
    """Un campo de protobuf: entero, texto u otro mensaje."""
    if isinstance(valor, int):
        return _entero(numero << 3) + _entero(valor)
    valor = valor.encode() if isinstance(valor, str) else valor
    return _entero(numero << 3 | 2) + _entero(len(valor)) + valor


def _texto(s):
    return _campo(1, _campo(1, s) + _campo(2, "es"))


def _alerta(titulo, linea, desde=NAVIDAD + 9 * 3600):
    alerta = (_campo(1, _campo(1, desde) + _campo(2, desde + 3600)) + _campo(5, _campo(2, linea) + _campo(5, ""))
              + _campo(8, _texto("http://feeds.emtmadrid.es:8082/docs/x.pdf")) + _campo(10, _texto(titulo))
              + _campo(11, _texto("La línea 65 traslada la parada 2636.")))
    return _campo(2, _campo(1, titulo + linea) + _campo(5, alerta))


def test_un_aviso_repetido_por_linea_sale_una_vez_y_en_hora_de_madrid():
    cuerpo = _campo(1, _campo(1, "2.0")) + _alerta("Traslado", "065") + _alerta("Traslado", "039") + _alerta("Obras", "032")
    avisos = emt_avisos.leer_avisos(cuerpo)
    assert [a["title"] for a in avisos] == ["Traslado", "Obras"]
    assert (avisos[0]["rssFrom"], avisos[0]["rssTo"]) == ("25/12/2026 09:00:00", "25/12/2026 10:00:00")
    assert avisos[0]["moreInfo"]["@url"].endswith("x.pdf")


@pytest.fixture
def canales(monkeypatch):
    """Se le da lo que contesta cada canal; None es que falla."""
    def poner(llegadas, gtfsrt):
        def contesta(valor):
            def f(*_):
                if valor is None:
                    raise requests.ConnectionError()
                return valor
            return f

        monkeypatch.setattr(bus, "_cache_incidencias", None)
        con_forma = None if llegadas is None else {"data": [{"Incident": {"ListaIncident": {"data": llegadas}}}]}
        monkeypatch.setattr(bus, "obtener_llegadas_parada", contesta(con_forma))
        monkeypatch.setattr(emt_avisos, "obtener_avisos", contesta(gtfsrt))
        respuesta = cliente.get("/incidencias")
        return respuesta.status_code, [i["titulo"] for i in respuesta.json().get("incidencias", [])]
    return poner


def test_se_juntan_los_dos_canales_sin_repetir(canales):
    # El mismo aviso: cada canal escribe la hora a su manera.
    uno = {"title": "Oca", "rssFrom": "27/11/2026 9:00:00", "rssTo": "27/12/2026 19:00:00"}
    otro = {**uno, "rssFrom": "27/11/2026 09:00:00"}
    # El mismo título otro día es otro aviso (pasa con los del Bernabéu).
    estado, titulos = canales([uno, {**uno, "rssFrom": "28/11/2026 9:00:00"}], [otro, {**otro, "title": "Extremadura"}])
    assert estado == 200 and sorted(titulos) == ["Extremadura", "Oca", "Oca"]


def test_si_falla_un_canal_queda_el_otro_y_se_reintenta_pronto(canales):
    aviso = {"title": "Oca", "rssFrom": "27/11/2026 9:00:00", "rssTo": "27/12/2026 19:00:00"}
    assert canales(None, [aviso]) == (200, ["Oca"])
    assert canales([aviso], None) == (200, ["Oca"])
    guardado_hasta = bus._incidencias_pedidas_en + bus.SEGUNDOS_CACHE_INCIDENCIAS
    assert guardado_hasta - bus.time.time() <= 60
    # Sin ningún aviso y con un canal caído no se puede decir que no hay.
    assert canales([], None)[0] == canales(None, [])[0] == canales(None, None)[0] == 503


@pytest.mark.parametrize("basura", [b"<html>", b"\x12\x02\x2a\x00\xff", b"\xff" * 30])
def test_basura_es_un_fallo_de_la_emt(monkeypatch, basura):
    monkeypatch.undo()
    respuesta = requests.Response()
    respuesta.status_code, respuesta.url, respuesta.raw = 200, "x", io.BytesIO(basura)
    monkeypatch.setattr(emt_avisos.requests, "get", lambda *_, **__: respuesta)
    with pytest.raises(requests.RequestException):
        emt_avisos.obtener_avisos()

"""La vigilancia de producción tiene que dar la alarma, y no callarse por error."""

import datetime

import requests

from scripts import vigilar_produccion
from scripts.vigilar_produccion import _horario_reciente, comprobar


class _Respuesta:
    def __init__(self, datos, status_code=200):
        self.datos, self.status_code = datos, status_code

    def json(self):
        return self.datos


def _probar(datos, codigo=200):
    return comprobar("x", lambda d: d["ok"], pedir=lambda *a, **k: _Respuesta(datos, codigo))


def test_distingue_bien_de_mal():
    assert _probar({"ok": True}) is None
    assert _probar({"ok": False})
    assert _probar({"ok": True}, 503) == "HTTP 503"
    assert _probar({"error": "x"})


def test_un_fallo_de_red_es_un_fallo():
    def caida(*a, **k):
        raise requests.ConnectTimeout()

    assert comprobar("x", lambda d: True, pedir=caida) == "ConnectTimeout"


def test_un_horario_de_hace_dos_noches_da_la_alarma():
    datos = {"generado": "2026-12-22T05:00:00+01:00"}
    zona = datetime.timezone(datetime.timedelta(hours=1))
    assert _horario_reciente(datos, datetime.datetime(2026, 12, 23, 6, tzinfo=zona))
    assert not _horario_reciente(datos, datetime.datetime(2026, 12, 23, 18, tzinfo=zona))


def _vigilar_con_caida_de(segundos, monkeypatch):
    """Lo que devuelve main() si todo falla durante esos segundos."""
    reloj = [0]
    monkeypatch.setattr(vigilar_produccion.time, "sleep", lambda s: reloj.__setitem__(0, reloj[0] + s))
    monkeypatch.setattr(
        vigilar_produccion, "comprobar", lambda *a: "HTTP 503" if reloj[0] < segundos else None
    )
    return vigilar_produccion.main()


def test_una_caida_de_cinco_minutos_no_da_la_alarma(monkeypatch):
    assert _vigilar_con_caida_de(5 * 60, monkeypatch) == 0


def test_una_caida_larga_si_da_la_alarma(monkeypatch):
    assert _vigilar_con_caida_de(30 * 60, monkeypatch) == 1

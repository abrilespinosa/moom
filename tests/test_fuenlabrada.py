"""
Los urbanos de Fuenlabrada: horario, directo en protobuf y cómo se mezclan
con los interurbanos en la misma parada.

Todo sobre un GTFS y un directo de mentira, montados aquí.
"""

import datetime
import io
import struct
import zipfile

import pytest
import requests
from fastapi.testclient import TestClient

from backend import fuenlabrada
from backend.comun import LINEAS, LINEAS_POR_PARADA, PARADAS_POR_ID, medianoche_de_madrid
from backend.endpoints import bus, ruta
from backend.main import app
from backend.planificador import _subida_con_retrasos, aplicar_cortes

cliente = TestClient(app, raise_server_exceptions=False)

DIA = datetime.date(2026, 12, 25)
MEDIANOCHE = medianoche_de_madrid(DIA)
# Paradas de verdad de la línea 4: tienen que existir en /paradas.
A, B, C = next(l for l in LINEAS if l["id"] == "CRTM-9__4__058_")["sentidos"][0]["paradas"][:3]


def _hora(segundos):
    return f"{segundos // 3600:02}:{segundos // 60 % 60:02}:{segundos % 60:02}"


def _gtfs(viajes):
    """viajes: [(id, servicio, línea, salida, (paradas))], a 5 min entre paradas."""
    pasos = ["trip_id,stop_id,departure_time,stop_sequence"]
    filas = ["route_id,trip_id,service_id,trip_headsign,direction_id"]
    for id_, servicio, linea, salida, paradas in viajes:
        filas.append(f"{linea},{id_},{servicio},LORANCA,0")
        for n, p in enumerate(paradas):
            pasos.append(f"{id_},{int(p.removeprefix('par_8_'))},{_hora(salida + n * 300)},{n + 1}")
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as archivo:
        archivo.writestr("calendar_dates.txt", "service_id,date,exception_type\nayer,20261224,1\nhoy,20261225,1\n")
        archivo.writestr("trips.txt", "\n".join(filas))
        archivo.writestr("stop_times.txt", "\n".join(pasos))
    return memoria.getvalue()


def _entero(n):
    n &= (1 << 64) - 1
    salida = b""
    while n > 127:
        salida += bytes([n & 127 | 128])
        n >>= 7
    return salida + bytes([n])


def _campo(numero, valor):
    if isinstance(valor, int):
        return _entero(numero << 3) + _entero(valor)
    if isinstance(valor, float):
        return _entero(numero << 3 | 5) + struct.pack("<f", valor)
    valor = valor.encode() if isinstance(valor, str) else valor
    return _entero(numero << 3 | 2) + _entero(len(valor)) + valor


def _viaje(id_, salida, cancelado=False, linea="4"):
    return (_campo(1, id_) + _campo(2, _hora(salida)) + _campo(3, "20261225")
            + _campo(4, 3 if cancelado else 0) + _campo(5, linea) + _campo(6, 0))


def _directo(hora, retrasos=(), posiciones=()):
    cuerpo = _campo(1, _campo(1, "2.0") + _campo(3, hora))
    for viaje, pasos in retrasos:
        actualizacion = _campo(1, viaje)
        for parada, segundos in pasos:
            actualizacion += _campo(2, _campo(3, _campo(1, segundos)) + _campo(4, str(int(parada.removeprefix("par_8_")))))
        cuerpo += _campo(2, _campo(1, "e") + _campo(3, actualizacion))
    for viaje, lat, lon in posiciones:
        cuerpo += _campo(2, _campo(1, "v") + _campo(4, _campo(1, viaje) + _campo(2, _campo(1, lat) + _campo(2, lon))))
    return cuerpo


@pytest.fixture
def emtf(monkeypatch):
    """Una EMTF de mentira: se le dan los cuerpos y contesta con ellos."""
    cuerpos = {}

    def pedir(url, **_):
        nombre = url.rpartition("/")[2]
        if nombre not in cuerpos:
            raise requests.ConnectionError("caída")
        respuesta = requests.Response()
        respuesta.status_code, respuesta.url = 200, url
        respuesta.raw = io.BytesIO(cuerpos[nombre])
        return respuesta

    monkeypatch.setattr(fuenlabrada._sesion, "get", pedir)
    return cuerpos


OCHO = 8 * 3600
AHORA = MEDIANOCHE + OCHO


def test_el_directo_corrige_cada_parada_y_trae_la_posicion(emtf):
    emtf["gtfs"] = _gtfs([("v1", "hoy", "4", OCHO + 60, (A, B, C)), ("v2", "hoy", "4", OCHO + 1200, (A, B, C))])
    # Dos minutos tarde en A y uno ANTES de su hora en B: en protobuf, un
    # negativo son diez bytes, y mal leído es un número enorme.
    emtf["trip-updates"] = _directo(AHORA, [(_viaje("v1", OCHO + 60), [(A, 120), (B, -60)])])
    emtf["vehicle-positions"] = _directo(AHORA, posiciones=[(_viaje("v1", OCHO + 60), 40.29, -3.8)])

    (grupo,), (autobus,) = fuenlabrada.llegadas(B, AHORA)
    # Solo el que va en vivo: no se mezcla con el del horario.
    assert [datetime.datetime.fromisoformat(t).timestamp() for t in grupo["tiempos"]] == [AHORA + 60 + 300 - 60]
    assert grupo["programado"] is False
    assert grupo["codLine"] == "9__4__058_" and grupo["linea"] == "4"
    assert (autobus["lat"], autobus["lon"], autobus["estimateArrive"]) == (40.29, -3.8, 300)


def test_si_el_directo_cambia_el_id_se_casa_por_la_hora_de_salida(emtf):
    emtf["gtfs"] = _gtfs([("viejo", "hoy", "4", OCHO + 60, (A, B, C))])
    emtf["trip-updates"] = _directo(AHORA, [(_viaje("nuevo", OCHO + 60), [(A, 120)])])
    (grupo,), _ = fuenlabrada.llegadas(A, AHORA)
    assert grupo["programado"] is False
    assert datetime.datetime.fromisoformat(grupo["tiempos"][0]).timestamp() == AHORA + 180


def test_la_posicion_llega_sin_fecha_ni_hora_de_salida(emtf):
    """Así viene de verdad: solo el id, la línea y el sentido. La fecha va al final del id."""
    id_ = "L4_1_08:01_NAN_2026-12-25"
    emtf["gtfs"] = _gtfs([(id_, "hoy", "4", OCHO + 60, (A, B, C))])
    emtf["trip-updates"] = _directo(AHORA, [(_viaje(id_, OCHO + 60), [(A, 120)])])
    emtf["vehicle-positions"] = _directo(AHORA, posiciones=[(_campo(1, id_) + _campo(5, "4"), 40.29, -3.8)])
    _, (autobus,) = fuenlabrada.llegadas(A, AHORA)
    assert (autobus["lat"], autobus["lon"]) == (40.29, -3.8)


def test_cancelado_no_sale_y_sin_directo_se_dice_que_es_horario(emtf):
    emtf["gtfs"] = _gtfs([("v1", "hoy", "4", OCHO + 60, (A, B, C))])
    (grupo,), autobuses = fuenlabrada.llegadas(A, AHORA)
    assert grupo["programado"] is True and autobuses == []

    fuenlabrada._fallos.clear()
    emtf["trip-updates"] = _directo(AHORA, [(_viaje("v1", OCHO + 60, cancelado=True), [])])
    assert fuenlabrada.llegadas(A, AHORA) == ([], [])


def test_un_directo_parado_no_cuenta_como_directo(emtf):
    emtf["gtfs"] = _gtfs([("v1", "hoy", "4", OCHO + 60, (A, B, C))])
    emtf["trip-updates"] = _directo(AHORA - 3600, [(_viaje("v1", OCHO + 60), [(A, 120)])])
    (grupo,), _ = fuenlabrada.llegadas(A, AHORA)
    assert grupo["programado"] is True


def test_la_nocturna_de_ayer_sigue_saliendo_de_madrugada(emtf):
    emtf["gtfs"] = _gtfs([("n", "ayer", "4", 27 * 3600, (A, B, C))])
    (grupo,), _ = fuenlabrada.llegadas(A, MEDIANOCHE + 3 * 3600 - 60)
    assert datetime.datetime.fromisoformat(grupo["tiempos"][0]).timestamp() == MEDIANOCHE + 3 * 3600


def test_tras_un_corte_el_retraso_es_el_de_la_parada_que_toca(emtf):
    """El corte quita columnas del patrón, y el retraso va por columnas del viaje entero."""
    emtf["gtfs"] = _gtfs([("v1", "hoy", "4", OCHO + 60, (A, B, C))])
    emtf["trip-updates"] = _directo(AHORA, [(_viaje("v1", OCHO + 60), [(A, 0), (B, 100), (C, 200)])])
    enteros = fuenlabrada.patrones(DIA)
    (recortado,) = aplicar_cortes(enteros, (), {A}, "paso").values()
    subida = _subida_con_retrasos(recortado, 0, 1, AHORA, fuenlabrada.retrasos(enteros, AHORA))
    assert subida == (AHORA + 60 + 300 + 100, AHORA + 60 + 600 + 200, True)


def test_si_la_emtf_falla_no_se_la_llama_en_cada_ruta(monkeypatch):
    llamadas = []

    def caida(*_, **__):
        llamadas.append(1)
        raise requests.ConnectionError()

    monkeypatch.setattr(fuenlabrada._sesion, "get", caida)
    assert [fuenlabrada.patrones_o_nada(DIA) for _ in range(5)] == [{}] * 5
    assert len(llamadas) == 1


@pytest.mark.parametrize("basura", [b"<html>", b"\x0a\xff\xff\xff\xff\x0f", b"\xff" * 30, b"\x12\x02\x1a\x00"])
def test_basura_en_lugar_de_protobuf_o_zip_es_un_fallo_del_proveedor(emtf, basura):
    emtf["gtfs"] = emtf["trip-updates"] = basura
    for ruta_, leer in (("gtfs", fuenlabrada.leer_gtfs), ("gtfs-rt/trip-updates", fuenlabrada.leer_directo)):
        with pytest.raises(requests.RequestException):
            fuenlabrada._pedir(ruta_, 60, leer)


# --- EN LA PARADA ---

COMPARTIDA = "par_8_07751"
SOLO_EMTF = "par_8_12868"
INTERURBANO = {"line": {"codLine": "8__491___", "shortDescription": "491"}, "destination": "MADRID", "time": "2026-12-25T08:05:00+01:00"}


def _parada(monkeypatch, parada, del_crtm, de_la_emtf):
    def o_falla(valor):
        def f(*_):
            if valor is None:
                raise requests.ConnectionError()
            return valor
        return f

    monkeypatch.setattr(bus, "obtener_info_estacion", o_falla({"name": "X"} if del_crtm is not None else None))
    monkeypatch.setattr(bus, "obtener_tiempos_espera", o_falla(del_crtm))
    monkeypatch.setattr(bus.fuenlabrada, "llegadas", o_falla(de_la_emtf))
    return cliente.get(f"/parada/{parada}")


def test_en_una_parada_compartida_salen_las_dos_redes_y_un_fallo_no_tapa_a_la_otra(monkeypatch):
    urbano = {"codLine": "9__4__058_", "linea": "4", "destino": "LORANCA", "tiempos": ["x"], "programado": False}
    del_crtm_repetido = {**INTERURBANO, "line": {"codLine": "9__4__058_", "shortDescription": "4"}}
    lineas = lambda r: [g["linea"] for g in r.json()["llegadas"]]

    # El urbano, una vez: el de la EMTF, aunque un día lo dé también el CRTM.
    assert lineas(_parada(monkeypatch, COMPARTIDA, [INTERURBANO, del_crtm_repetido], ([urbano], []))) == ["491", "4"]
    assert lineas(_parada(monkeypatch, COMPARTIDA, None, ([urbano], []))) == ["4"]
    assert lineas(_parada(monkeypatch, COMPARTIDA, [INTERURBANO], None)) == ["491"]


def test_sin_nada_que_ensenar_un_fallo_no_es_que_no_haya_autobuses(monkeypatch):
    assert _parada(monkeypatch, SOLO_EMTF, [], None).status_code == 503
    assert _parada(monkeypatch, COMPARTIDA, None, ([], [])).status_code == 503
    # El CRTM no conoce todas las paradas que son solo de la EMTF.
    vacia = _parada(monkeypatch, SOLO_EMTF, None, ([], []))
    assert vacia.status_code == 200 and vacia.json()["llegadas"] == []


def test_ruta_dentro_de_fuenlabrada_con_su_directo(emtf, monkeypatch):
    linea = next(l for l in LINEAS if l["id"] == "CRTM-9__4__058_")
    paradas = linea["sentidos"][0]["paradas"][:6]
    # Sin los interurbanos que hacen el mismo camino, que podrían llegar antes.
    otras = {l for p in paradas for l in LINEAS_POR_PARADA[p] if l.startswith("CRTM-8")}
    emtf["gtfs"] = _gtfs([("v1", "hoy", "4", OCHO + 120, paradas)])
    emtf["trip-updates"] = _directo(AHORA, [(_viaje("v1", OCHO + 120), [(paradas[0], 60)])])
    monkeypatch.setattr(ruta, "obtener_horario", lambda: {"generado": "x", "hasta": 0, "viajes": {}})
    monkeypatch.setattr(ruta, "obtener_tiempos_espera", lambda _: [])
    monkeypatch.setattr(ruta.emt_client, "obtener_llegadas_parada", lambda _: {"data": [{"Arrive": []}]})
    monkeypatch.setattr(ruta, "_trayectos_bici_ahora", dict)
    reloj = type("Reloj", (), {"time": staticmethod(lambda: AHORA)})
    monkeypatch.setattr(ruta, "time", reloj)
    monkeypatch.setattr(fuenlabrada, "time", reloj)
    respuesta = cliente.get("/ruta", params={
        "origen": paradas[0], "destino": paradas[-1], "fecha": "2026-12-25", "segundos": OCHO, "completa": True,
        "cerradas": ",".join(otras)})
    pasos = [p for r in respuesta.json()["rutas"] for p in r["pasos"] if p["tipo"] == "tren"]
    paso = next(p for p in pasos if p["linea"]["id"] == "CRTM-9__4__058_")
    assert paso["enVivo"] and paso["salida"] == AHORA + 180


def test_las_ocho_lineas_estan_en_el_buscador_y_sus_paradas_en_el_mapa():
    lineas = [l for l in LINEAS if l.get("municipio") == "Fuenlabrada"]
    assert {l["numero"] for l in lineas} == {"1", "2", "3", "4", "5", "6", "7", "13"}
    assert all(p in PARADAS_POR_ID for l in lineas for s in l["sentidos"] for p in s["paradas"])

"""
El endpoint /ruta del planificador multimodal. Sin red: el horario de
Cercanías, los tiempos en vivo del CRTM y los retrasos de Renfe se
sustituyen por datos de mentira.
"""

import datetime
import threading
import time
import types

import pytest
from fastapi.testclient import TestClient

import requests

from backend.comun import PARADAS_POR_ID
from backend.endpoints import ruta
from backend.main import app

cliente = TestClient(app)


# Todos los tests de /ruta van con el reloj parado: miércoles 9-12-2026, 10:00
# en Madrid (UTC+1). Antes leían la hora real y de noche, sin trenes ni la
# 161, cambiaba la ruta: fallaron en CI a las 23:30 del 2026-12-09 y se
# taparon con skips por hora, que de madrugada dejaban media suite sin
# probar. /ruta solo lee la hora de ruta.time.time().
AHORA = int(datetime.datetime(2026, 12, 9, 9, tzinfo=datetime.timezone.utc).timestamp())


@pytest.fixture(autouse=True)
def reloj_parado(monkeypatch):
    monkeypatch.setattr(ruta, "time", types.SimpleNamespace(time=lambda: AHORA))


def _ahora_en_madrid():
    return "2026-12-09", 10 * 3600


@pytest.fixture
def sin_red(monkeypatch):
    llamadas = []
    monkeypatch.setattr(ruta, "obtener_horario", lambda: {"generado": "prueba", "hasta": 0, "viajes": {}})
    monkeypatch.setattr(ruta, "obtener_actualizaciones", lambda: {"entity": []})

    def tiempos(cod):
        llamadas.append(cod)
        return []

    monkeypatch.setattr(ruta, "obtener_tiempos_espera", tiempos)

    def llegadas_emt(parada):
        llamadas.append(parada)
        return {"data": [{"Arrive": []}]}

    monkeypatch.setattr(ruta.emt_client, "obtener_llegadas_parada", llegadas_emt)

    def bicimad_caido():
        raise requests.ConnectionError("sin red en los tests")

    monkeypatch.setattr(ruta.bicimad_client, "obtener_disponibilidad", bicimad_caido)
    return llamadas


@pytest.mark.parametrize("origen", ["no_existe", "par_8_no_existe"])  # inventadas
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
    dentro_de_30 = datetime.datetime.fromtimestamp(AHORA + 30, datetime.timezone.utc).isoformat()
    monkeypatch.setattr(ruta, "obtener_tiempos_espera", lambda cod: [{
        "line": {"codLine": "4__1___"},
        "destination": "PINAR DE CHAMARTIN",
        "destinationStop": {"codStop": "4_263"},
        "time": dentro_de_30,
    }])
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos})
    assert r.headers["cache-control"] == "no-store"
    directa = r.json()["rutas"][0]
    tren = directa["pasos"][-1]
    assert tren["linea"]["numero"] == "1" and tren["enVivo"] and not directa["aproximada"]
    # El recorrido va de la estación de subida a la de bajada, para el mapa.
    assert tren["recorrido"][0] == tren["desde"]["id"] and tren["recorrido"][-1] == "est_4_263"
    assert len(tren["recorrido"]) == tren["paradas"] + 1
    assert r.json()["cercanias"] is False  # el horario de mentira está caducado


def test_si_el_crtm_no_contesta_la_ruta_sale_aproximada(monkeypatch, sin_red):
    fecha, segundos = _ahora_en_madrid()

    def caido(cod):
        raise requests.ConnectionError("sin red")

    monkeypatch.setattr(ruta, "obtener_tiempos_espera", caido)
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos})
    assert r.status_code == 200 and r.json()["rutas"][0]["aproximada"]


def test_la_rapida_avisa_de_lo_pendiente_y_la_completa_lo_espera(monkeypatch, sin_red):
    # Un CRTM que tarda más que el plazo: la rápida no lo espera y lo dice;
    # la completa sí, y ya no queda nada pendiente.
    fecha, segundos = _ahora_en_madrid()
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
    lenta = {"llegada": 2000, "trenes": 1, "aproximada": False, "paseoInicial": 0, "paseoFinal": 0, "pasos": []}
    rapida = {"llegada": 1000, "trenes": 2, "aproximada": False, "paseoInicial": 0, "paseoFinal": 0, "pasos": []}
    monkeypatch.setattr(ruta, "frente_de_pareto", lambda rutas: [lenta, rapida])
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "est_4_323", "destino": "est_10_23", "fecha": fecha, "segundos": segundos})
    assert [ruta["llegada"] for ruta in r.json()["rutas"]] == [1000, 2000]


def test_el_paseo_retrasa_la_salida(sin_red):
    # Con 10 minutos andando hasta Sol, ningún tren puede salir antes de que
    # llegues: el de dentro de un minuto ya no te sirve.
    fecha, segundos = _ahora_en_madrid()
    antes = AHORA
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
    params = {"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos}
    lineas = lambda r: {p["linea"]["id"] for ruta in r.json()["rutas"] for p in ruta["pasos"] if p["tipo"] == "tren"}
    assert "METRO-4__1___" in lineas(cliente.get("/ruta", params=params))
    cerrada = cliente.get("/ruta", params={**params, "cerradas": "METRO-4__1___"})
    assert cerrada.json()["rutas"] and "METRO-4__1___" not in lineas(cerrada)


def test_una_estacion_tachada_no_sale_en_ninguna_ruta(sin_red):
    # Bilbao está en la 1 entre Sol y Pinar de Chamartín. Se busca por nombre
    # para no depender del id.
    fecha, segundos = _ahora_en_madrid()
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
    assert cliente.get("/ruta", params={**base, "tachadas": "par_8_no_existe"}).status_code == 404
    assert cliente.get("/ruta", params={**base, "cerradas": ",".join(["x"] * 101)}).status_code == 422


# --- Varias estaciones de salida y de llegada, con su paseo ---
#
# Salir de casa o llegar a un sitio: el navegador manda las estaciones
# cercanas con los segundos andando y RAPTOR escoge.

SOL, PLAZA_DE_CASTILLA, PINAR_DE_CHAMARTIN = "est_90_58", "est_90_21", "est_4_263"


@pytest.mark.parametrize("paseo_a_plaza_de_castilla, sale_de", [(60, PLAZA_DE_CASTILLA), (2 * 3600, SOL)])
def test_con_varias_salidas_gana_la_que_llega_antes(sin_red, paseo_a_plaza_de_castilla, sale_de):
    # Plaza de Castilla está en la 1 mucho más cerca de Pinar que Sol: a un
    # minuto andando gana; a dos horas, no.
    fecha, segundos = _ahora_en_madrid()
    origen = f"{SOL}:0,{PLAZA_DE_CASTILLA}:{paseo_a_plaza_de_castilla}"
    r = cliente.get("/ruta", params={"origen": origen, "destino": PINAR_DE_CHAMARTIN, "fecha": fecha, "segundos": segundos})
    mejor = r.json()["rutas"][0]
    assert mejor["pasos"][0]["desde"]["id"] == sale_de
    assert mejor["paseoInicial"] == (paseo_a_plaza_de_castilla if sale_de == PLAZA_DE_CASTILLA else 0)


def test_la_llegada_cuenta_el_paseo_final(sin_red):
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": SOL, "destino": f"{PINAR_DE_CHAMARTIN}:300", "fecha": fecha, "segundos": segundos})
    ruta_ = r.json()["rutas"][0]
    assert ruta_["paseoFinal"] == 300
    assert ruta_["llegada"] == ruta_["pasos"][-1]["llegada"] + 300


@pytest.mark.parametrize("origen, codigo", [
    ("est_90_58:x", 422),
    ("est_90_58:-5", 422),
    ("est_90_58:99999", 422),
    (",".join(f"est_90_58:{i}" for i in range(21)), 422),
    ("est_90_58:60,par_8_no_existe:60", 404),  # una parada inventada
])
def test_las_estaciones_con_paseo_se_validan(sin_red, origen, codigo):
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": origen, "destino": PINAR_DE_CHAMARTIN, "fecha": fecha, "segundos": segundos})
    assert r.status_code == codigo
    assert not sin_red, "una petición mala no debe llegar al CRTM"


def test_desde_una_parada_de_la_emt_sale_en_autobus(sin_red):
    """
    Avenida Valdemarín (EMT 1) no tiene Metro cerca: alguna ruta va en
    autobús. Sin tiempos en vivo de la EMT todavía, ese paso es aproximado.
    """
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "1", "destino": "est_90_71", "fecha": fecha, "segundos": segundos})
    assert r.status_code == 200
    pasos = [p for ruta_ in r.json()["rutas"] for p in ruta_["pasos"] if p["tipo"] == "tren"]
    assert any(p["linea"]["fuente"] == "EMT" and p["aproximado"] for p in pasos)


def test_el_autobus_de_la_emt_tarda_segun_la_hora():
    """
    El horario de la EMT ya trae el tráfico típico: la 27 en laborable tarda
    unos 49 min a media tarde y 34 a las 23:00. Con una sola mediana del día
    salían iguales (2026-12-15). Una hora sin salidas tira alto.
    """
    from backend.planificador import _llegada_por_patron, cargar_emt, patrones_emt

    martes = datetime.date(2026, 12, 15)
    medianoche = 1797289200  # 15-12-2026 0:00 en Madrid
    patron = next(
        p for p in patrones_emt(cargar_emt(), martes, medianoche).values()
        if p["linea"] == "EMT-027" and p["base"] == medianoche
    )
    final = len(patron["paradas"]) - 1
    tarde = _llegada_por_patron(patron, final, medianoche + 17 * 3600, None) - (medianoche + 17 * 3600)
    noche = _llegada_por_patron(patron, final, medianoche + 23 * 3600, None) - (medianoche + 23 * 3600)
    assert tarde - noche > 10 * 60
    madrugada = _llegada_por_patron(patron, final, medianoche + 3 * 3600, None) - (medianoche + 3 * 3600)
    assert madrugada >= tarde


def test_el_autobus_en_vivo_de_la_emt_cuenta(sin_red, monkeypatch):
    """
    Con una llegada en vivo de su línea en la parada de subida, el paso deja
    de ser aproximado y sale a esa hora. La de otra línea y el 999999 (la EMT
    no sabe cuándo llega) no cuentan.
    """
    from backend.planificador import cargar_emt

    # La 161 pasa por Avenida Valdemarín (EMT 1) hacia Moncloa: la ruta va por ella.
    assert any(p["linea"] == "EMT-161" and "1" in p["paradas"][:-1] for p in cargar_emt()["patrones"])
    # La subida puede ser en la parada de enfrente (la 8): responde en todas.
    momento = AHORA
    cache = {}
    monkeypatch.setattr(ruta.emt_client, "_cache_paradas", cache)

    def llegadas(parada):
        cache[parada] = (None, momento)
        return {"data": [{"Arrive": [
            {"line": "161", "estimateArrive": 999999},
            {"line": "99", "estimateArrive": 30},
            {"line": "161", "estimateArrive": 900},  # 15 min: da tiempo a cruzar
        ]}]}

    monkeypatch.setattr(ruta.emt_client, "obtener_llegadas_parada", llegadas)
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "1", "destino": "est_90_71", "fecha": fecha, "segundos": segundos})
    pasos = [p for ruta_ in r.json()["rutas"] for p in ruta_["pasos"] if p["tipo"] == "tren" and p["linea"]["id"] == "EMT-161"]
    assert pasos and all(p["enVivo"] and not p["aproximado"] for p in pasos)
    assert {p["salida"] for p in pasos} == {int(momento) + 900}


def test_el_999999_de_la_emt_no_es_una_hora(sin_red, monkeypatch):
    """La EMT lo pone cuando no sabe cuándo llega: el paso sigue aproximado."""
    monkeypatch.setattr(ruta.emt_client, "obtener_llegadas_parada", lambda parada: {"data": [{"Arrive": [
        {"line": "161", "estimateArrive": 999999},
    ]}]})
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "1", "destino": "est_90_71", "fecha": fecha, "segundos": segundos})
    pasos = [p for ruta_ in r.json()["rutas"] for p in ruta_["pasos"] if p["tipo"] == "tren" and p["linea"]["id"] == "EMT-161"]
    assert pasos and all(p["aproximado"] and not p["enVivo"] for p in pasos)


def test_a_un_pueblo_en_interurbano_con_su_horario(sin_red, monkeypatch):
    """
    De Moncloa a Majadahonda (Ctra. Majadahonda-Universidad), un jueves a
    mediodía: va en interurbano, y ese paso sale a la hora del horario, ni
    aproximada (eso es por frecuencia) ni en vivo.
    """
    import types

    from backend.planificador import cargar_crtm

    # /ruta sale del reloj del servidor; fecha y segundos solo le dicen dónde
    # cae la medianoche de Madrid. Jueves 10-12-2026, 00:00 en Madrid (UTC+1).
    medianoche = int(datetime.datetime(2026, 12, 9, 23, tzinfo=datetime.timezone.utc).timestamp())
    monkeypatch.setattr(ruta, "time", types.SimpleNamespace(time=lambda: medianoche + 12 * 3600))

    r = cliente.get("/ruta", params={
        "origen": "est_90_14", "destino": "par_8_08721", "fecha": "2026-12-10", "segundos": 12 * 3600,
    })
    assert r.status_code == 200
    pasos = [p for ruta_ in r.json()["rutas"] for p in ruta_["pasos"] if p["tipo"] == "tren"]
    interurbanos = [p for p in pasos if p["linea"]["fuente"] == "CRTM"]
    assert interurbanos and not any(p["aproximado"] or p["enVivo"] for p in interurbanos)
    # La hora del horario: alguno de sus viajes sale de esa parada justo a esa hora.
    paso = interurbanos[0]
    horas = {
        salida + patron["perfiles"][perfil][patron["paradas"].index(paso["desde"]["id"])]
        for patron in cargar_crtm()["patrones"]
        if patron["linea"] == paso["linea"]["id"] and paso["desde"]["id"] in patron["paradas"]
        for salida, perfil, _ in patron["viajes"]
    }
    assert paso["salida"] - medianoche in horas


def test_dentro_de_un_pueblo_en_su_autobus_urbano(sin_red, monkeypatch):
    """
    De la estación de Aranjuez a una parada lejana de su L1, un jueves a
    mediodía: va en un urbano de Aranjuez (CRTM-9__), que antes no estaba en
    el planificador (2026-12-17). Sin él, solo se podía andar o el interurbano.
    """
    from backend.planificador import cargar_urbanos

    # El patrón más largo de la L1 es circular (sale y vuelve a la estación):
    # se va hasta la mitad.
    patron = max(
        (p for p in cargar_urbanos()["patrones"] if p["linea"] == "CRTM-9__1__013_"),
        key=lambda p: len(p["paradas"]),
    )
    destino = patron["paradas"][len(patron["paradas"]) // 2]
    medianoche = int(datetime.datetime(2026, 12, 9, 23, tzinfo=datetime.timezone.utc).timestamp())
    monkeypatch.setattr(ruta, "time", types.SimpleNamespace(time=lambda: medianoche + 12 * 3600))

    r = cliente.get("/ruta", params={
        "origen": patron["paradas"][0], "destino": destino,
        "fecha": "2026-12-10", "segundos": 12 * 3600,
    })
    assert r.status_code == 200
    lineas = {p["linea"]["id"] for ruta_ in r.json()["rutas"] for p in ruta_["pasos"] if p["tipo"] == "tren"}
    assert any(l.startswith("CRTM-9__") for l in lineas), lineas


@pytest.mark.parametrize("cargar", ["cargar_crtm", "cargar_urbanos"])
def test_las_paradas_y_lineas_de_los_interurbanos_existen(cargar):
    """Si el GTFS del CRTM trae una parada que /paradas no tiene, /ruta revienta al presentarla."""
    from backend import planificador
    from backend.comun import LINEAS_POR_ID, PARADAS_POR_ID

    for patron in getattr(planificador, cargar)()["patrones"]:
        assert patron["linea"] in LINEAS_POR_ID
        assert all(p in PARADAS_POR_ID for p in patron["paradas"])


def test_ningun_interurbano_tarda_cero_minutos():
    """
    954 viajes del GTFS del CRTM repiten una hora en todas sus paradas, y el
    planificador decía «0 min» de autobús (2026-12-14); otros pasan por una
    parada antes de salir. Los que no tienen otro viaje del que copiar los
    tiempos van estimados: tienen que seguir saliendo, marcados.
    """
    from backend.planificador import cargar_crtm
    from scripts.precalcular_bus_crtm import VELOCIDAD_MINIMA, _km

    patrones = cargar_crtm()["patrones"]
    for patron in patrones:
        for perfil in patron["perfiles"]:
            assert len(perfil) == 1 or perfil[-1] > 0, patron["linea"]
            assert all(a <= b for a, b in zip(perfil, perfil[1:])), patron["linea"]
            # Varias vueltas del autobús en un mismo viaje: el hueco entre
            # ellas salía como «9 horas en el autobús».
            for k, (a, b) in enumerate(zip(perfil, perfil[1:])):
                if b - a > 3600:
                    km = _km(PARADAS_POR_ID[patron["paradas"][k]], PARADAS_POR_ID[patron["paradas"][k + 1]])
                    assert km / ((b - a) / 3600) >= VELOCIDAD_MINIMA, patron["linea"]
    assert any(p["linea"] == "CRTM-8__911___" and p.get("estimada") for p in patrones)
    estimados = sum(len(p["viajes"]) for p in patrones if p.get("estimada"))
    total = sum(len(p["viajes"]) for p in patrones)
    assert estimados < total * 0.02, "demasiados viajes sin tiempos: ¿volcado roto?"


def test_ningun_interurbano_va_mas_rapido_que_sus_vecinos():
    """
    El 193 exprés alternaba en el GTFS 40 y 27 min de Plaza de Castilla a San
    Agustín según la salida (2026-12-15); en la realidad son unos 35. Cada
    viaje tarda al menos la mediana alta de los que salen a ±1 h con las
    mismas paradas y servicio: tirar alto (decisión de Abril).
    """
    from backend.planificador import cargar_crtm
    from scripts.precalcular_bus_crtm import _sin_optimistas

    rapido, lento, defectuoso = (0, 1000), (0, 2400), (0, 3060)
    # Como el 193: se alternan y el rápido sube.
    assert [p for _, p, _ in _sin_optimistas([(0, lento, 0), (300, rapido, 0), (600, lento, 0)])] == [lento] * 3
    # Como la 512: uno lento suelto no arrastra a sus vecinos, ni baja él.
    viajes = [(0, rapido, 0), (600, defectuoso, 0), (1200, rapido, 0)]
    assert [p for _, p, _ in _sin_optimistas(viajes)] == [rapido, defectuoso, rapido]
    # Otro servicio (sábado) u otra hora no cuentan.
    assert _sin_optimistas([(0, rapido, 1), (300, lento, 0), (600, lento, 0)])[0][1] == rapido
    assert _sin_optimistas([(0, rapido, 0), (7200, lento, 0), (7300, lento, 0)])[0][1] == rapido

    expres = next(
        p for p in cargar_crtm()["patrones"]
        if p["linea"] == "CRTM-8__193___" and p["paradas"][0] == "par_8_17470" and len(p["paradas"]) == 15
    )
    hasta_san_agustin = expres["paradas"].index("par_8_09848")
    salida_715 = next(n for c, n, _ in expres["viajes"] if c == 7 * 3600 + 15 * 60)
    assert expres["perfiles"][salida_715][hasta_san_agustin] >= 35 * 60


def test_la_hora_del_crtm_manda_sobre_el_volcado(sin_red, monkeypatch):
    """
    Si el CRTM da una llegada del mismo interurbano y sentido en la parada de
    subida, se sale a esa hora y no a la del volcado de julio. No se marca en
    vivo: no se sabe si lo es. La de otro sentido no cuenta.
    """
    import types

    from backend.planificador import cargar_crtm

    medianoche = int(datetime.datetime(2026, 12, 9, 23, tzinfo=datetime.timezone.utc).timestamp())
    monkeypatch.setattr(ruta, "time", types.SimpleNamespace(time=lambda: medianoche + 12 * 3600))
    params = {"origen": "est_90_14", "destino": "par_8_08721", "fecha": "2026-12-10", "segundos": 12 * 3600, "completa": "true"}

    def primer_interurbano():
        r = cliente.get("/ruta", params=params)
        return next(p for p in r.json()["rutas"][0]["pasos"] if p["tipo"] == "tren" and p["linea"]["fuente"] == "CRTM")

    antes = primer_interurbano()
    ultima = next(
        p["paradas"][-1] for p in cargar_crtm()["patrones"]
        if p["linea"] == antes["linea"]["id"] and antes["desde"]["id"] in p["paradas"][:-1]
        and antes["hasta"]["id"] in p["paradas"]
    )
    # Un minuto y 13 s después de la del volcado: ninguna salida del horario cae ahí.
    hora = antes["salida"] + 73
    codigo = antes["linea"]["id"].removeprefix("CRTM-")

    def llegada(destino):
        return {
            "line": {"codLine": codigo}, "destinationStop": {"codStop": destino.removeprefix("par_")},
            "time": datetime.datetime.fromtimestamp(hora, datetime.timezone.utc).isoformat(),
        }

    monkeypatch.setattr(ruta, "obtener_tiempos_espera", lambda cod: [llegada(ultima)] if f"par_{cod}" == antes["desde"]["id"] else [])
    despues = primer_interurbano()
    assert despues["salida"] == hora and not despues["enVivo"] and not despues["aproximado"]

    monkeypatch.setattr(ruta, "obtener_tiempos_espera", lambda cod: [llegada("par_8_no_es_su_sentido")])
    assert primer_interurbano()["salida"] == antes["salida"]


# --- BiciMAD ---

def _estado_bicimad(bicis=5, anclajes=5, excepto=()):
    """Todas las estaciones con `bicis` y `anclajes`; las de `excepto`, vacías."""
    return {"data": {"stations": [
        {"station_id": id_, "is_installed": 1, "is_renting": 1, "is_returning": 1,
         "num_bikes_available": 0 if id_ in excepto else bicis,
         "num_docks_available": 0 if id_ in excepto else anclajes}
        for id_ in ruta.cargar_bicimad()["estaciones"]
    ]}}


def _metro(nombre):
    return next(p["id"] for p in ruta.PARADAS if p["fuente"] == "METRO" and not p.get("ligero") and p["nombre"] == nombre)


def test_sin_bicis_o_sin_anclajes_no_hay_trayecto(monkeypatch):
    datos = ruta.cargar_bicimad()
    a, (b, _) = next((a, l[0]) for a, l in datos["trayectos"].items() if l)
    vacia = _estado_bicimad(excepto={a})
    monkeypatch.setattr(ruta.bicimad_client, "obtener_disponibilidad", lambda: vacia)
    trayectos = ruta._trayectos_bici_ahora()
    assert "bici_" + a not in trayectos  # sin bicis no se sale de ella
    assert not any("bici_" + a == otra for l in trayectos.values() for otra, _ in l)  # ni se llega
    # Una sola bici tampoco: se la puede llevar otro mientras llegas.
    monkeypatch.setattr(ruta.bicimad_client, "obtener_disponibilidad", lambda: _estado_bicimad(bicis=1))
    assert ruta._trayectos_bici_ahora() == {}
    monkeypatch.setattr(ruta.bicimad_client, "obtener_disponibilidad", lambda: _estado_bicimad())
    assert "bici_" + b in dict(ruta._trayectos_bici_ahora()["bici_" + a])


def test_la_bici_va_aparte_y_nunca_entre_las_de_transporte(sin_red, monkeypatch):
    fecha, segundos = _ahora_en_madrid()
    params = {"origen": _metro("Lavapiés"), "destino": _metro("Tribunal"), "fecha": fecha, "segundos": segundos}
    # Sin BiciMAD (el sin_red lo deja caído): ninguna ruta en bici.
    assert cliente.get("/ruta", params=params).json()["rutasBici"] == []

    monkeypatch.setattr(ruta.bicimad_client, "obtener_disponibilidad", lambda: _estado_bicimad())
    j = cliente.get("/ruta", params=params).json()
    assert j["rutasBici"], "Lavapiés → Tribunal en bici: 2 km, tendría que salir"
    for r in j["rutasBici"]:
        assert any(p.get("linea", {}).get("numero") == "BiciMAD" for p in r["pasos"])
    for r in j["rutas"]:
        assert not any(p.get("linea", {}).get("numero") == "BiciMAD" for p in r["pasos"])


def test_las_estaciones_de_bicimad_estan_cerca_de_madrid():
    for lat, lon, nombre in ruta.cargar_bicimad()["estaciones"].values():
        assert 40.3 < lat < 40.55 and -3.85 < lon < -3.5, nombre


def test_si_bicimad_tarda_la_ruta_no_le_espera(monkeypatch, sin_red):
    """BiciMAD va con el mismo plazo que el resto de datos en vivo: antes se
    pedía después y sin plazo, y una BiciMAD lenta retrasaba toda la ruta.

    Se mira si BiciMAD seguía sin contestar al llegar la respuesta, no cuánto
    ha tardado: con la máquina cargada, medir segundos fallaba sin motivo."""
    contesta = threading.Event()
    contestado = []

    def bici_lenta():
        contesta.wait(30)
        contestado.append(True)
        return {}

    monkeypatch.setattr(ruta, "_trayectos_bici_ahora", bici_lenta)
    fecha, segundos = _ahora_en_madrid()
    try:
        r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos})
        assert not contestado
    finally:
        contesta.set()
    assert r.status_code == 200
    assert r.json()["pendientes"] is True


def test_la_medianoche_de_madrid_sin_tzdata_casa_con_zoneinfo():
    from zoneinfo import ZoneInfo

    madrid = ZoneInfo("Europe/Madrid")
    dia = datetime.date(2024, 1, 1)
    while dia < datetime.date(2031, 1, 1):
        esperada = datetime.datetime(dia.year, dia.month, dia.day, tzinfo=madrid).timestamp()
        assert ruta._medianoche_de_madrid(dia) == esperada, dia
        dia += datetime.timedelta(days=1)


@pytest.mark.parametrize("fecha", ["0001-01-01", "9999-12-31", "2020-06-01"])
def test_una_fecha_que_no_es_hoy_se_rechaza(fecha, sin_red):
    _, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos})
    assert r.status_code == 422


def test_un_reloj_de_movil_desviado_sigue_dando_ruta(sin_red):
    """Con el reloj 40 min adelantado, antes la medianoche redondeada caía en
    otra hora; ahora sale de la fecha y la ruta se calcula igual."""
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "est_90_58", "destino": "est_4_263", "fecha": fecha, "segundos": segundos + 40 * 60})
    assert r.status_code == 200


def _planificar(**extra):
    fecha, segundos = _ahora_en_madrid()
    return cliente.get("/ruta", params={
        "origen": "est_4_323", "destino": "est_90_58", "fecha": fecha, "segundos": segundos, **extra,
    })


def test_salir_mas_tarde_no_usa_datos_en_vivo(sin_red):
    r = _planificar(para="2026-12-10T08:30")
    datos = r.json()
    las_ocho_y_media = AHORA + 22 * 3600 + 30 * 60
    assert datos["ahora"] == las_ocho_y_media
    assert datos["rutas"] and all(p["salida"] >= las_ocho_y_media for r in datos["rutas"] for p in r["pasos"] if p["tipo"] == "tren")
    assert not sin_red, "la hora de los trenes de ahora no dice nada de los de mañana"


def test_llegar_antes_sale_lo_mas_tarde_posible(sin_red):
    limite = AHORA + 3 * 3600
    datos = _planificar(para="2026-12-09T13:00", llegar=True).json()
    assert datos["rutas"] and all(r["llegada"] <= limite for r in datos["rutas"])
    # Un minuto después ya no se llega: si no, se podía apurar más.
    hora = datetime.datetime.fromtimestamp(datos["ahora"] + 60, datetime.timezone(datetime.timedelta(hours=1)))
    tarde = _planificar(para=hora.strftime("%Y-%m-%dT%H:%M")).json()
    assert all(r["llegada"] > limite for r in tarde["rutas"])


def test_si_ya_no_da_tiempo_no_hay_ruta(sin_red):
    assert _planificar(para="2026-12-09T10:02", llegar=True).json()["rutas"] == []


@pytest.mark.parametrize("para", ["mañana", "2026-12-08T10:00", "2026-12-11T10:00", "2026-12-09T10:00:00+05:00"])
def test_solo_se_planifica_hoy_y_manana(sin_red, para):
    assert _planificar(para=para).status_code == 422


def test_accesible_solo_sube_baja_y_cambia_donde_se_puede(sin_red):
    # Alsacia -> Sol, las dos accesibles.
    rutas = _planificar(accesible=True).json()["rutas"]
    assert rutas
    for r in rutas:
        for p in r["pasos"]:
            assert {p["desde"]["id"], p["hasta"]["id"]}.isdisjoint(ruta.ESTACIONES_NO_ACCESIBLES)


def test_desde_una_estacion_sin_ascensor_no_hay_ruta_accesible(sin_red):
    sin_ascensor = next(
        i for i in sorted(ruta.ESTACIONES_NO_ACCESIBLES) if i.startswith("est_4_") and _planificar(origen=i).json()["rutas"]
    )
    assert _planificar(origen=sin_ascensor, accesible=True).json()["rutas"] == []


def test_los_grados_con_silla_son_los_del_mapa():
    import pathlib
    import re
    js = pathlib.Path("frontend/js/llegadas.js").read_text(encoding="utf-8")
    bloque = re.search(r"GRADOS_CON_SILLA = new Set\(\[(.*?)\]\)", js, re.S).group(1)
    assert set(re.findall(r'"(\w+)"', bloque)) == ruta.GRADOS_CON_SILLA


CORTE_L10 = "METRO-4__10___:est_4_191:est_90_71"


def _lineas_y_tramos(datos):
    return [(p["linea"]["id"], p["recorrido"]) for r in datos["rutas"] for p in r["pasos"] if p["tipo"] == "tren"]


@pytest.mark.parametrize("origen, destino", [("est_4_191", "est_90_58"), ("est_90_58", "est_4_191")])
def test_un_tramo_cortado_no_se_cruza_y_se_dice(origen, destino, sin_red):
    fecha, segundos = _ahora_en_madrid()
    pedir = lambda **mas: cliente.get("/ruta", params={
        "origen": origen, "destino": destino, "fecha": fecha, "segundos": segundos,
        "para": f"{datetime.date.fromisoformat(fecha) + datetime.timedelta(days=1)}T12:00", **mas}).json()
    # Los dos extremos en el mismo tren: la de en medio no sale mientras esté cerrada.
    cruza = lambda datos: any({"est_4_191", "est_90_71"} <= set(recorrido) for _, recorrido in _lineas_y_tramos(datos))

    assert cruza(pedir()), "sin el corte, la buena es la L10: si no, esto no prueba nada"
    cortada = pedir(tramos=CORTE_L10)
    assert cortada["rutas"] and not cruza(cortada)
    assert cortada["tramosEvitados"] == [CORTE_L10]


@pytest.mark.parametrize("dia, cerrada", [((2027, 1, 12), True), ((2027, 4, 1), False)])
def test_en_santiago_bernabeu_no_se_para_mientras_siga_en_obras(dia, cerrada, sin_red, monkeypatch):
    """El corte de la L10 acaba el 11-1-2027; la estación sigue cerrada después."""
    ahora = ruta._medianoche_de_madrid(datetime.date(*dia)) + 10 * 3600
    monkeypatch.setattr(ruta, "time", types.SimpleNamespace(time=lambda: ahora))
    pedir = lambda origen, destino: cliente.get("/ruta", params={
        "origen": origen, "destino": destino, "fecha": str(datetime.date(*dia)), "segundos": 10 * 3600}).json()

    llega_en_metro = any(p["hasta"]["id"] == "est_4_192" for r in pedir("est_4_191", "est_4_192")["rutas"]
                         for p in r["pasos"] if p["tipo"] == "tren")
    assert llega_en_metro is not cerrada
    # Pero la L10 sí pasa por ella.
    assert any({"est_4_191", "est_90_71"} <= set(recorrido)
               for _, recorrido in _lineas_y_tramos(pedir("est_4_191", "est_90_71")))


def test_un_corte_de_otra_punta_no_se_menciona(sin_red):
    fecha, segundos = _ahora_en_madrid()
    datos = cliente.get("/ruta", params={
        "origen": "est_4_323", "destino": "est_90_58", "fecha": fecha, "segundos": segundos,
        "para": f"{datetime.date.fromisoformat(fecha) + datetime.timedelta(days=1)}T12:00", "tramos": CORTE_L10}).json()
    assert datos["rutas"] and datos["tramosEvitados"] == []


def test_un_corte_de_un_interurbano_no_revienta(sin_red):
    """Los ids de sus patrones ya llevan «~», que es lo que añade cada recorte."""
    paradas = next(l for l in ruta.LINEAS if l["id"] == "CRTM-8__191___")["sentidos"][0]["paradas"]
    pedir = lambda **mas: _planificar(origen=paradas[0], destino=paradas[-1], para="2026-12-09T18:00", **mas)
    assert any(l == "CRTM-8__191___" for l, _ in _lineas_y_tramos(pedir().json())), "si no, esto no prueba nada"
    tramo = f"CRTM-8__191___:{paradas[0]}:{paradas[3]}"
    assert pedir(tramos=tramo).json()["tramosEvitados"] == [tramo]


def test_tramos_mal_escritos_se_rechazan(sin_red):
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "est_4_323", "destino": "est_90_58", "fecha": fecha,
                                     "segundos": segundos, "tramos": "METRO-4__10___"})
    assert r.status_code == 422


def test_en_una_circular_se_corta_el_lado_corto():
    from backend.planificador import cortar_vias, vias_del_tramo

    # Dos vueltas seguidas, como la 6 y la 12 en el grafo.
    vuelta = ["a", "b", "c", "d", "e", "a", "b", "c", "d", "e", "a"]
    patrones = {"x": {"linea": "L", "tipo": "frecuencia", "paradas": vuelta, "acumulado": list(range(11))}}
    vias = vias_del_tramo(patrones, "L", "e", "b")
    assert vias == {frozenset("ea"), frozenset("ab")}
    trozos = [p["paradas"] for p in cortar_vias(patrones, "L", vias).values()]
    assert trozos == [["b", "c", "d", "e"], ["b", "c", "d", "e"]]


def test_un_semidirecto_de_cercanias_tampoco_cruza_el_corte():
    """No para en ninguno de los extremos del corte, y aun así pasa por él."""
    from backend.planificador import cortar_vias, vias_del_tramo

    linea = "CERCANIAS-X"
    patrones = {
        n: {"tipo": "horario", "linea": linea, "paradas": list(paradas), "viajes": [list(range(len(paradas)))]}
        for n, paradas in {"todas": "abcdef", "directo": "af", "semi": "abdf", "fuera": "ab"}.items()
    }
    vias = vias_del_tramo(patrones, linea, "d", "c")
    trozos = sorted("".join(p["paradas"]) for p in cortar_vias(patrones, linea, vias).values())
    assert trozos == ["ab", "ab", "abc", "def", "df"]


def test_un_corte_de_cercanias_llega_a_la_ruta(sin_red, monkeypatch):
    fecha, segundos = _ahora_en_madrid()
    ahora = int(time.time())
    paradas = ["cer_12006", "cer_12020", "cer_12023"]
    monkeypatch.setattr(ruta, "obtener_horario", lambda: {"generado": "corte-c9", "hasta": ahora + 86_400, "viajes": {
        "T": {"l": "CERCANIAS-C9", "p": [[p, ahora + 600 * n] for n, p in enumerate(paradas, 1)]}}})
    pedir = lambda **mas: cliente.get("/ruta", params={
        "origen": paradas[0], "destino": paradas[2], "fecha": fecha, "segundos": segundos, **mas}).json()
    en_tren = lambda datos: any(l == "CERCANIAS-C9" for l, _ in _lineas_y_tramos(datos))

    assert en_tren(pedir()), "sin el corte tiene que ir en la C9: si no, esto no prueba nada"
    corte = f"CERCANIAS-C9:{paradas[0]}:{paradas[2]}"
    cortada = pedir(tramos=corte)
    assert not en_tren(cortada)
    assert cortada["tramosEvitados"] == [corte]


def test_una_linea_no_se_coge_en_la_parada_que_tiene_suprimida(sin_red, monkeypatch):
    """Aviso real de la EMT (4-12-2026): la línea 37 suprime la parada 1381."""
    recorrido = next(s["paradas"] for s in ruta.LINEAS_POR_ID["EMT-037"]["sentidos"] if "1381" in s["paradas"])
    dia = datetime.date(2027, 1, 12)
    ahora = ruta._medianoche_de_madrid(dia) + 10 * 3600
    monkeypatch.setattr(ruta, "time", types.SimpleNamespace(time=lambda: ahora))

    def donde_se_coge_la_37(**mas):
        # Sin Metro, que ahí gana casi siempre y taparía el autobús.
        datos = cliente.get("/ruta", params={
            "origen": "1381", "destino": recorrido[recorrido.index("1381") + 10], "cerradas": "METRO",
            "fecha": str(dia), "segundos": 10 * 3600, **mas}).json()
        return {p["desde"]["id"] for r in datos["rutas"] for p in r["pasos"]
                if p["tipo"] == "tren" and p["linea"]["id"] == "EMT-037"}

    assert "1381" in donde_se_coge_la_37(), "sin el aviso se coge ahí: si no, esto no prueba nada"
    # Se sigue usando la línea, pero desde otra parada.
    sin_ella = donde_se_coge_la_37(sin_parada="EMT-037:1381")
    assert sin_ella and "1381" not in sin_ella
    # La de otra línea no le quita la suya.
    assert "1381" in donde_se_coge_la_37(sin_parada="EMT-149:1381")


def test_sin_parada_mal_escrito_se_rechaza(sin_red):
    fecha, segundos = _ahora_en_madrid()
    r = cliente.get("/ruta", params={"origen": "est_4_323", "destino": "est_90_58", "fecha": fecha,
                                     "segundos": segundos, "sin_parada": "1381"})
    assert r.status_code == 422


def test_el_reloj_de_madrid_no_depende_de_la_zona_del_servidor():
    from backend.comun import reloj_de_madrid
    for texto, utc in (("2026-12-24 00:30", "2026-12-23 23:30"), ("2026-07-01 01:15", "2026-06-30 23:15"),
                       ("2026-12-24 20:30", "2026-12-24 19:30")):
        epoch = datetime.datetime.fromisoformat(utc + "+00:00").timestamp()
        assert reloj_de_madrid(epoch) == datetime.datetime.fromisoformat(texto)

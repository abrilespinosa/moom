"""
Tests del planificador de Metro (backend/planificador_metro.py y /metro/ruta).

Corren sobre grafo_metro.json, que va versionado: no necesitan el GTFS crudo
ni red. Las estaciones se citan por id porque los nombres cambian de forma
con cada arreglo de mayúsculas.
"""

from fastapi.testclient import TestClient

from backend.main import app
from backend.planificador_metro import calcular_rutas, cargar_grafo

cliente = TestClient(app)

PLAZA_DE_CASTILLA = "est_90_21"
MONCLOA = "est_90_14"
SOL = "est_90_58"
GRAN_VIA = "est_4_11"
TIRSO_DE_MOLINA = "est_4_13"
PITIS = "est_4_154"
HOSPITAL_DEL_HENARES = "est_4_296"
EL_CASAR = "est_4_228"


def lineas(ruta):
    return [t["linea"] for t in ruta["tramos"]]


def estaciones_pisadas(ruta):
    return {p for t in ruta["tramos"] for p in t["paradas"]}


def test_los_ids_de_los_tests_son_las_estaciones_que_dicen():
    """
    Si un volcado nuevo renumera, que falle aquí y no con un error raro. Se
    comprueba el NOMBRE y no solo que el id exista: est_4_15 existe, pero no
    es Gran Vía, y con él los tests pasaban o fallaban por motivos ajenos.
    """
    from backend.main import PARADAS_POR_ID

    esperados = {
        PLAZA_DE_CASTILLA: "Plaza de Castilla", MONCLOA: "Moncloa", SOL: "Sol",
        GRAN_VIA: "Gran V", TIRSO_DE_MOLINA: "Tirso de Molina", PITIS: "Pitis",
        HOSPITAL_DEL_HENARES: "Hospital del Henares", EL_CASAR: "El Casar",
    }
    for id_, nombre in esperados.items():
        assert nombre.lower() in PARADAS_POR_ID[id_]["nombre"].lower(), (id_, PARADAS_POR_ID[id_]["nombre"])


def test_todas_las_lineas_estan_y_la_3_va_marcada_como_estimada():
    grafo = cargar_grafo()
    lineas_del_grafo = {s["linea"] for s in grafo["servicios"].values()}
    assert len(lineas_del_grafo) == 13

    linea_3 = [s for s in grafo["servicios"].values() if s["linea"] == "4__3___"]
    assert linea_3 and all(s["estimada"] for s in linea_3)
    assert not any(s["estimada"] for s in grafo["servicios"].values() if s["linea"] != "4__3___")


def test_las_rutas_salen_ordenadas_y_sin_repetir_lineas():
    rutas = calcular_rutas(PLAZA_DE_CASTILLA, MONCLOA)

    assert 2 <= len(rutas) <= 4
    assert [r["segundos"] for r in rutas] == sorted(r["segundos"] for r in rutas)
    # Dos alternativas con las mismas líneas solo cambiarían dónde se hace
    # el transbordo: la especificación pide quitarlas.
    firmas = [tuple(t["servicio"] for t in r["tramos"]) for r in rutas]
    assert len(firmas) == len(set(firmas))


def test_el_tiempo_total_es_la_suma_de_sus_partes():
    for ruta in calcular_rutas(PLAZA_DE_CASTILLA, MONCLOA):
        partes = ruta["esperaInicial"] + sum(t["segundos"] for t in ruta["tramos"]) + sum(
            t["segundos"] for t in ruta["transbordos"]
        )
        assert abs(ruta["segundos"] - partes) <= len(ruta["tramos"]) + 1  # redondeos


def test_una_linea_cerrada_no_aparece_en_ninguna_ruta():
    rutas = calcular_rutas(PLAZA_DE_CASTILLA, MONCLOA, cerradas=["4__6___", "4__10___"])

    assert rutas
    for ruta in rutas:
        assert "4__6___" not in lineas(ruta) and "4__10___" not in lineas(ruta)


def test_estacion_cortada_no_se_pisa():
    """Con la vía cortada en Sol, la L1 deja de unir Gran Vía y Tirso."""
    rutas = calcular_rutas(GRAN_VIA, TIRSO_DE_MOLINA, tachadas=[SOL], modo_tachadas="corte")

    assert rutas
    for ruta in rutas:
        assert SOL not in estaciones_pisadas(ruta)
    assert lineas(rutas[0]) != ["4__1___"]


def test_estacion_de_paso_se_cruza_pero_no_se_transborda_en_ella():
    """Sin parar en Sol, la L1 sigue siendo directa; transbordar allí, no."""
    rutas = calcular_rutas(GRAN_VIA, TIRSO_DE_MOLINA, tachadas=[SOL], modo_tachadas="paso")

    assert lineas(rutas[0]) == ["4__1___"]
    for ruta in rutas:
        assert SOL not in {t["estacion"] for t in ruta["transbordos"]}


def test_origen_tachado_no_tiene_ruta():
    assert calcular_rutas(SOL, MONCLOA, tachadas=[SOL]) == []


def test_menos_transbordos_nunca_da_mas_que_la_mas_rapida():
    rapida = calcular_rutas(PITIS, EL_CASAR)[0]
    menos = calcular_rutas(PITIS, EL_CASAR, criterio="menos_transbordos")[0]

    assert len(menos["transbordos"]) <= len(rapida["transbordos"])


def test_la_7_partida_obliga_a_cambiar_de_tren_en_estadio_metropolitano():
    """
    MetroEste es otro tren aunque la línea se llame igual: el cambio no
    camina pero sí espera. Si los dos tramos se fundieran, saldría un viaje
    directo y más corto de lo real.
    """
    ruta = calcular_rutas(PITIS, HOSPITAL_DEL_HENARES)[0]

    assert lineas(ruta) == ["4__7___", "4__7___"]
    assert ruta["transbordos"][0]["segundos"] > 0


def test_la_espera_inicial_fija_se_respeta():
    ruta = calcular_rutas(PLAZA_DE_CASTILLA, MONCLOA, espera_inicial=0)[0]
    assert ruta["esperaInicial"] == 0


def test_la_linea_3_sale_como_estimada():
    ruta = calcular_rutas(EL_CASAR, MONCLOA)[0]
    assert ruta["estimada"] and ruta["tramos"][0]["estimado"]


def test_el_endpoint_resuelve_nombres_y_valida():
    respuesta = cliente.get(f"/metro/ruta?origen={PLAZA_DE_CASTILLA}&destino={MONCLOA}")
    assert respuesta.status_code == 200
    primera_parada = respuesta.json()["rutas"][0]["tramos"][0]["paradas"][0]
    assert primera_parada["id"] == PLAZA_DE_CASTILLA and primera_parada["nombre"]

    assert cliente.get(f"/metro/ruta?origen=est_x&destino={MONCLOA}").status_code == 404
    assert cliente.get(f"/metro/ruta?origen={SOL}&destino={MONCLOA}&cerradas=4__99___").status_code == 404
    assert cliente.get(f"/metro/ruta?origen={SOL}&destino={MONCLOA}&modo_tachadas=x").status_code == 422


def test_cada_tramo_dice_hacia_donde_va_el_tren():
    """
    Lo que se lee en el andén. De Gran Vía a Tirso por la L1 se va hacia
    Valdecarros; por la circular L6 no hay cabecera y tiene que salir None,
    no la última estación que se ha visitado al dar la vuelta.
    """
    from backend.main import PARADAS_POR_ID

    tramo = calcular_rutas(GRAN_VIA, TIRSO_DE_MOLINA)[0]["tramos"][0]
    assert "valdecarros" in PARADAS_POR_ID[tramo["hacia"]]["nombre"].lower()

    circular = [t for r in calcular_rutas(PLAZA_DE_CASTILLA, MONCLOA) for t in r["tramos"] if t["linea"] == "4__6___"]
    assert circular and all(t["hacia"] is None for t in circular)

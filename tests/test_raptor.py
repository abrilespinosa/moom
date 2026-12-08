"""
El algoritmo RAPTOR de backend/planificador.py sobre una red de juguete,
pensada para que cada test distinga una regla concreta:

        L1 (horario)            L2 (horario)
    A ──────────────── B ─────────────────── D
    │   sale 1000, 2000   sale 1500, 1600    │
    │   llega a B 300 s después              │
    │   y a C 600 s después    C ── pasillo 300 s ── E
    │                                        │
    └──────────── M (frecuencia) ────────────┘
         cada 600 s, tarda 1500 s de A a D

Horas en segundos desde medianoche. Se sale de A a las 900.
"""

from backend.planificador import CAMBIO_DE_ANDEN, raptor

PATRONES = {
    "L1": {"tipo": "horario", "paradas": ["A", "B", "C"], "viajes": [[1000, 1300, 1600], [2000, 2300, 2600]]},
    "L2": {"tipo": "horario", "paradas": ["B", "D"], "viajes": [[1500, 1700], [1600, 1800]]},
    "M": {"tipo": "frecuencia", "paradas": ["A", "D"], "intervalo": 600, "acumulado": [0, 1500]},
}
PASILLOS = {"C": [("E", 300)], "E": [("C", 300)]}


def test_mas_trenes_solo_si_se_llega_antes():
    rutas = raptor(PATRONES, PASILLOS, {"A": 900}, {"D": 0})
    # Directo en M: 900 + 600 de espera + 1500 = 3000.
    # Con un transbordo, L1 y L2: 1800. Las dos valen: una es más cómoda,
    # la otra más rápida.
    assert [(r["trenes"], r["llegada"]) for r in rutas] == [(1, 3000), (2, 1800)]


def test_el_cambio_de_anden_hace_perder_el_tren_justo():
    # L1 llega a B a las 1300. Sin el cambio de andén (240 s) se cogería el
    # L2 de las 1500; con él ya no da tiempo (1540) y toca el de las 1600.
    assert CAMBIO_DE_ANDEN > 200
    ruta = raptor(PATRONES, PASILLOS, {"A": 900}, {"D": 0})[-1]
    assert ruta["pasos"][1] == {"tipo": "tren", "patron": "L2", "desde": "B", "hasta": "D", "salida": 1600, "llegada": 1800}


def test_la_frecuencia_espera_el_intervalo_entero():
    # Media espera daría 2700; se supone que el tren se acaba de ir.
    sin_l1 = {k: v for k, v in PATRONES.items() if k != "L1"}
    assert raptor(sin_l1, PASILLOS, {"A": 900}, {"D": 0})[0]["llegada"] == 3000


def test_se_llega_andando_por_un_pasillo():
    ruta = raptor(PATRONES, PASILLOS, {"A": 900}, {"E": 0})[0]
    assert ruta["llegada"] == 1900
    assert [p["tipo"] for p in ruta["pasos"]] == ["tren", "pasillo"]


def test_una_ruta_con_mas_trenes_que_no_mejora_no_sale():
    # Si a D se pudiera llegar directo a las 1700, la de dos trenes (1800)
    # sobra.
    rapido = dict(PATRONES, M={**PATRONES["M"], "intervalo": 0, "acumulado": [0, 800]})
    rutas = raptor(rapido, PASILLOS, {"A": 900}, {"D": 0})
    assert [(r["trenes"], r["llegada"]) for r in rutas] == [(1, 1700)]


def test_sin_tren_posible_no_hay_ruta():
    # Pasado el último L1 y sin M: nada.
    sin_m = {k: v for k, v in PATRONES.items() if k != "M"}
    assert raptor(sin_m, PASILLOS, {"A": 2500}, {"D": 0}) == []


def test_con_varios_destinos_cuenta_el_paseo_final():
    # E está a 0 s del destino final y D a 500. En un tren se llega a E a
    # las 1900; con dos, a D a las 1800, pero con su paseo son 2300: peor,
    # y no debe salir. La poda por hora de llegada sola no lo ve, porque
    # compara 1800 con 1900 sin el paseo.
    rutas = raptor(PATRONES, PASILLOS, {"A": 900}, {"D": 500, "E": 0})
    assert [(r["trenes"], r["llegada"]) for r in rutas] == [(1, 1900)]

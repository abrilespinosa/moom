"""
Los adaptadores de backend/planificador.py: de los datos de cada red a los
patrones de RAPTOR. Sin red: Metro y Metro Ligero salen de los JSON
precalculados; Cercanías, de un horario de mentira con su mismo formato.
"""

import datetime
import json
import os

import pytest

from backend.gtfs_loader import DIRECTORIO_PRECALCULADO, cargar_todas_las_paradas
from backend.planificador import (
    METRO_ABRE,
    _recorridos_de_servicio,
    leer_ajustes,
    pasillos,
    patrones_cercanias,
    patrones_ligero,
    patrones_metro,
    raptor,
    servicios_del_dia,
)
from backend.planificador import cargar_grafo

with open(os.path.join(DIRECTORIO_PRECALCULADO, "metro_ligero_horario.json"), encoding="utf-8") as _a:
    LIGERO = json.load(_a)

# Medianoche de Madrid del martes 2026-12-08 (festivo) en epoch: 23:00 UTC
# del día 7. Fija, para no depender de tzdata.
FESTIVO = datetime.date(2026, 12, 8)
MEDIANOCHE = 1796684400


def _ida_y_vuelta(*pares):
    return [[a, b, 60] for a, b in pares] + [[b, a, 60] for a, b in pares]


def test_linea_recta_da_ida_y_vuelta():
    ida, vuelta = _recorridos_de_servicio(_ida_y_vuelta(("A", "B"), ("B", "C")))
    assert ida == ["A", "B", "C"] and vuelta == ["C", "B", "A"]


def test_linea_circular_da_dos_vueltas_en_cada_sentido():
    ida, vuelta = _recorridos_de_servicio(_ida_y_vuelta(("A", "B"), ("B", "C"), ("C", "A")))
    assert ida == ["A", "B", "C", "A", "B", "C", "A"]
    assert vuelta == ["A", "C", "B", "A", "C", "B", "A"]


def test_cada_servicio_de_metro_sale_en_dos_sentidos():
    patrones = patrones_metro(cargar_grafo(), MEDIANOCHE)
    assert len(patrones) == 2 * len(cargar_grafo()["servicios"])
    # La 6 es circular: en su patrón aparece dos veces cada estación.
    seis = next(p for p in patrones.values() if p["linea"] == "METRO-4__6___")
    assert len(seis["paradas"]) == 2 * len(set(seis["paradas"])) + 1


def test_el_festivo_usa_el_horario_de_domingo():
    # 2026-12-08 es la Inmaculada, martes. calendar_dates lo cambia.
    assert servicios_del_dia(LIGERO, FESTIVO) == {"10_I13"}
    assert servicios_del_dia(LIGERO, datetime.date(2026, 12, 9)) == {"10_I14"}


def test_los_tranvias_de_pasada_la_medianoche_de_ayer_estan():
    patrones = patrones_ligero(LIGERO, FESTIVO, MEDIANOCHE)
    madrugada = [
        v[0] for p in patrones.values() for v in p["viajes"]
        if MEDIANOCHE <= v[0] < MEDIANOCHE + 3 * 3600
    ]
    assert madrugada, "sin los de ayer, a las 0:30 no habría Metro Ligero"


def test_metro_cerrado_espera_a_que_abra():
    patrones = patrones_metro(cargar_grafo(), MEDIANOCHE)
    red = pasillos(cargar_todas_las_paradas(), leer_ajustes())
    # Sol a Callao a las 3:00: el primer tren sale pasadas las 6:00.
    rutas = raptor(patrones, red, {"est_90_58": MEDIANOCHE + 3 * 3600}, {"est_4_49": 0})
    assert rutas and rutas[0]["pasos"][0]["salida"] > MEDIANOCHE + METRO_ABRE


def test_cercanias_agrupa_por_linea_y_paradas():
    horario = {"viajes": {
        "a": {"l": "CERCANIAS-C3", "p": [["cer_1", 100], ["cer_2", 200]]},
        "b": {"l": "CERCANIAS-C3", "p": [["cer_1", 50], ["cer_2", 150]]},
        "c": {"l": "CERCANIAS-C3", "p": [["cer_1", 70], ["cer_3", 90], ["cer_2", 170]]},
    }}
    patrones = sorted(patrones_cercanias(horario).values(), key=lambda p: len(p["paradas"]))
    assert patrones[0]["viajes"] == [[50, 150], [100, 200]]  # ordenados
    assert patrones[1]["paradas"] == ["cer_1", "cer_3", "cer_2"]


@pytest.mark.parametrize("dia", [FESTIVO, datetime.date(2026, 12, 9)])
def test_de_alsacia_a_aravaca_acaba_en_metro_ligero(dia):
    # Con Metro y Metro Ligero, sin Cercanías: la única forma es la 10 hasta
    # Colonia Jardín y la ML2. Si se rompe el pasillo de Colonia Jardín, la
    # hora del tranvía o el cambio de día, aquí no sale ruta.
    patrones = {
        **patrones_metro(cargar_grafo(), MEDIANOCHE),
        **patrones_ligero(LIGERO, dia, MEDIANOCHE),
    }
    red = pasillos(cargar_todas_las_paradas(), leer_ajustes())
    rutas = raptor(patrones, red, {"est_4_323": MEDIANOCHE + 18 * 3600}, {"est_10_23": 0})
    assert rutas
    ultimo = [p for p in rutas[-1]["pasos"] if p["tipo"] == "tren"][-1]
    assert patrones[ultimo["patron"]]["linea"] == "METRO-10__ML2___"


# Los dos de abajo vienen de los tests del planificador antiguo
# (test_planificador_metro.py), borrado con él el 2026-12-09: vigilan el grafo
# de Metro, que el planificador nuevo sigue usando.


def test_todas_las_lineas_estan_y_la_3_va_marcada_como_estimada():
    grafo = cargar_grafo()
    assert len({s["linea"] for s in grafo["servicios"].values()}) == 13
    linea_3 = [s for s in grafo["servicios"].values() if s["linea"] == "4__3___"]
    assert linea_3 and all(s["estimada"] for s in linea_3)
    assert not any(s["estimada"] for s in grafo["servicios"].values() if s["linea"] != "4__3___")


def test_la_7_partida_obliga_a_cambiar_de_tren():
    """
    MetroEste es otro tren aunque la línea se llame igual: de Pitis a Hospital
    del Henares hay que cambiar. Si los dos tramos se fundieran, saldría un
    viaje directo y más corto de lo real.
    """
    patrones = patrones_metro(cargar_grafo(), MEDIANOCHE)
    red = pasillos(cargar_todas_las_paradas(), leer_ajustes())
    rutas = raptor(patrones, red, {"est_4_154": MEDIANOCHE + 12 * 3600}, {"est_4_296": 0})
    trenes = [p for p in rutas[0]["pasos"] if p["tipo"] == "tren"]
    assert [patrones[p["patron"]]["linea"] for p in trenes] == ["METRO-4__7___"] * 2
    assert trenes[0]["patron"] != trenes[1]["patron"]

"""
El desfase de las horas del GTFS de Metro Ligero (ver la cabecera de
desfase_del_volcado en scripts/precalcular_metro_ligero.py).
"""

import pytest

from scripts.precalcular_metro_ligero import desfase_del_volcado

# (stop_sequence, estación, segundos de stop_times), como los deja horario().
VIAJES = {
    "10_I14-510_2023I14_06:05:00_1_115_10__51___": [(2, "b", 5 * 3600 + 7 * 60), (1, "a", 5 * 3600 + 5 * 60)],
    "10_I14-510_2023I14_23:50:00_2_115_10__51___": [(1, "b", 22 * 3600 + 50 * 60)],
}


def test_el_desfase_se_mide_con_la_hora_del_trip_id():
    # La primera parada es la de menor stop_sequence, no la primera fila.
    assert desfase_del_volcado(VIAJES) == 3600


def test_un_volcado_con_desfases_distintos_para_el_script():
    # Lo que pasaría si un volcado mezclara viajes de invierno y de verano.
    mezclado = {**VIAJES, "10_I14-510_2023I14_12:00:00_1_115_10__51___": [(1, "a", 10 * 3600)]}
    with pytest.raises(SystemExit):
        desfase_del_volcado(mezclado)

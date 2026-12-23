"""
La ML1: el CRTM no siempre da sus tiempos, y lo que falta sale del horario.
"""

import datetime

import pytest

from backend.comun import medianoche_de_madrid
from backend.endpoints.metro import completar_con_horario

MIERCOLES = medianoche_de_madrid(datetime.date(2026, 12, 9))
A_LAS_DIEZ = MIERCOLES + 10 * 3600


def tranvia(destino, linea="10__ML1___"):
    return {"line": {"codLine": linea}, "destinationStop": {"codStop": destino}}


def test_sin_tiempos_salen_los_dos_sentidos_del_horario():
    grupos = completar_con_horario("est_10_4", [], A_LAS_DIEZ)

    assert {g["destino"] for g in grupos} == {"Pinar de Chamartín", "Las Tablas"}
    for grupo in grupos:
        horas = [datetime.datetime.fromisoformat(h).timestamp() for h in grupo["tiempos"]]
        assert grupo["programado"] and grupo["linea"] == "ML1"
        assert horas == sorted(horas) and len(horas) == 3
        assert all(A_LAS_DIEZ <= h <= A_LAS_DIEZ + 3600 for h in horas)


def test_el_sentido_que_da_el_crtm_no_se_toca():
    grupos = completar_con_horario("est_10_4", [tranvia("10_1")], A_LAS_DIEZ)

    assert [g["destino"] for g in grupos] == ["Las Tablas"]


def test_en_la_cabecera_solo_salen_los_que_se_van():
    grupos = completar_con_horario("est_10_1", [tranvia("4_1", "4__1___")], A_LAS_DIEZ)

    assert [g["destino"] for g in grupos] == ["Las Tablas"]


@pytest.mark.parametrize("estacion", ["est_10_21", "est_4_323"])
def test_las_demas_lineas_no_se_rellenan(estacion):
    assert completar_con_horario(estacion, [], A_LAS_DIEZ) == []


def test_pasada_la_medianoche_siguen_los_de_la_noche_y_luego_nada():
    # Cierra hacia la 1:40: esos tranvías son del día de servicio anterior.
    assert completar_con_horario("est_10_4", [], MIERCOLES + 20 * 60)
    assert completar_con_horario("est_10_4", [], MIERCOLES + 3 * 3600) == []

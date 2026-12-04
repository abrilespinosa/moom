"""El troceado de las calles peatonales (scripts/precalcular_peatonal.py)."""

from scripts.precalcular_peatonal import codificar, trocear


def test_una_via_que_cruza_el_borde_va_en_las_dos_celdas_con_el_mismo_punto():
    # Tres puntos en enteros de 1e-5 grados: el segundo tramo cruza de la
    # celda (4041, -370) a la (4042, -370).
    via = [(4041900, -369990), (4041990, -369990), (4042010, -369990)]
    celdas = {(4041, -370), (4042, -370)}

    tramos = trocear({1: via}, celdas)

    assert tramos[(4041, -370)] == [via]
    # La celda de arriba lleva el tramo que la cruza entero, así que el punto
    # del borde es exactamente el mismo en las dos: por ahí se unen.
    assert tramos[(4042, -370)] == [[via[1], via[2]]]


def test_las_celdas_que_no_hacen_falta_no_se_escriben():
    via = [(4041900, -369990), (4041990, -369990)]
    assert trocear({1: via}, {(9999, 9999)}) == {}


def test_la_codificacion_guarda_el_primer_punto_y_las_diferencias():
    assert codificar([(4041000, -370000), (4041100, -370000), (4041100, -369900)]) == [
        4041000, -370000, 100, 0, 0, 100,
    ]

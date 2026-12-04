"""La simplificación de las formas de línea (scripts/precalcular_formas.py)."""

from scripts.precalcular_formas import simplificar


def test_una_recta_se_queda_en_sus_dos_extremos():
    recta = [(40.4, -3.7 + i * 0.0001) for i in range(50)]
    assert simplificar(recta) == [recta[0], recta[-1]]


def test_una_esquina_no_se_corta():
    # Una L de unos 200 m por lado: el vértice está a ~140 m de la recta que
    # une los extremos, muy por encima de la tolerancia de 5 m.
    ida = [(40.4, -3.7 + i * 0.0002) for i in range(12)]
    vuelta = [(40.4 + i * 0.0002, ida[-1][1]) for i in range(1, 12)]
    resultado = simplificar(ida + vuelta)
    assert ida[-1] in resultado
    assert len(resultado) == 3

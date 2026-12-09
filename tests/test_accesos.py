"""
Los accesos de Metro del planificador (scripts/precalcular_accesos.py).

El horario especial se escribe a mano en accesos_horario.csv y llega al
navegador por frontend/datos/accesos_metro.json: si alguien toca el CSV y no
regenera el JSON, el cambio no llega y nada falla.
"""

import json

from scripts.precalcular_accesos import SALIDA, precalcular


def test_el_json_esta_al_dia_con_el_csv():
    with open(SALIDA, encoding="utf-8") as archivo:
        assert json.load(archivo) == json.loads(json.dumps(precalcular())), (
            "regenera con: python -m scripts.precalcular_accesos"
        )


def test_princesa_pares_en_moncloa_cierra_a_las_21_40():
    accesos = precalcular()["est_90_14"]
    princesa = [a for a in accesos if a[2] == "Princesa"]
    assert princesa and princesa[0][3:] == [6 * 3600, 21 * 3600 + 40 * 60]
    # Las demás bocas de Moncloa abren lo que Metro.
    assert all(a[3] is None for a in accesos if a[2] != "Princesa")

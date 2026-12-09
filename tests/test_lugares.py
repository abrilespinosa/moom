"""
frontend/datos/lugares.json, el destino del planificador (lo genera
scripts/precalcular_lugares.py). Un volcado de OpenStreetMap nuevo puede
perder sitios en silencio: el Prado y el Retiro desaparecieron en la primera
versión porque son polígonos compuestos y no se leían.
"""

import json
import os

LUGARES = os.path.join(os.path.dirname(__file__), "..", "frontend", "datos", "lugares.json")

with open(LUGARES, encoding="utf-8") as _archivo:
    DATOS = json.load(_archivo)


def test_cada_fila_tiene_nombre_coordenadas_tipo_y_zona():
    zonas = len(DATOS["zonas"])
    for nombre, lat, lon, tipo, zona, *conocido in DATOS["lugares"]:
        assert nombre and isinstance(tipo, str)
        # La sexta columna solo existe para marcar los conocidos.
        assert conocido in ([], [1]), nombre
        # La Comunidad de Madrid, con margen.
        assert 39.8 < lat < 41.2 and -4.7 < lon < -2.9, nombre
        assert zona is None or 0 <= zona < zonas


def test_estan_los_sitios_que_mas_se_buscan():
    nombres = {(f[0], f[3]) for f in DATOS["lugares"]}
    for esperado in [
        ("Museo del Prado", "museo"),
        ("Parque del Retiro", "parque"),
        ("Faunia", "parque"),
        ("Templo de Debod", "museo"),  # el que lleva Wikidata en OSM
        ("Aeropuerto Adolfo Suárez Madrid-Barajas", "transporte"),
        ("Calle de Alcalá", "calle"),
    ]:
        assert esperado in nombres, esperado


def test_no_trae_supermercados():
    # Se quitaron a propósito: 1.776 «Mercadona» y «Dia» tapaban lo que se
    # busca. Si vuelven, que sea decidido.
    assert not any(f[0] == "Mercadona" for f in DATOS["lugares"])


def test_los_conocidos_llevan_su_marca():
    """La marca (Wikipedia o Wikidata en OSM) es la que sube el Museo del
    Prado por encima de una placa con «Prado» en el nombre."""
    conocidos = {f[0] for f in DATOS["lugares"] if len(f) == 6}
    for nombre in ["Museo del Prado", "Parque del Retiro", "Aeropuerto Adolfo Suárez Madrid-Barajas"]:
        assert nombre in conocidos, nombre
    assert 1000 < len(conocidos) < len(DATOS["lugares"]) / 2

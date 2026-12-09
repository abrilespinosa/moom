"""
Tests de la unión de BiciMAD (ver backend/bicimad_client.py). Datos de
mentira con la forma del GBFS real: ninguno sale a la red.
"""

from backend.endpoints.bicimad import estaciones_bicimad

CATALOGO = [
    {"station_id": "1", "name": "1 - Puerta del Sol A", "lat": 40.4168812345, "lon": -3.7038312345},
    {"station_id": "2", "name": "2 - Metro Callao", "lat": 40.4204, "lon": -3.70569},
    {"station_id": "3", "name": "3 - Sin estado", "lat": 40.42, "lon": -3.70},
]
DISPONIBILIDAD = [
    {"station_id": "2", "num_bikes_available": 0, "num_docks_available": 19,
     "is_installed": True, "is_renting": False, "is_returning": False},
    {"station_id": "1", "num_bikes_available": 5, "num_docks_available": 0,
     "is_installed": True, "is_renting": True, "is_returning": True},
]


def test_une_por_station_id_y_no_por_posicion():
    # La disponibilidad viene en otro orden: unir por posición cruzaría datos.
    por_id = {e["id"]: e for e in estaciones_bicimad(CATALOGO, DISPONIBILIDAD)}

    assert por_id["1"]["bicis"] == 5 and por_id["1"]["anclajes"] == 0
    assert por_id["2"]["bicis"] == 0 and por_id["2"]["anclajes"] == 19


def test_fuera_de_servicio_no_alquila_ni_devuelve():
    por_id = {e["id"]: e for e in estaciones_bicimad(CATALOGO, DISPONIBILIDAD)}

    assert por_id["2"]["alquila"] is False and por_id["2"]["devuelve"] is False
    assert por_id["1"]["alquila"] is True and por_id["1"]["devuelve"] is True


def test_sin_disponibilidad_es_desconocido_y_no_cero():
    tercera = estaciones_bicimad(CATALOGO, DISPONIBILIDAD)[2]

    assert tercera["bicis"] is None and tercera["anclajes"] is None
    assert tercera["alquila"] is False


def test_redondea_las_coordenadas():
    primera = estaciones_bicimad(CATALOGO, DISPONIBILIDAD)[0]

    assert primera["lat"] == 40.41688 and primera["lon"] == -3.70383

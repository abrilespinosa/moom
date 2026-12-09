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


def test_la_estacion_virtual_se_marca():
    # Sin la marca, sus «0 anclajes libres» se leen como base llena.
    catalogo = [{"station_id": "9", "name": "Parking Recoletos - Estación Virtual",
                 "lat": 40.42, "lon": -3.69, "is_virtual_station": True}]
    estado = [{"station_id": "9", "num_bikes_available": 0, "num_docks_available": 0,
               "is_installed": True, "is_renting": True, "is_returning": True,
               "last_reported": 0}]
    (virtual,) = estaciones_bicimad(catalogo, estado)

    assert virtual["virtual"] is True
    # last_reported 0 es «no lo dice», no un dato de 1970 con 56 años de retraso.
    assert virtual["reportado"] is None
    assert estaciones_bicimad(CATALOGO, DISPONIBILIDAD)[0]["virtual"] is False


def test_un_json_que_no_es_gbfs_da_503_y_no_500(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.endpoints import bicimad
    from backend.main import app

    monkeypatch.setattr(bicimad, "obtener_catalogo", lambda: {"error": "mantenimiento"})
    monkeypatch.setattr(bicimad, "obtener_disponibilidad", lambda: {"error": "mantenimiento"})

    assert TestClient(app).get("/bicimad").status_code == 503

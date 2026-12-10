"""
/direcciones: los números de portal, de CartoCiudad. Sin red: se sustituye
buscar_candidatos en el módulo que la usa.
"""

import pytest
from fastapi.testclient import TestClient

from backend.endpoints import direcciones as modulo
from backend.main import app

cliente = TestClient(app)


def _portal(direccion, numero, provincia="Madrid", lat=40.42, lng=-3.70, muni="Madrid"):
    return {"type": "portal", "address": direccion, "portalNumber": numero,
            "province": provincia, "muni": muni, "lat": lat, "lng": lng}


def test_las_variantes_anaden_madrid_y_el_tipo_de_via():
    assert modulo.variantes("gran via 28") == ["gran via 28", "gran via 28, madrid", "calle gran via 28, madrid"]
    # Con tipo de vía no se le pone otro; con municipio, se deja tal cual.
    assert modulo.variantes("paseo del prado 8") == ["paseo del prado 8", "paseo del prado 8, madrid"]
    assert modulo.variantes("mayor 5, alcalá de henares") == ["mayor 5, alcalá de henares"]


def test_el_numero_es_el_ultimo_antes_del_municipio():
    assert modulo.numero_escrito("calle dos de mayo 5") == 5
    assert modulo.numero_escrito("mayor 12, tres cantos") == 12
    assert modulo.numero_escrito("gran via") is None


def test_solo_portales_de_madrid_con_ese_numero_y_el_exacto_primero():
    candidatos = [
        _portal("CALLE GRAN VIA 28, Almazán", 28, provincia="Soria"),
        {"type": "toponimo", "address": "FUNDACION [GRAN VIA 27], Madrid", "province": "Madrid"},
        _portal("CALLE GRAN VIA 28 B, Madrid", 28, lng=-3.70246),
        _portal("CALLE GRAN VIA 29, Madrid", 29),
        _portal("CALLE GRAN VIA 28, Madrid", 28, lng=-3.70197),
        _portal("CALLE GRAN VIA 28, Madrid", 28, lng=-3.70197),  # de otra variante
    ]
    portales = modulo.portales_de(candidatos, 28)
    assert [p["nombre"] for p in portales] == ["Calle Gran Via 28", "Calle Gran Via 28 B"]
    assert portales[0]["zona"] == "Madrid"


def test_el_endpoint_pregunta_todas_las_variantes(monkeypatch):
    preguntas = []

    def falso(texto, limite=15):
        preguntas.append(texto)
        return [_portal("CALLE GRAN VIA 28, Madrid", 28)] if texto.startswith("calle") else []

    monkeypatch.setattr(modulo, "buscar_candidatos", falso)
    modulo._cache.clear()
    respuesta = cliente.get("/direcciones", params={"q": "gran  via 28"})
    assert respuesta.status_code == 200
    assert respuesta.headers["cache-control"] == "no-store"
    assert respuesta.json()["direcciones"][0]["nombre"] == "Calle Gran Via 28"
    assert sorted(preguntas) == sorted(modulo.variantes("gran via 28"))


@pytest.mark.parametrize("q", ["gran via", "ab", "x" * 101])
def test_sin_numero_o_fuera_de_medida_no_sale_a_la_red(monkeypatch, q):
    monkeypatch.setattr(modulo, "buscar_candidatos", lambda *a, **k: pytest.fail("salió a la red"))
    assert cliente.get("/direcciones", params={"q": q}).status_code == 422

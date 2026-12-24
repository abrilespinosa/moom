"""json_acotado: el tope de tamaño de lo que mandan los proveedores."""

import io

import pytest
import requests

from backend.http_acotado import json_acotado


def _respuesta(cuerpo, charset=None):
    r = requests.Response()
    r.status_code = 200
    r.url = "https://proveedor.example/datos?secreto=1"
    r.raw = io.BytesIO(cuerpo)
    r.encoding = charset
    return r


def test_lee_el_json_como_requests():
    assert json_acotado(_respuesta(b'{"a": [1, 2]}'), 5) == {"a": [1, 2]}
    assert json_acotado(_respuesta('{"n": "Fuencarral-El Pardo ñ"}'.encode(), "utf-8"), 5)["n"].endswith("ñ")
    # El GTFS de Metro trae BOM; json lo detecta solo con bytes.
    assert json_acotado(_respuesta(b'\xef\xbb\xbf{"x": 1}'), 5) == {"x": 1}


def test_una_respuesta_descomunal_se_corta_sin_leerla_entera():
    cuerpo = b'{"x": "' + b"a" * 200_000 + b'"}'
    with pytest.raises(requests.RequestException) as error:
        json_acotado(_respuesta(cuerpo), 5, maximo_bytes=100_000)
    # El mensaje no arrastra la consulta: puede llevar lo que alguien buscó.
    assert "secreto" not in str(error.value)


@pytest.mark.parametrize("cuerpo, charset", [(b"<html>En obras</html>", None), (b"", None), (b"\xff{}", "utf-8"), (b"{}", "no-existe")])
def test_lo_que_no_es_json_es_un_fallo_del_proveedor(cuerpo, charset):
    """Con ValueError, una página de error con un 200 daba un 500 y dejaba /ruta sin contestar."""
    with pytest.raises(requests.RequestException) as error:
        json_acotado(_respuesta(cuerpo, charset), 5)
    assert "secreto" not in str(error.value)

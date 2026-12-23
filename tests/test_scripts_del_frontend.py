"""
Los archivos de frontend/js/ tienen que estar en index.html y en sw.js.

Desde que app.js se partió por temas, añadir un archivo exige tocar dos
sitios más: el <script> de index.html (o la función no existe) y la CONCHA de
sw.js (o la aplicación instalada no arranca sin red). Olvidar el segundo no
rompe nada en local, solo sin conexión, que es justo donde no se prueba.

Y arranque.js va el último: es el que lanza las peticiones, y si se cargara
antes que otro archivo, una respuesta rápida podría llamar a funciones que
todavía no existen (ver su cabecera).
"""

import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND = os.path.join(RAIZ, "frontend")


def _leer(nombre):
    with open(os.path.join(FRONTEND, nombre), encoding="utf-8") as archivo:
        return archivo.read()


def _scripts_de_index():
    return re.findall(r'<script src="([^"]+)"', _leer("index.html"))


def test_cada_archivo_de_js_se_carga_y_se_precachea():
    archivos = {f"js/{n}" for n in os.listdir(os.path.join(FRONTEND, "js")) if n.endswith(".js")}
    sw = _leer("sw.js")

    assert archivos <= set(_scripts_de_index())
    assert {a for a in archivos if f'"/{a}"' not in sw} == set()


def test_app_va_primero_y_arranque_el_ultimo():
    propios = [s for s in _scripts_de_index() if s == "app.js" or s.startswith("js/")]
    assert propios[0] == "app.js"
    assert propios[-1] == "js/arranque.js"


def test_cada_idioma_tiene_su_archivo():
    """Un idioma en IDIOMAS sin archivo saldría en español sin avisar."""
    idiomas = set(re.findall(r'"([^"]+)"', re.search(r"const IDIOMAS = \[(.*?)\]", _leer("textos.js"))[1]))
    archivos = {n.removesuffix(".js") for n in os.listdir(os.path.join(FRONTEND, "textos"))}
    assert archivos == idiomas - {"es"}

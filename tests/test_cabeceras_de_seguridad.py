"""La CSP de vercel.json y lo que la haría saltar.

La CSP no admite scripts en línea: si alguien vuelve a meter un <script>
con código en un HTML, en producción no se ejecutará y nadie lo verá en
local (el servidor de desarrollo no manda cabeceras). Este test lo caza antes.
"""

import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _csp():
    config = json.loads((RAIZ / "vercel.json").read_text())
    for regla in config["headers"]:
        for cabecera in regla["headers"]:
            if cabecera["key"] == "Content-Security-Policy":
                return {
                    d.split()[0]: d.split()[1:]
                    for d in cabecera["value"].split(";")
                    if d.strip()
                }
    raise AssertionError("vercel.json no declara Content-Security-Policy")


def test_la_csp_no_admite_scripts_en_linea_ni_marcos():
    csp = _csp()
    assert csp["script-src"] == ["'self'"]
    assert csp["frame-ancestors"] == ["'none'"]
    assert csp["object-src"] == ["'none'"]


def test_ningun_html_lleva_codigo_en_linea():
    for html in (RAIZ / "frontend").glob("*.html"):
        texto = html.read_text()
        en_linea = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>\s*\S", texto)
        manejadores = re.findall(r"\son[a-z]+\s*=\s*[\"']", texto)
        assert not en_linea, f"{html.name}: <script> en línea, la CSP lo bloquea"
        assert not manejadores, f"{html.name}: on…= en línea, la CSP lo bloquea"

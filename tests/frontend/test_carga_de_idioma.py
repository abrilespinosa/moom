"""
La página de verdad carga solo el idioma activo (ver el final de textos.js).

Los demás tests llevan todos los idiomas puestos por conftest.py, así que no
verían un fallo de esta carga. Aquí se abre en un iframe el index.html
original, con el idioma ya elegido en localStorage.
"""

import pytest

from conftest import DIRECTORIO_FRONTEND

pytestmark = pytest.mark.navegador


@pytest.mark.parametrize(
    "idioma, archivos, buscador, ubicacion",
    [
        ("es", [], "Buscar parada o línea...", "Mi ubicación"),
        ("fr", ["fr.js"], None, "Ma position"),
        # Se escribe sobre el catalán: necesita los dos.
        ("ca-valencia", ["ca.js", "ca-valencia.js"], "Busca una parada o una línia…", "La meua ubicació"),
    ],
)
def test_solo_se_carga_el_idioma_activo(render, sitio, idioma, archivos, buscador, ubicacion):
    with open(f"{DIRECTORIO_FRONTEND}/index.html", encoding="utf-8") as original:
        html = original.read().replace("assets/leaflet/leaflet.js", "leaflet_falso.js")
    (sitio["directorio"] / "original.html").write_text(html, encoding="utf-8")

    resultado = render(f"""
        localStorage.setItem("moom:idioma", "{idioma}");
        const marco = document.createElement("iframe");
        marco.src = "original.html";
        document.body.appendChild(marco);
        await new Promise((listo) => (marco.onload = listo));
        localStorage.setItem("moom:idioma", "es");
        responder({{
          lang: marco.contentDocument.documentElement.lang,
          buscador: marco.contentDocument.getElementById("input-buscar").placeholder,
          ubicacion: marco.contentWindow.eval('t("ubicacion")'),
          archivos: marco.contentWindow.performance.getEntriesByType("resource")
            .map((r) => r.name).filter((n) => n.includes("/textos/")).map((n) => n.split("/").pop()),
        }});
    """)

    assert resultado["lang"] == idioma
    assert resultado["archivos"] == archivos
    assert resultado["ubicacion"] == ubicacion
    if buscador:
        assert resultado["buscador"] == buscador

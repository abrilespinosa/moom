"""Los avisos del CRTM salen de una página HTML: esto fija la forma que se espera."""

import datetime

import pytest

from backend.crtm_avisos import leer_avisos

HOY = datetime.date(2026, 12, 23)


def _seccion(nombre, *avisos):
    cuerpo = "".join(
        f'<p class="avisoInfo" id="{id_}"><span><a class="a" href="{enlace}">\n{titulo}</a></span></p>'
        for id_, enlace, titulo in avisos
    )
    return f"<h3>{nombre}: Estado en tiempo real</h3></span></div><div>{cuerpo}</div>"


def test_metro_e_interurbanos_con_su_linea_y_su_estado():
    pagina = (
        _seccion("Cercanías", ("06_05_2024 x", "/c/", "Obras Cercan&#xED;as C9"))
        + _seccion("Metro Ligero/Tranvía", ("01_12_2026 x", "/ml/", "Obras ML1"))
        + _seccion("Metro", ("28_03_2026 x", "/m/", "Suspensi&#xF3;n L10 Cuzco"), ("28_12_2026 y", "/n/", "Corte L7B"))
        + "<!--" + _seccion("Metro", ("x", "/viejo/", "Viejo")) + "-->"
        + _seccion("Autobuses Interurbanos", ("23_04_2025 x", "javascript:alert(1)", "Desvío M-607"))
    )
    avisos = {a["titulo"]: a for a in leer_avisos(pagina, HOY)}

    assert set(avisos) == {"Obras ML1", "Suspensión L10 Cuzco", "Corte L7B", "Desvío M-607"}
    assert avisos["Suspensión L10 Cuzco"] == {
        "titulo": "Suspensión L10 Cuzco", "red": "METRO", "lineas": ["10"], "estado": "en_curso",
        "masInfo": "https://www.crtm.es/m/",
    }
    assert avisos["Corte L7B"]["estado"] == "programada"
    assert avisos["Obras ML1"]["lineas"] == ["ML1"]
    # La M-607 es una carretera, no una línea; y un enlace raro no se enseña.
    assert avisos["Desvío M-607"]["lineas"] == []
    assert avisos["Desvío M-607"]["masInfo"] is None


def test_sin_incidencias_no_hay_avisos():
    assert leer_avisos(_seccion("Metro") + "En estos momentos no hay incidencias", HOY) == []


def test_si_la_pagina_cambia_se_nota():
    with pytest.raises(ValueError):
        leer_avisos("<html>otra cosa</html>", HOY)

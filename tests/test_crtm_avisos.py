"""Los avisos del CRTM salen de una página HTML: esto fija la forma que se espera."""

import datetime

import pytest

from backend import crtm_avisos
from backend.crtm_avisos import completar_con_detalle, leer_avisos
from backend.endpoints.metro import corte_de_metro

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
        "id": "28_03_2026 x", "titulo": "Suspensión L10 Cuzco", "red": "METRO", "lineas": ["10"], "estado": "en_curso",
        "masInfo": "https://www.crtm.es/m/", "empieza": "2026-03-28", "termina": None, "texto": "",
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


DETALLE = """<h3 id="28_03_2026 x">Suspensi&#xF3;n</h3></span><p> Avisos Metro
<p>Desde el <strong>28 de marzo de 2026</strong><span> y hasta el <strong>11 de enero de 2027</strong>, quedará
interrumpido el servicio <strong>entre las estaciones de Cuzco y Nuevos Ministerios. </strong>Los trenes no efectuarán
parada en Santiago Bernabéu.</p><p><a href="/x/">Más información...</a></p></p>"""


def test_el_detalle_da_el_texto_y_el_ultimo_dia():
    avisos = leer_avisos(_seccion("Metro", ("28_03_2026 x", "/m/", "Suspensión L10")), HOY)
    aviso = completar_con_detalle(avisos, DETALLE, HOY)[0]
    assert aviso["termina"] == "2027-01-11" and aviso["estado"] == "en_curso"
    assert aviso["texto"].startswith("Desde el 28 de marzo") and "Más información" not in aviso["texto"]
    # El título no nombra las estaciones: salen del «entre … y …» del texto,
    # sin que la tercera (donde no paran) confunda.
    assert corte_de_metro(aviso) == {"linea": "METRO-4__10___", "desde": "est_4_191", "hasta": "est_90_71",
                                     "estaciones": ["est_4_191", "est_4_192", "est_90_71"]}

    pasado = completar_con_detalle(avisos, DETALLE, datetime.date(2027, 1, 12))[0]
    assert pasado["estado"] == "terminada"


@pytest.mark.parametrize("titulo, tramo", [
    ("Suspensión Obras Metro L10 Cuzco - Nuevos Ministerios", ("est_4_191", "est_90_71")),
    # El volcado la llama «Intercambiador de Plaza de Castilla».
    ("Suspensión Metro L10 Plaza de Castilla - Nuevos Ministerios", ("est_90_21", "est_90_71")),
    # En la duda, no se corta nada.
    ("Obras en los accesos L10 Cuzco - Nuevos Ministerios", None),
    ("Suspensión L10 Cuzco", None),
    ("Suspensión L10 y L1 Chamartín - Plaza de Castilla", None),
    ("Suspensión L2 Cuzco - Nuevos Ministerios", None),
])
def test_solo_se_corta_lo_que_se_entiende_del_todo(titulo, tramo):
    aviso = leer_avisos(_seccion("Metro", ("28_03_2026 x", "/m/", titulo)), HOY)[0]
    corte = corte_de_metro(aviso)
    assert (corte and (corte["desde"], corte["hasta"])) == tramo


def test_el_dia_de_los_avisos_es_el_de_madrid(monkeypatch):
    """A las 0:30 de Madrid en UTC aún es ayer, y el aviso que empieza hoy salía «programada»."""
    pagina = _seccion("Metro", ("24_12_2026 x", "/m/", "Obras L1"))
    monkeypatch.setattr(crtm_avisos, "_pagina", lambda url: pagina)
    monkeypatch.setattr(crtm_avisos, "_cache", None)
    media_noche_y_media = datetime.datetime(2026, 12, 23, 23, 30, tzinfo=datetime.timezone.utc).timestamp()
    monkeypatch.setattr(crtm_avisos.time, "time", lambda: media_noche_y_media)
    # Lo que diría un servidor en UTC, esté donde esté quien lance el test.
    monkeypatch.setattr(crtm_avisos.datetime, "date", type("Dia", (datetime.date,), {"today": classmethod(lambda c: c(2026, 12, 23))}))
    assert crtm_avisos.obtener_avisos()[0]["estado"] == "en_curso"

"""
Tests de scripts/precalcular_afluencia.py con datos de mentira.

No bajan nada: fijan las reglas que deciden qué perfil ve el viajero.
"""

import datetime as dt

from scripts.precalcular_afluencia import (
    MINIMO_NORMAL,
    clave_de_festivo,
    dias_especiales,
    leer_oferta,
    perfiles,
)

# Abril de 2025: Jueves Santo el 17. Mayo: el 1 jueves, el 2 viernes.
FESTIVOS = {
    "2025-04-17": ("jueves-santo", "Jueves Santo"),
    "2025-04-18": ("viernes-santo", "Viernes Santo"),
    "2025-12-08": ("inmaculada-concepcion", "Día de la Inmaculada Concepción"),
    "2026-12-07": ("constitucion-espanola", "Traslado del día de la Constitución Española"),
    "2026-12-08": ("inmaculada-concepcion", "Día de la Inmaculada Concepción"),
}


def test_un_traslado_cuenta_como_la_fiesta_original():
    assert clave_de_festivo("Traslado del día de la Constitución Española") == "constitucion-espanola"
    assert clave_de_festivo("Día de la Constitución Española") == "constitucion-espanola"
    assert clave_de_festivo("Traslado de la festividad de San José") == "san-jose"


def test_la_semana_santa_se_cuenta_desde_el_jueves_santo():
    especiales = dias_especiales(FESTIVOS, {}, {2025})

    assert [f for f, d in especiales.items() if d["clave"] == "semana-santa"] == [
        "2025-04-14", "2025-04-15", "2025-04-16"
    ]
    assert especiales["2025-04-21"]["clave"] == "lunes-de-pascua"


def test_un_puente_es_un_laborable_entre_festivo_y_dia_libre():
    especiales = dias_especiales(FESTIVOS, {}, {2025, 2026})

    # Lunes 7 de diciembre de 2026 es festivo (traslado) y el 8 también: no
    # hay puente. El viernes 5 de diciembre de 2025 no toca ningún festivo.
    assert "2025-12-05" not in especiales
    # Domingo 7 de diciembre de 2025 y lunes 8 festivo: nada que puentear.
    assert "2025-12-07" not in especiales


def test_hay_puente_entre_un_festivo_en_jueves_y_el_fin_de_semana():
    festivos = {"2024-05-02": ("dos-de-mayo", "Dos de Mayo")}  # jueves

    assert dias_especiales(festivos, {}, {2024})["2024-05-03"]["clave"] == "puente"


def test_los_eventos_a_mano_y_las_fechas_fijas():
    especiales = dias_especiales({}, {"2025-07-05": "orgullo"}, {2025})

    assert especiales["2025-07-05"]["clave"] == "orgullo"
    assert especiales["2025-12-24"]["clave"] == "nochebuena"
    assert especiales["2025-01-05"]["clave"] == "vispera-reyes"


def test_la_oferta_se_lee_en_sus_cuatro_formatos():
    textos = [
        "Linea;FECHASER;TIPODIAMO;CodFranja;NumCCReal\r\n001;2023-02-01 00:00:00;LA;6;4\r\n",
        "1;01/11/2023 0:00;FE;7;2",
        "﻿Linea FECHASER\n----- ---\n027   2023-01-01 00:00:00.000 FE        8           3\n\n(116298 filas afectadas)",
        "\n001;2026-01-01;FE;9;5",
    ]

    assert leer_oferta(textos) == {
        ("2023-02-01", "001", 6): 4,
        ("2023-11-01", "001", 7): 2,
        ("2023-01-01", "027", 8): 3,
        ("2026-01-01", "001", 9): 5,
    }


def test_viajeros_por_autobus_y_los_dias_especiales_aparte():
    # Una semana de marzo normal (100 viajeros, 4 autobuses) y la siguiente
    # entera de «orgullo» con 900. La semana normal mira también a su vecina,
    # así que si los especiales se colaran, su mediana dejaría de ser 25.
    lunes = dt.date(2025, 3, 3)
    normales = [lunes + dt.timedelta(days=i) for i in range(5)]
    raros = [lunes + dt.timedelta(days=7 + i) for i in range(5)]
    filas = [(d.isoformat(), "027", 8, 100) for d in normales]
    filas += [(d.isoformat(), "027", 8, 900) for d in raros]
    coches = {(f, l, h): 4 for f, l, h, _ in filas}
    especiales = dias_especiales({}, {d.isoformat(): "orgullo" for d in raros}, {2025})

    linea = perfiles(filas, coches, especiales)["027"]

    assert linea["normal"]["LA"][lunes.isocalendar()[1] - 1][8] == 25
    assert linea["especiales"]["orgullo"][8] == 225


def test_sin_autobuses_no_hay_dato():
    """Octubre de 2025 no se publicó: sin oferta, no se inventa el cociente."""
    filas = [("2025-10-07", "027", 8, 100)] * MINIMO_NORMAL

    assert perfiles(filas, {}, {}) == {}

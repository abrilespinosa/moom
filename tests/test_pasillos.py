"""
Pasillos entre redes del planificador multimodal (backend/planificador.py).

Sobre los datos precalculados reales: lo que más duele aquí es que un volcado
nuevo mueva una estación o le cambie el id y un intercambiador deje de
existir sin que nadie lo note.
"""

import pytest

from backend.gtfs_loader import cargar_todas_las_paradas
from backend.planificador import leer_ajustes, leer_por_la_calle, pasillos, red_de, segundos_andando

ESTACIONES = cargar_todas_las_paradas()
RED = {e["id"]: red_de(e) for e in ESTACIONES}


@pytest.fixture(scope="module")
def red():
    return pasillos(ESTACIONES, leer_ajustes())


def _une(red, a, b):
    return any(otra == b for otra, _ in red.get(a, []))


@pytest.mark.parametrize(
    "a, b",
    [
        ("cer_18101", "est_90_58"),  # Sol: Cercanías y Metro
        ("cer_18000", "est_90_54"),  # Atocha
        ("cer_18002", "est_90_71"),  # Nuevos Ministerios
        ("est_10_10", "est_4_202"),  # Colonia Jardín: Metro Ligero y Metro
        ("est_10_1", "est_4_263"),   # Pinar de Chamartín
    ],
)
def test_los_grandes_intercambiadores_estan_unidos(red, a, b):
    assert _une(red, a, b) and _une(red, b, a)


def test_en_tren_nunca_une_dos_estaciones_de_la_misma_red(red):
    """En autobús sí: cambiar de línea es cruzar a la parada de enfrente."""
    for a, otros in red.items():
        for b, _ in otros:
            assert RED[a] != RED[b] or RED[a] in ("emt", "crtm"), (a, b)


def test_une_las_dos_aceras_de_un_autobus(red):
    emt = [(a, b) for a, otros in red.items() for b, _ in otros if RED[a] == RED[b] == "emt"]
    assert len(emt) > 1000


def test_es_simetrico_y_con_el_mismo_tiempo(red):
    for a, otros in red.items():
        for b, segundos in otros:
            assert (a, segundos) in red[b]


def test_mas_lejos_cuesta_mas():
    # Con un máximo en vez de una suma, todos los pasillos salían iguales.
    assert segundos_andando(3) < segundos_andando(228)


def test_los_ajustes_quitan_y_crean_pasillos(tmp_path):
    csv = tmp_path / "pasillos.csv"
    csv.write_text(
        "# comentario\n"
        "a,b,segundos\n"
        "est_90_58,cer_18101,-\n"       # Sol deja de estar unido
        "est_10_23,cer_18101,900\n"     # Aravaca ML con Sol: lejísimos, a mano
    )
    red = pasillos(ESTACIONES, leer_ajustes(csv))
    assert not _une(red, "cer_18101", "est_90_58")
    assert ("cer_18101", 900) in red["est_10_23"]


def test_por_la_calle_solo_afirma_lo_que_dice_el_csv(tmp_path):
    csv = tmp_path / "pasillos.csv"
    csv.write_text("a,b,segundos,por\nx,y,,calle\nx,z,300,dentro\ny,z,200,\n", encoding="utf-8")
    calle = leer_por_la_calle(csv)
    assert calle == {frozenset(("x", "y")): True, frozenset(("x", "z")): False}
    # Una fila sin segundos no toca el tiempo automático.
    assert leer_ajustes(csv) == {frozenset(("x", "z")): 300, frozenset(("y", "z")): 200}


def test_colon_y_recoletos_van_por_la_calle():
    from backend.endpoints.ruta import POR_LA_CALLE
    assert POR_LA_CALLE[frozenset(("est_4_58", "cer_18001"))] is True
    assert POR_LA_CALLE[frozenset(("est_4_11", "cer_18101"))] is False


def test_la_rejilla_encuentra_lo_mismo_que_todas_contra_todas():
    """
    pasillos() solo compara cada estación con las de las celdas vecinas. Si la
    celda saliera más estrecha que RADIO_PASILLO, se perderían parejas sin que
    nada fallase: se comprueba contra la comparación de todas con todas.
    """
    from backend.planificador import RADIO_PASILLO, REDES_CON_ESTACIONES, distancia_metros

    # Solo el centro (~1.000 paradas): con las 13.000, la comparación de
    # todas con todas tardaba 3 s y esta suite tiene que ir en décimas.
    centro = [e for e in ESTACIONES if 40.40 < e["lat"] < 40.44 and -3.72 < e["lon"] < -3.68]
    candidatas = [e for e in centro if red_de(e)]
    esperadas = {
        frozenset((a["id"], b["id"]))
        for i, a in enumerate(candidatas)
        for b in candidatas[i + 1:]
        if (red_de(a) != red_de(b) or red_de(a) not in REDES_CON_ESTACIONES)
        and distancia_metros(a, b) <= RADIO_PASILLO
    }
    sin_ajustes = pasillos(centro, {})
    halladas = {frozenset((a, b)) for a, otras in sin_ajustes.items() for b, _ in otras}
    assert halladas == esperadas and len(esperadas) > 20


@pytest.mark.parametrize("estacion, parada, por_la_calle", [
    ("est_90_21", "5602", False),  # Plaza de Castilla, dársena 41 (isla en superficie)
    ("est_90_21", "1486", True),   # Pº de la Castellana, 218
    ("est_90_4", "4244", False),   # Avenida de América, dársena 11 (nivel -2)
    ("est_90_4", "1280", True),    # Av. de América, 3: la misma zona, en la calle
    ("est_90_14", "5597", False),  # Moncloa, Isla 3, dársena 32
    ("est_90_14", "2419", True),   # Moncloa: la 161 también sale de la calle
    ("est_90_36", "3906", False),  # Plaza Elíptica, dársena 3
    ("est_90_18", "3907", False),  # Príncipe Pío, dársenas 8-9 («InterPpe.»)
    # Interurbanos: una parada por isla, no por dársena.
    ("est_90_14", "par_8_17480", False),  # Moncloa, islas 2 y 3 (la 657)
    ("est_90_14", "par_8_06003", True),   # Princesa-Moncloa: las mismas de noche, en la calle
    ("est_90_21", "par_8_17470", False),  # Plaza de Castilla, isla 3
    ("est_90_36", "par_8_17042", False),  # Plaza Elíptica, planta -2
    ("est_90_1", "par_8_10866", True),    # Aluche, Av. de los Poblados
])
def test_intercambiadores_parada_a_parada(estacion, parada, por_la_calle):
    from backend.endpoints.ruta import POR_LA_CALLE
    assert POR_LA_CALLE[frozenset((estacion, parada))] is por_la_calle


def test_lo_que_dice_por_donde_se_va_es_un_pasillo_de_verdad(red):
    """Una fila con «por» sobre dos paradas que no se unen no sirve de nada."""
    for pareja in leer_por_la_calle():
        a, b = tuple(pareja)
        assert _une(red, a, b), (a, b)


def test_las_darsenas_cierran_de_madrugada():
    from backend.endpoints.ruta import HORARIO_PASILLOS

    assert HORARIO_PASILLOS[frozenset(("est_90_14", "5597"))] == (6 * 3600, 24 * 3600)  # Moncloa, dársena 32
    assert frozenset(("est_90_14", "2419")) not in HORARIO_PASILLOS  # la calle no cierra
    assert frozenset(("est_4_11", "cer_18101")) not in HORARIO_PASILLOS  # Gran Vía ↔ Sol: con Metro

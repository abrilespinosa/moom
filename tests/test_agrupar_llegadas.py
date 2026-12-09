"""
Tests de agrupar_llegadas(), que convierte la lista plana de llegadas del
CRTM en las tarjetas que pinta el panel.

Es lógica pura: recibe un diccionario y devuelve otro, sin tocar la red.
"""

from backend.comun import agrupar_llegadas


def llegada(cod_line, destino, hora, corto=None, cod_issue=""):
    """
    Fabrica una llegada con la forma que devuelve GetStopsTimes.php.

    Se construye a mano en vez de guardar una respuesta real porque así se
    ve, en cada test, qué campo es el que se está poniendo a prueba.
    """
    return {
        "line": {"codLine": cod_line, "shortDescription": corto or cod_line},
        "destination": destino,
        "time": hora,
        "codIssue": cod_issue,
    }


def test_agrupa_por_linea_y_destino_no_solo_por_destino():
    """
    Dos líneas distintas con el MISMO destino tienen que dar dos grupos.

    Es la razón de ser de la función: en una estación de trasbordo, agrupar
    solo por destino mezclaría trenes de líneas diferentes en una tarjeta, y
    el distintivo de color de esa tarjeta pertenece a una línea concreta.
    """
    grupos = agrupar_llegadas(
        [
            llegada("4__1___", "PINAR DE CHAMARTÍN", "2026-08-17T10:00:00+02:00"),
            llegada("4__2___", "PINAR DE CHAMARTÍN", "2026-08-17T10:01:00+02:00"),
        ]
    )

    assert len(grupos) == 2
    assert {g["codLine"] for g in grupos} == {"4__1___", "4__2___"}


def test_los_dos_sentidos_de_una_linea_son_grupos_distintos():
    """
    La API no filtra por sentido: devuelve los dos mezclados y la separación
    se hace aquí, por el campo destination.
    """
    grupos = agrupar_llegadas(
        [
            llegada("4__2___", "LAS ROSAS", "2026-08-17T10:00:00+02:00"),
            llegada("4__2___", "CUATRO CAMINOS", "2026-08-17T10:02:00+02:00"),
        ]
    )

    # Salen ya escritos para pantalla: la API del CRTM los manda gritando
    # ("LAS ROSAS") y agrupar_llegadas los pasa por presentar_nombre.
    assert {g["destino"] for g in grupos} == {"Las Rosas", "Cuatro Caminos"}


def test_acumula_los_tiempos_del_mismo_grupo_en_orden():
    """
    Los tiempos de un mismo grupo se apilan respetando el orden de llegada,
    que es el que trae la API (se pide con orderBy=2). El panel enseña el
    primero en grande y el resto como "siguiente".
    """
    grupos = agrupar_llegadas(
        [
            llegada("4__2___", "LAS ROSAS", "2026-08-17T10:00:00+02:00"),
            llegada("4__2___", "LAS ROSAS", "2026-08-17T10:06:00+02:00"),
            llegada("4__2___", "LAS ROSAS", "2026-08-17T10:12:00+02:00"),
        ]
    )

    assert len(grupos) == 1
    assert grupos[0]["tiempos"] == [
        "2026-08-17T10:00:00+02:00",
        "2026-08-17T10:06:00+02:00",
        "2026-08-17T10:12:00+02:00",
    ]


def test_sin_llegadas_devuelve_lista_vacia():
    """Una parada sin servicio a esta hora es normal, no un error."""
    assert agrupar_llegadas([]) == []


def test_los_nombres_en_vivo_recuperan_las_tildes():
    """
    El CRTM grita sin tildes y presentar_nombre las repone buscando entre las
    paradas cargadas. Se rompió en silencio cuando el planificador definió
    OTRA _sin_tildes en main.py, con otra forma de normalizar: la segunda
    pisaba a la primera y ningún nombre volvía a encontrarse.
    """
    from backend.comun import presentar_nombre

    assert presentar_nombre("PINAR DE CHAMARTIN") == "Pinar de Chamartín"

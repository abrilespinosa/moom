"""
Tests sobre los datos que la aplicación carga al arrancar.

No comprueban lógica sino invariantes de los datos, que es donde duelen los
fallos de esta aplicación: un volcado GTFS nuevo puede romperlos en silencio
y no se nota hasta que una estación desaparece del mapa.

Se apoyan en el JSON precalculado, que sí viaja en el repositorio, para que
pasen también en un clon limpio sin el GTFS pesado.
"""

from collections import Counter

from backend.gtfs_loader import cargar_colores_lineas_metro, cargar_lineas, cargar_todas_las_paradas

PARADAS = cargar_todas_las_paradas()
LINEAS = cargar_lineas()


def test_hay_paradas_de_las_cuatro_redes():
    fuentes = {parada["fuente"] for parada in PARADAS}
    assert fuentes == {"EMT", "CRTM", "METRO", "CERCANIAS"}


def test_los_urbanos_de_otros_municipios_van_como_crtm_con_su_municipio():
    """
    Van con el chip del interurbano y su verde (decisión de Abril,
    2026-12-17), con ids CRTM- para que la API del CRTM las enlace, y con
    "municipio", que es lo que las distingue en pantalla. Sin urbanos.json
    desaparecerían sin ningún error.
    """
    urbanas = [l for l in LINEAS if l.get("municipio")]
    ids_paradas = {p["id"] for p in PARADAS}

    assert len(urbanas) > 100
    assert len({l["municipio"] for l in urbanas}) > 30
    assert all(
        l["fuente"] == "CRTM" and l["id"].startswith("CRTM-9_") and l["color"] == "8EBF42"
        for l in urbanas
    )
    assert all(p in ids_paradas for l in urbanas for s in l["sentidos"] for p in s["paradas"])


def test_metro_ligero_entra_como_metro_con_sus_cuatro_lineas():
    """
    Metro Ligero va dentro de la fuente METRO, marcado con "ligero". Si el
    JSON precalculado faltara o saliera vacío, la red desaparecería del mapa
    sin ningún error: esto es lo que lo detecta.
    """
    estaciones = [p for p in PARADAS if p.get("ligero")]
    lineas = {l["numero"]: l for l in LINEAS if l.get("ligero")}

    assert len(estaciones) > 50
    assert all(p["fuente"] == "METRO" and p["codAnden"].startswith("10_") for p in estaciones)
    assert set(lineas) == {"ML1", "ML2", "ML3", "ML4"}
    assert all(l["sentidos"] and l["id"].startswith("METRO-10__") for l in lineas.values())
    # Sin su color, lineas_de_metro_de() descartaría sus líneas en cada estación.
    assert set(cargar_colores_lineas_metro()) >= {"10__ML1___", "10__ML4___"}


def test_los_ids_repetidos_describen_el_mismo_sitio():
    """
    Hay 9 ids que salen dos veces, una en el GTFS del CRTM y otra en el de
    Metro: son los grandes intercambiadores (Méndez Álvaro, Moncloa, Plaza
    de Castilla, Aeropuerto...), que efectivamente pertenecen a las dos
    redes. comun.py monta un diccionario id -> parada, así que una tapa a la
    otra; gana Metro, por ser la última que se concatena.

    Que se tapen no rompe nada MIENTRAS describan el mismo punto, y por eso
    lo que se comprueba aquí es justo eso. Si un volcado futuro les diera
    coordenadas distintas, la que ganase pintaría el marcador en otro sitio
    y nadie se enteraría: este test es el que lo cazaría.
    """
    por_id = {}
    for parada in PARADAS:
        por_id.setdefault(parada["id"], []).append(parada)

    for id_parada, versiones in por_id.items():
        distintas = {(p["nombre"], p["lat"], p["lon"]) for p in versiones}
        assert len(distintas) == 1, f"{id_parada} aparece con datos distintos"


def test_la_version_que_prevalece_de_un_intercambiador_sirve_para_metro():
    """
    De los ids repetidos gana el de Metro, que es el que trae codAnden. Si
    el orden de concatenación cambiara y ganase el del CRTM, esas nueve
    estaciones se quedarían sin tiempos en vivo.
    """
    # El mismo diccionario que monta comun.py: la última gana.
    por_id = {parada["id"]: parada for parada in PARADAS}
    repetidos = [
        id_parada
        for id_parada, veces in Counter(p["id"] for p in PARADAS).items()
        if veces > 1
    ]

    for id_parada in repetidos:
        assert por_id[id_parada].get("codAnden"), id_parada


def test_toda_estacion_de_metro_tiene_codanden():
    """
    Sin codAnden, la API del CRTM devuelve {"stops": {}} y esa estación se
    queda sin tiempos. Las tres estrategias de traducción existen justamente
    para que esto no pase con ninguna.
    """
    sin_anden = [
        parada
        for parada in PARADAS
        if parada["fuente"] == "METRO" and not parada.get("codAnden")
    ]

    assert sin_anden == []


def test_los_andenes_huerfanos_siguen_teniendo_estacion():
    """
    Noviciado y Acacias no tienen fila de estación ni parent_station en el
    volcado del CRTM, así que se les fabrica una sintética. Sin eso
    desaparecen del mapa y del recorrido de su línea, pese a que la API sí
    responde a sus códigos.
    """
    ids = {parada["id"] for parada in PARADAS}

    assert "est_4_38" in ids  # Noviciado
    assert "est_4_92" in ids  # Acacias


def test_toda_parada_tiene_coordenadas_utilizables():
    """Una parada sin coordenadas válidas no se puede pintar en el mapa."""
    for parada in PARADAS:
        assert isinstance(parada["lat"], float)
        assert isinstance(parada["lon"], float)
        # Madrid y su comunidad, con margen de sobra.
        assert 39.5 < parada["lat"] < 41.5, parada
        assert -5.0 < parada["lon"] < -2.5, parada


def test_los_ids_de_linea_llevan_su_fuente_como_prefijo():
    """
    El número de línea no es único entre redes (la 1 y la 2 existen a la vez
    en EMT y en Metro), así que el id tiene que desambiguar.
    """
    for linea in LINEAS:
        assert linea["id"].startswith(f"{linea['fuente']}-"), linea["id"]


def test_las_lineas_sin_recorrido_se_publican_igual():
    """
    Hay líneas en routes.txt que no aparecen en trips.txt y se quedan sin
    paradas. Se devuelven igual, con sentidos vacío: descartarlas las hacía
    desaparecer del buscador, y sus tiempos en vivo sí funcionan.
    """
    sin_recorrido = [linea for linea in LINEAS if not linea["sentidos"]]

    assert sin_recorrido, "se esperaba al menos una línea sin recorrido"
    # La Línea 3 de Metro es la más llamativa de la lista.
    assert any(linea["fuente"] == "METRO" for linea in sin_recorrido)


def test_las_paradas_de_un_recorrido_existen_como_paradas():
    """
    El frontend recibe el recorrido como lista de ids y busca cada uno en su
    propio índice de paradas. Un id que no exista se pintaría sin nombre.
    """
    ids = {parada["id"] for parada in PARADAS}

    for linea in LINEAS:
        for sentido in linea["sentidos"]:
            for id_parada in sentido["paradas"]:
                assert id_parada in ids, f"{linea['id']} apunta a {id_parada}"


def test_la_accesibilidad_solo_se_afirma_donde_se_sabe():
    """
    La lista oficial de Metro clasifica 166 estaciones. De las demás NO se
    sabe, y no llevar el campo es distinto de llevarlo a "no accesible":
    afirmar cualquiera de las dos cosas sin saberlo hace daño, y en un sentido
    más que en el otro.

    Los datos abiertos no sirven para esto y por eso la lista está a mano; el
    porqué está en scripts/precalcular_accesibilidad.py.
    """
    from backend.comun import PARADAS

    por_nombre = {p["nombre"]: p for p in PARADAS if p["fuente"] == "METRO"}

    # Un caso de cada grado, contrastados con metromadrid.es/es/accesibilidad
    assert por_nombre["Puerta del Sol"]["accesibilidad"] == "universal"
    assert por_nombre["Alsacia"]["accesibilidad"] == "solo_ascensor"
    assert por_nombre["San Blas"]["accesibilidad"] == "solo_medidas"

    # Chueca no está en ninguna de las tres listas: no se sabe, y se calla.
    assert "accesibilidad" not in por_nombre["Chueca"]


def test_ninguna_parada_de_bus_lleva_accesibilidad():
    """
    Las listas son de Metro y Cercanías. Marcar una parada de autobús sería
    inventárselo: el 100% accesible de la EMT y del interurbano es de la
    flota, no de la acera ni del bordillo de cada parada.
    """
    from backend.comun import PARADAS

    con_dato = [p for p in PARADAS if "accesibilidad" in p]

    assert con_dato
    assert {p["fuente"] for p in con_dato} == {"METRO", "CERCANIAS"}


def test_cercanias_solo_marca_lo_que_dicen_el_plano_y_el_gtfs_a_la_vez():
    """
    Contrastado con el plano de Renfe de enero de 2025. El GTFS de Renfe da
    Los Cotos como accesible y el plano no; el plano da Vallecas y el GTFS
    no. Ninguna de las dos se marca.
    """
    from backend.comun import PARADAS

    por_nombre = {p["nombre"]: p for p in PARADAS if p["fuente"] == "CERCANIAS"}

    assert por_nombre["Sol"]["accesibilidad"] == "cercanias_trenes"
    assert por_nombre["Atocha Cercanías"]["accesibilidad"] == "cercanias_estacion"
    assert "accesibilidad" not in por_nombre["Los Cotos"]
    assert "accesibilidad" not in por_nombre["Vallecas"]
    assert sum("accesibilidad" in p for p in por_nombre.values()) == 41


def test_ningun_id_de_parada_se_repite():
    """
    Los ids tienen que ser únicos, y no lo eran: 9 intercambiadores venían
    duplicados, una vez del volcado de Metro y otra del interurbano, con el
    MISMO id y las mismas coordenadas.

    Las consecuencias eran dos y ninguna se veía en un test: dos marcadores
    exactamente superpuestos en el mapa, y un PARADAS_POR_ID que —siendo un
    diccionario— se quedaba solo con el último de los dos. La copia del
    interurbano no tenía codAnden, así que era la mala.
    """
    from backend.comun import PARADAS

    ids = [p["id"] for p in PARADAS]
    repetidos = {i for i in ids if ids.count(i) > 1} if len(ids) != len(set(ids)) else set()

    assert not repetidos, f"ids duplicados: {sorted(repetidos)}"


def test_el_interurbano_solo_aporta_paradas_y_no_estaciones():
    """
    El volcado del CRTM trae 9 filas con location_type=1, que son los edificios
    de los intercambiadores y no paradas. Las aporta el volcado de Metro, con
    su codAnden; las del interurbano no lo tienen y su código no responde en la
    API. Los autobuses de esos intercambiadores ya están como paradas propias.
    """
    from backend.comun import PARADAS

    interurbanas = [p for p in PARADAS if p["fuente"] == "CRTM"]

    assert all(p["id"].startswith("par_") for p in interurbanas)


# --- NOMBRES QUE VENÍAN GRITANDO ---
#
# El GTFS del CRTM y el de Metro escriben en mayúsculas: 8.397 paradas
# interurbanas y 229 de las 242 estaciones de Metro. Los de la EMT no.


def test_titular_respeta_las_particulas_del_castellano():
    from backend.gtfs_loader import titular

    assert titular("PLAZA DE CASTILLA") == "Plaza de Castilla"
    assert titular("AV DE LA ILUSTRACIÓN") == "Av de la Ilustración"

    # Un artículo que NO va detrás de un nexo abre nombre propio y se queda en
    # mayúscula. Bajarlo siempre daba "Urb. la Marazuela".
    assert titular("URB.LA MARAZUELA") == "Urb.La Marazuela"
    assert titular("LA LATINA") == "La Latina"

    # "san" y "el" nunca se bajan: 351 y 287 nombres los llevan en medio, y en
    # todos forman parte de un nombre propio.
    assert titular("VALERAS-SAN ANTONIO") == "Valeras-San Antonio"
    assert titular("CTRA.M204-EL BACHE") == "Ctra.M204-El Bache"
    assert titular("SAN LORENZO DE EL ESCORIAL") == "San Lorenzo de El Escorial"


def test_titular_no_estropea_los_casos_raros():
    from backend.gtfs_loader import titular

    # Romanos: "Alfonso Xiii" sería el resultado de capitalizar sin más.
    assert titular("ALFONSO XIII") == "Alfonso XIII"
    assert titular("FELIPE II") == "Felipe II"
    # Pero CIVIL también casa con [IVXLC]+ y es una palabra.
    assert titular("GUARDIA CIVIL") == "Guardia Civil"

    # La ª del CRTM es marca de abreviatura pegada a la palabra siguiente.
    assert titular("AV.GABRIEL GªMÁRQUEZ") == "Av.Gabriel GªMárquez"

    # Y lo que ya está bien escrito no se toca: las 4.894 paradas de la EMT y
    # los 13 intercambiadores de Metro vienen correctos desde el origen.
    assert titular("Intercambiador de Plaza de Castilla") == "Intercambiador de Plaza de Castilla"
    assert titular("Cibeles") == "Cibeles"


def test_ninguna_parada_ni_linea_se_queda_gritando():
    """
    La comprobación que de verdad protege: se hace sobre los datos cargados,
    no sobre ejemplos escogidos.
    """
    import re

    from backend.gtfs_loader import cargar_lineas, cargar_todas_las_paradas

    from backend.gtfs_loader import NUMEROS_ROMANOS, SIGLAS

    def grita(nombre):
        # Palabras de tres letras o más, para no señalar códigos como
        # "C7-C19", y saltándose los romanos: "Alfonso XIII" va en mayúsculas
        # y está bien escrito.
        return any(
            palabra.isupper()
            and palabra not in NUMEROS_ROMANOS
            and palabra not in SIGLAS
            for palabra in re.findall(r"[^\W\d_ªº]{3,}", nombre, re.UNICODE)
        )

    gritando = [p["nombre"] for p in cargar_todas_las_paradas() if grita(p["nombre"])]
    assert not gritando, f"{len(gritando)} paradas en mayúsculas: {gritando[:5]}"

    gritando = [l["nombre"] for l in cargar_lineas() if grita(l["nombre"])]
    assert not gritando, f"{len(gritando)} líneas en mayúsculas: {gritando[:5]}"


def test_las_estaciones_de_metro_llevan_sus_tildes():
    """
    El volcado de Metro conserva la ñ y la ü pero ha perdido las tildes
    agudas, y no hay fuente de datos que las tenga: la API del CRTM en vivo
    devuelve "GRAN VIA" igual que el GTFS. Las repone
    scripts/precalcular_nombres_metro.py contra el anexo de Wikipedia,
    exigiendo que el nombre coincida letra por letra ignorando tildes.

    Sin esto lo mejor que se podía hacer era "Gran Via", mal escrito.
    """
    from backend.gtfs_loader import cargar_nombres_metro

    por_nombre = {p["nombre"] for p in PARADAS if p["fuente"] == "METRO"}

    for esperado in (
        "Gran Vía",
        "Antón Martín",
        "Menéndez Pelayo",
        "Núñez de Balboa",
        "Gregorio Marañón",
        "Estación del Arte",
    ):
        assert esperado in por_nombre, f"falta {esperado}"

    # Y las que el GTFS ya escribía bien siguen igual: son los 8
    # intercambiadores, que no casan con el anexo y no lo necesitan.
    assert "Puerta del Sol" in por_nombre
    assert "Intercambiador de Plaza de Castilla" in por_nombre

    # La lista cubre casi todas; si un volcado nuevo renumera los ids, esto
    # cae en picado y hay que volver a generarla.
    assert len(cargar_nombres_metro()) > 200

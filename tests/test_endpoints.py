"""
Tests de los endpoints que responden sin salir a la red.

Solo se prueban rutas que contestan desde memoria o que cortan antes de
llamar a EMT o al CRTM. Así los tests no fallan porque una API externa esté
caída, que es exactamente el tipo de fallo que no debe romper una suite.
"""

import datetime
import json

import pytest
from fastapi.testclient import TestClient

from backend import comun
from backend.endpoints import bus
from backend.main import app

cliente = TestClient(app)


def test_una_parada_que_no_existe_da_404():
    """
    Además de ser la respuesta honesta, esta comprobación cierra una vía de
    abuso: el id se interpola en la ruta de la URL de EMT, y esa petición
    lleva nuestro token. Un valor con "../" dentro cambiaba la petición que
    sale del servidor.
    """
    respuesta = cliente.get("/parada/no-existe-esta-parada")

    assert respuesta.status_code == 404


def test_los_intentos_de_inyeccion_se_rechazan_antes_de_llamar_a_emt():
    """
    Ninguno de estos llega a la red: si alguno pasara, el test tardaría
    segundos y podría fallar por causas ajenas.
    """
    for id_malicioso in (
        "../../../mobilitylabs/user/login",
        "72%3Ffoo=bar",  # el "?" codificado, que sí viaja dentro de la ruta
        "72/../../otra",
        "9" * 500,
    ):
        respuesta = cliente.get(f"/parada/{id_malicioso}")
        assert respuesta.status_code == 404, id_malicioso


def test_listar_lineas_no_incluye_el_recorrido():
    """
    Son casi 30.000 ids de parada entre todas las líneas, y el buscador solo
    necesita número, nombre y color. El recorrido se pide aparte.
    """
    lineas = cliente.get("/lineas").json()

    assert lineas
    assert all("sentidos" not in linea for linea in lineas)
    assert {"id", "numero", "nombre", "fuente"} <= set(lineas[0])


def test_una_linea_conocida_trae_su_recorrido_con_nombres():
    respuesta = cliente.get("/linea/EMT-027").json()

    assert respuesta["encontrada"] is True
    assert respuesta["sentidos"]

    primera = respuesta["sentidos"][0]["paradas"][0]
    assert primera["id"]
    assert primera["nombre"]


def test_una_linea_inexistente_se_responde_sin_romper():
    """
    Se contesta con encontrada: False en vez de un 404 porque el frontend
    distingue por ese campo, y un error de red significa otra cosa distinta.
    """
    assert cliente.get("/linea/NO-EXISTE").json()["encontrada"] is False


def test_una_estacion_de_metro_desconocida_no_llama_a_la_api():
    """Corta antes de salir a la red y devuelve una lista de líneas vacía."""
    respuesta = cliente.get("/metro/parada/est_9_999/lineas").json()

    assert respuesta["codLines"] == []


def test_listar_paradas_devuelve_las_cuatro_redes():
    paradas = cliente.get("/paradas").json()

    assert len({parada["fuente"] for parada in paradas}) == 4


def test_los_datos_del_gtfs_se_pueden_cachear():
    """
    Paradas, líneas y colores solo cambian al regenerar el volcado, así que
    piden caché larga: sin ella cada visita vuelve a bajarlos.

    Lo que NO debe llevar esta cabecera es ningún endpoint de tiempos en
    vivo: serviría llegadas de hace una hora como si fueran de ahora. Por eso
    la lista de aquí es explícita y no un recorrido de todas las rutas.
    """
    for ruta in ("/paradas", "/lineas", "/linea/EMT-027", "/metro/lineas/colores"):
        cabecera = cliente.get(ruta).headers.get("cache-control", "")
        assert "max-age=3600" in cabecera, ruta


def test_una_linea_que_no_existe_no_se_cachea():
    """
    Guardar durante un día que una línea no existe es justo lo que no
    interesa: si aparece en el próximo volcado, la respuesta buena tiene que
    llegar ya.
    """
    cabecera = cliente.get("/linea/NO-EXISTE").headers.get("cache-control", "")

    assert cabecera == ""


def test_una_linea_de_metro_desconocida_da_404_sin_llamar_a_la_api():
    """
    Antes esto era un 500. El código llegaba hasta el CRTM, que responde
    {"lines": {}}, y saltaba un KeyError que NO es RequestException: se
    escapaba del manejador que convierte los fallos de API externa en 503.

    Si este test empieza a tardar, es que la validación ha dejado de cortar
    antes de salir a la red.
    """
    respuesta = cliente.get("/metro/linea/linea-que-no-existe/vehiculos")

    assert respuesta.status_code == 404


def test_las_coordenadas_no_arrastran_precision_inutil():
    """
    Los GTFS traen 13 decimales, que son nanómetros. Redondearlas a 5 (algo
    menos de un metro) quita el 25% del peso de la respuesta.
    """
    paradas = cliente.get("/paradas").json()

    for parada in paradas:
        assert len(str(parada["lat"]).split(".")[-1]) <= 5, parada
        assert len(str(parada["lon"]).split(".")[-1]) <= 5, parada


def test_las_paradas_cercanas_llegan_ordenadas_y_son_pocas():
    """
    El atajo para quien abre esto de pie en una parada: /paradas son 254 KB y
    hasta que no llegan no hay ni buscador ni marcadores.

    Las coordenadas son las de Sol, así que la primera tiene que ser de allí.
    """
    respuesta = cliente.get("/paradas/cerca?lat=40.4168&lon=-3.7038")
    cercanas = respuesta.json()

    assert respuesta.status_code == 200
    assert len(cercanas) == 100
    assert "Sol" in cercanas[0]["nombre"] or "Sol" in cercanas[0]["id"]

    # Y de verdad ordenadas: cada una, más lejos que la anterior.
    from backend.endpoints.paradas import _distancia_aproximada

    distancias = [
        _distancia_aproximada(40.4168, -3.7038, p["lat"], p["lon"]) for p in cercanas
    ]
    assert distancias == sorted(distancias)


def test_las_paradas_cercanas_tienen_tope():
    """
    Sin tope, un limite enorme recorre y serializa las 13.533, que es
    exactamente lo que este endpoint viene a evitar.
    """
    cercanas = cliente.get("/paradas/cerca?lat=40.4&lon=-3.7&limite=99999").json()

    assert len(cercanas) == 200


def test_las_paradas_cercanas_pesan_una_fracción_de_la_lista_completa():
    cerca = len(cliente.get("/paradas/cerca?lat=40.4168&lon=-3.7038").content)
    todas = len(cliente.get("/paradas").content)

    assert cerca < todas / 50, f"cerca={cerca} todas={todas}"


def test_los_horarios_del_interurbano_son_horas_reales():
    """
    El CRTM publica horas de paso: 1,24 M de filas en stop_times y CERO en
    frequencies. Comprobado contra la tabla oficial de la línea 191, cuyas 32
    horas distintas coinciden una a una con las del volcado.
    """
    datos = cliente.get("/linea/CRTM-8__191___/horarios").json()

    assert datos["disponible"] is True
    assert datos["tipo"] == "horas"

    salidas = datos["sentidos"][0]["dias"][0]["salidas"]
    assert "06:00" in salidas and "06:40" in salidas and "06:55" in salidas
    # Los nocturnos de la tabla oficial, normalizados a hora de reloj.
    assert "00:30" in salidas and "02:30" in salidas


def test_los_horarios_de_la_emt_son_frecuencias():
    """
    EMT no publica horas de paso, publica intervalos. Enseñar "pasa a las
    7:03" sería inventarse una precisión que el origen no tiene.
    """
    datos = cliente.get("/linea/EMT-027/horarios").json()

    assert datos["tipo"] == "frecuencias"

    franjas = datos["sentidos"][0]["dias"][0]["franjas"]
    assert franjas
    assert all({"desde", "hasta", "cada"} <= set(f) for f in franjas)
    assert all(f["cada"] > 0 for f in franjas)


def test_se_avisa_cuando_el_volcado_no_distingue_tipos_de_dia():
    """
    101 de las 340 líneas del CRTM traen un único servicio de "todos los días".
    El panel tiene que poder decirlo en vez de dar a entender que solo hay un
    horario; la 191 es una de ellas y la 421 no.
    """
    sin_tipos = cliente.get("/linea/CRTM-8__191___/horarios").json()
    con_tipos = cliente.get("/linea/CRTM-8__421___/horarios").json()

    assert sin_tipos["sinTiposDeDia"] is True
    assert con_tipos["sinTiposDeDia"] is False

    dias = [b["dias"] for b in con_tipos["sentidos"][0]["dias"]]
    assert "Laborables" in dias and "Sábados" in dias


def test_los_horarios_de_una_linea_desconocida_dan_404():
    assert cliente.get("/linea/NO-EXISTE/horarios").status_code == 404


def _afluencia(linea, fecha):
    return cliente.get(f"/linea/{linea}/afluencia?fecha={fecha}").json()


def test_un_laborable_normal_usa_su_tipo_de_dia_y_la_hora_punta_de_la_27():
    """
    Fija el precalculado: si un CSV nuevo viniera con las columnas cambiadas,
    la 27 dejaría de tener su pico de las 8h en un laborable.
    """
    datos = _afluencia("EMT-027", "2026-12-10")  # jueves

    assert datos["perfil"] == "LA" and datos["evento"] is None
    assert len(datos["porAutobus"]) == 31
    assert max(range(11), key=lambda h: datos["porAutobus"][h] or 0) == 8
    umbral_bajo, umbral_alto = datos["umbrales"]
    assert umbral_bajo < umbral_alto


def test_nochebuena_usa_el_perfil_de_otras_nochebuenas():
    datos = _afluencia("EMT-027", "2026-12-24")

    assert datos["perfil"] == "evento"
    assert datos["evento"] == {"clave": "nochebuena", "cortes": False}
    # Por la tarde cae en picado: a las 20h no se parece a un jueves normal.
    assert datos["porAutobus"][20] < _afluencia("EMT-027", "2026-12-17")["porAutobus"][20] / 2


def test_el_maraton_avisa_de_cortes():
    assert _afluencia("EMT-027", "2027-04-25")["evento"]["cortes"] is True


def test_un_buho_trae_la_madrugada_del_dia_anterior():
    madrugada = _afluencia("EMT-501", "2026-12-12")["madrugada"]

    assert len(madrugada) == 7 and all(v is not None for v in madrugada[:4])


def test_la_afluencia_solo_existe_en_la_emt_y_con_fecha_valida():
    metro = next(i for i in comun.LINEAS_POR_ID if i.startswith("METRO-"))

    assert _afluencia(metro, "2026-12-10") == {"disponible": False}
    assert cliente.get("/linea/NO-EXISTE/afluencia?fecha=2026-12-10").status_code == 404
    assert cliente.get("/linea/EMT-027/afluencia?fecha=mañana").status_code == 400


def test_las_hojas_oficiales_se_construyen_bien_para_cada_red():
    """
    El CRTM publica la tabla de horarios de cada línea como imagen, una por
    sentido: /datos_lineas/horarios/{MODO}{NUMERO}H{1|2}.png

    Las dos redes NO se construyen igual, y es el error fácil: el route_id del
    CRTM ya lleva su modo delante ("8__191___" -> "8191"), mientras que el de
    EMT es solo el número y hay que anteponerle el 6. Anteponerlo también al
    del CRTM daba "88191" y un 404.
    """
    interurbano = cliente.get("/linea/CRTM-8__191___/horarios").json()["imagenes"]
    urbano = cliente.get("/linea/EMT-103/horarios").json()["imagenes"]

    assert [i["sentido"] for i in interurbano] == ["Ida", "Vuelta"]
    assert interurbano[0]["url"].endswith("/8191H1.png")
    assert interurbano[1]["url"].endswith("/8191H2.png")

    assert urbano[0]["url"].endswith("/6103H1.png")
    assert urbano[1]["url"].endswith("/6103H2.png")


def test_metro_no_tiene_hojas_oficiales():
    """
    Comprobado contra la web del CRTM: Metro devuelve 404 en todas. Es
    coherente, porque publica frecuencias y no horas de paso, así que ahí se
    enseña la tabla construida desde el GTFS.
    """
    datos = cliente.get("/linea/METRO-4__2___/horarios").json()

    assert datos["imagenes"] is None
    assert datos["tipo"] == "frecuencias"


# --- INCIDENCIAS ---
#
# Estas tres NO salen a la red, como el resto del archivo: se sustituye la
# llamada a EMT por una respuesta de mentira. Antes sí salían, y pasaban en
# local porque había un .env con credenciales; en CI, que no lo tiene,
# reventaron. La suite tiene que fallar por el código, no por el entorno.


def _respuesta_de_mentira():
    """
    Una respuesta de llegadas con la forma exacta que devuelve EMT, con tres
    incidencias que caen cada una en un estado distinto.

    Las fechas son relativas a ahora a propósito: con fechas fijas, el test
    empezaría a mentir el día que se pasaran, y no de golpe sino en silencio.
    """
    ahora = datetime.datetime.now()

    def emt(momento):
        return momento.strftime("%d/%m/%Y %H:%M:%S")

    return {
        "code": "00",
        "data": [
            {
                "Arrive": [
                    {"line": "27", "estimateArrive": 120, "stop": "72"},
                    {"line": "150", "estimateArrive": 480, "stop": "72"},
                ],
                "Incident": {
                    "ListaIncident": {
                        "data": [
                            {
                                "title": "Corte en Gran Vía",
                                "description": (
                                    "Corte de 10:00 a 20:00. " + "x" * 4000
                                    # EMT cierra cada aviso con su logotipo
                                    # en HTML, pensado para un lector RSS.
                                    + "<p><img src='http://feeds.emtmadrid.es"
                                    ":8082/images/00-Logo-RSS_Corporativo.png'/></p>"
                                ),
                                "rssFrom": emt(ahora - datetime.timedelta(days=1)),
                                "rssTo": emt(ahora + datetime.timedelta(days=1)),
                            },
                            {
                                "title": "Obras en Atocha",
                                "description": "y" * 4000,
                                "rssFrom": emt(ahora + datetime.timedelta(days=3)),
                                "rssTo": emt(ahora + datetime.timedelta(days=5)),
                            },
                            {
                                "title": "Cabalgata, ya pasada",
                                "description": "z" * 4000,
                                "rssFrom": emt(ahora - datetime.timedelta(days=9)),
                                "rssTo": emt(ahora - datetime.timedelta(days=8)),
                            },
                        ]
                    }
                },
            }
        ],
    }


@pytest.fixture
def sin_salir_a_emt(monkeypatch):
    """
    Sustituye la llamada a EMT y vacía la caché de incidencias.

    Devuelve SIEMPRE EL MISMO objeto, que es lo que hace la caché de
    emt_client y lo que hace posible que el test de la mutación falle: si
    /parada le quitara el bloque al original en vez de a una copia, la
    segunda lectura ya lo encontraría vacío.
    """
    compartida = _respuesta_de_mentira()

    monkeypatch.setattr(bus, "obtener_llegadas_parada", lambda stop_id: compartida)
    monkeypatch.setattr(bus, "_cache_incidencias", None)
    monkeypatch.setattr(bus, "_incidencias_pedidas_en", 0.0)

    return compartida


def test_las_llegadas_no_arrastran_las_incidencias(sin_salir_a_emt):
    """
    EMT las manda dentro de la misma respuesta, y medidas contra la API real
    eran el 87% de su peso: 19 KB de 22. El poller pide esto CADA 10
    SEGUNDOS, así que dejarlas ahí sería servir dos docenas de avisos de toda
    la red —la mayoría de semanas pasadas— a alguien que solo quiere saber
    cuándo pasa su autobús, con datos móviles y en la calle.
    """
    devuelto = cliente.get("/parada/72")
    datos = devuelto.json()

    assert "Incident" not in datos["data"][0]

    # Y las llegadas, que son el motivo de la petición, siguen ahí.
    assert len(datos["data"][0]["Arrive"]) == 2

    # El peso se compara con el del original en vez de con un número fijo:
    # así la comprobación sigue significando lo mismo si cambia el tamaño de
    # los datos de prueba.
    entero = len(json.dumps(sin_salir_a_emt))
    assert len(devuelto.content) < entero / 2


def test_las_esperas_de_emt_descuentan_lo_que_lleva_en_cache(sin_salir_a_emt, monkeypatch):
    """
    estimateArrive cuenta desde la consulta a EMT, y la respuesta puede salir
    de la caché de 30 s. Sin descontarlo, un autobús a 100 s salía a 2 min.
    Y el original de la caché no se toca: lo leen otros.
    """
    import time

    monkeypatch.setattr(bus.emt_client, "_cache_paradas", {"72": (None, time.time() - 20)})

    datos = cliente.get("/parada/72").json()

    assert [b["estimateArrive"] for b in datos["data"][0]["Arrive"]] == [100, 460]
    assert datos["antiguedad"] == 20
    assert sin_salir_a_emt["data"][0]["Arrive"][0]["estimateArrive"] == 120


def test_un_token_rechazado_por_emt_se_renueva(monkeypatch):
    """
    EMT contesta 401 (code "80") a un token que no reconoce. Antes el guardado
    seguía valiendo hasta 23 h y la instancia daba 503 todo ese tiempo.
    """
    from backend import emt_client

    tokens = iter(["viejo", "nuevo"])
    monkeypatch.setattr(emt_client, "_cache_paradas", {})
    monkeypatch.setattr(emt_client, "_token_cacheado", None)
    monkeypatch.setattr(emt_client, "obtener_token", lambda: emt_client._token_cacheado or next(tokens))
    monkeypatch.setattr(emt_client, "json_acotado", lambda respuesta, plazo: {"usado": respuesta.token})

    class Respuesta:
        is_redirect = False

        def __init__(self, token):
            self.token = token
            self.status_code = 200 if token == "nuevo" else 401

        def raise_for_status(self):
            if self.status_code >= 400:
                raise emt_client.requests.HTTPError("401")

        def close(self):
            pass

    usados = []

    def post(url, headers, **_):
        usados.append(headers["accessToken"])
        emt_client._token_cacheado = headers["accessToken"]
        return Respuesta(headers["accessToken"])

    monkeypatch.setattr(emt_client._sesion, "post", post)

    assert emt_client.obtener_llegadas_parada("72") == {"usado": "nuevo"}
    assert usados == ["viejo", "nuevo"]


def test_quitarlas_de_las_llegadas_no_se_las_quita_a_incidencias(sin_salir_a_emt):
    """
    Las dos rutas leen de la MISMA caché de emt_client, así que quitar el
    bloque del original se las vaciaba a quien sí las quiere. Pasó al
    escribirlo, y el síntoma era desconcertante: /incidencias devolvía cero
    justo después de consultar una parada.
    """
    cliente.get("/parada/72")
    primera = cliente.get("/incidencias").json()

    cliente.get("/parada/72")
    segunda = cliente.get("/incidencias").json()

    assert primera["incidencias"], "sin avisos no se prueba nada"
    assert len(segunda["incidencias"]) == len(primera["incidencias"])


def test_cada_incidencia_dice_si_sigue_o_ya_terminó(sin_salir_a_emt):
    """
    Es lo único que hace útil la lista: la API devuelve un arrastre de
    semanas, así que sin el estado se estarían enseñando avisos de cosas que
    ya ocurrieron.
    """
    datos = cliente.get("/incidencias").json()

    estados = [i["estado"] for i in datos["incidencias"]]

    # Una de cada, y en este orden: lo que está pasando ahora va primero.
    assert estados == ["en_curso", "programada", "terminada"]

    # Los dos contadores van por separado porque el panel los cuenta juntos
    # para decidir si enseña el botón, pero los distingue al escribir el
    # título: una está pasando y la otra todavía se puede esquivar.
    assert datos["enCurso"] == 1
    assert datos["programadas"] == 1


def test_los_avisos_llegan_sin_el_html_de_dentro(sin_salir_a_emt):
    """
    EMT manda la descripción en HTML, no en texto: las 21 de hoy terminan con
    su logotipo corporativo en un <img>. El panel pinta con textContent, así
    que no se interpretaba —no había inyección posible— pero se leía
    literalmente, etiquetas incluidas, al final de cada aviso.
    """
    datos = cliente.get("/incidencias").json()

    descripciones = [i["descripcion"] for i in datos["incidencias"]]

    assert not any("<" in d for d in descripciones)
    assert not any("RSS_Corporativo" in d for d in descripciones)

    # Y el texto de verdad sigue estando: quitar el HTML no puede llevárselo.
    assert any(d.startswith("Corte de 10:00 a 20:00.") for d in descripciones)


def test_las_lineas_de_cada_parada_salen_de_los_recorridos():
    """
    El buscador pinta con esto los distintivos bajo cada resultado. Se fijan
    dos casos conocidos —una parada de bus con muchas líneas y una estación
    de Metro con una— y que solo haya ids de línea que existen: un id
    huérfano saldría como un distintivo vacío.
    """
    respuesta = cliente.get("/paradas/lineas")

    assert respuesta.status_code == 200
    lineas = respuesta.json()

    assert "EMT-027" in lineas["72"]
    assert lineas["est_4_323"] == ["METRO-4__2___"]
    assert all(
        id_linea in comun.LINEAS_POR_ID
        for ids in lineas.values()
        for id_linea in ids
    )


def test_la_forma_de_una_linea_sigue_las_calles_en_los_dos_sentidos():
    """
    El trazado sale de shapes.txt (scripts/precalcular_formas.py). Se fija que
    la 27 tenga los dos sentidos, que caigan en Madrid y que la forma pase
    cerca de sus paradas: un id de línea cruzado con otro dibujaría una ruta
    entera en el sitio equivocado sin que nada fallara.
    """
    respuesta = cliente.get("/linea/EMT-027/forma")

    assert respuesta.status_code == 200
    sentidos = respuesta.json()["sentidos"]
    assert set(sentidos) == {"0", "1"}

    # El frontend empareja cada recorrido con su trazado por esta clave.
    recorrido = cliente.get("/linea/EMT-027").json()
    assert {s["sentido"] for s in recorrido["sentidos"]} == set(sentidos)

    for puntos in sentidos.values():
        assert len(puntos) > 10
        assert all(40.3 < lat < 40.6 and -3.85 < lon < -3.55 for lat, lon in puntos)

    # La primera parada del recorrido está a menos de 100 m de algún punto.
    primera = comun.PARADAS_POR_ID[comun.LINEAS_POR_ID["EMT-027"]["sentidos"][0]["paradas"][0]]
    cerca = min(
        ((lat - primera["lat"]) * 111_000) ** 2 + ((lon - primera["lon"]) * 85_000) ** 2
        for puntos in sentidos.values()
        for lat, lon in puntos
    )
    assert cerca < 100**2


def test_una_linea_sin_forma_o_inexistente():
    assert cliente.get("/linea/METRO-4__2___/forma").json() == {"sentidos": {}}
    assert cliente.get("/linea/no-existe/forma").status_code == 404


def test_el_enlace_de_un_aviso_solo_pasa_si_es_de_la_emt():
    """Va a un href: un «javascript:» o un dominio ajeno no deben llegar."""
    real = "http://feeds.emtmadrid.es:8082/docs/aviso.pdf"
    assert bus._enlace_seguro(real) == real
    assert bus._enlace_seguro("https://www.emtmadrid.es/x.pdf")
    for malo in (
        "javascript:alert(1)",
        # Con host de la EMT: solo lo para la comprobación del esquema.
        "javascript://www.emtmadrid.es/%0Aalert(1)",
        "data:text/html,<script>",
        "https://ejemplo.com/x.pdf",
        "https://evilemtmadrid.es/x.pdf",
        "https://emtmadrid.es.ejemplo.com/x.pdf",
        "http://[::1",
        None,
        "",
    ):
        assert bus._enlace_seguro(malo) is None, malo


def test_una_redireccion_de_emt_es_un_fallo_y_no_se_sigue():
    """Las credenciales van en cabeceras propias, que requests no quita al
    cambiar de host: un 3xx tiene que cortarse, no seguirse."""
    import requests
    from backend import emt_client

    redireccion = requests.Response()
    redireccion.status_code = 302
    redireccion.headers["location"] = "https://ejemplo.com/"
    with pytest.raises(requests.RequestException):
        emt_client._sin_redirecciones(redireccion)

    normal = requests.Response()
    normal.status_code = 200
    emt_client._sin_redirecciones(normal)

def test_el_registro_de_un_fallo_externo_no_lleva_lo_que_se_busco(capsys):
    """La URL de /direcciones lleva lo escrito («calle mayor 5»): al registro
    solo van la ruta propia, el tipo de error, el código y el host."""
    import types
    import requests
    from backend.main import fallo_de_api_externa

    pedida = requests.Request(
        "GET", "https://www.cartociudad.es/geocoder/api/geocoder/candidates",
        params={"q": "calle mayor 5"},
    ).prepare()
    respuesta = requests.Response()
    respuesta.status_code = 502
    respuesta.url = pedida.url
    respuesta.reason = "Bad Gateway"
    respuesta.request = pedida
    try:
        respuesta.raise_for_status()
    except requests.HTTPError as error:
        excepcion = error

    peticion = types.SimpleNamespace(url=types.SimpleNamespace(path="/direcciones"))
    assert fallo_de_api_externa(peticion, excepcion).status_code == 503

    registro = capsys.readouterr().out
    assert "www.cartociudad.es" in registro and "502" in registro
    assert "mayor" not in registro and "q=" not in registro

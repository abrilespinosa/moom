"""
Andamiaje para los tests de frontend.

La idea, en una frase: se copia frontend/ a un directorio temporal, allí se
cambia lo justo para que la página no salga a internet, y se abre con Chrome
en modo headless para leer el DOM que queda después de ejecutar el JavaScript.

Es la misma técnica que ya estaba documentada para depurar a mano; aquí solo
se automatiza. Tres cosas se tocan en la copia, y ninguna en el frontend real:

1. URL_BACKEND apunta al backend de mentira que sirve este mismo archivo, en
   vez de a 127.0.0.1:8000. Así los tests no necesitan un uvicorn levantado ni
   dependen de que EMT o el CRTM respondan.
2. Leaflet se sustituye por leaflet_falso.js. Desde que se autoaloja ya no es
   por la red, sino porque aquí no se prueba Leaflet: es código de otros.
3. Se añade al final un guion de prueba, que es lo que cada test quiere probar.

Todo se sirve desde UN solo servidor y, por tanto, desde un solo origen: así
no hay CORS de por medio, igual que en producción.
"""

import json
import http.server
import os
import re
import shutil
import socketserver
import subprocess
import threading
import time

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIRECTORIO_FRONTEND = os.path.join(RAIZ, "frontend")
LEAFLET_FALSO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "leaflet_falso.js")

# Dónde está Chrome. La ruta por defecto es la de macOS, que es donde se
# desarrolla esto; en otro sistema se indica con la variable de entorno
# CHROME_PARA_TESTS en vez de tocar el archivo.
#
# Si no está, los tests se saltan con un motivo legible en vez de reventar con
# un FileNotFoundError: en GitHub Actions no hay Chrome en esta ruta, y que la
# suite entera se caiga por eso sería peor que no ejecutarlos.
CHROME = os.environ.get(
    "CHROME_PARA_TESTS", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
)

# Prefijo del backend de mentira. Va colgando del mismo servidor que sirve la
# página para que compartan origen.
RUTA_API = "/api-de-mentira"

# Cuánto tiempo virtual se le deja correr a la página. No son segundos de
# reloj: --virtual-time-budget adelanta los temporizadores, así que esto se
# consume en mucho menos tiempo real.
PRESUPUESTO_MS = 12000


# --- Datos que devuelve el backend de mentira ---------------------------------
#
# Escritos a mano y a propósito pequeños. Tienen la MISMA forma que los del
# backend de verdad (comprobado contra sus endpoints), pero con lo mínimo para
# que se pueda razonar sobre lo que debería salir en pantalla: si un test dice
# que buscar "27" pone la línea 27 primero, aquí se ve por qué.

PARADAS = [
    {"id": "72", "nombre": "Cibeles", "lat": 40.41926, "lon": -3.69333, "fuente": "EMT"},
    {"id": "270", "nombre": "Atocha", "lat": 40.40736, "lon": -3.69175, "fuente": "EMT"},
    {
        "id": "par_8_06002",
        "nombre": "Avenida de America",
        "lat": 40.43819,
        "lon": -3.67736,
        "fuente": "CRTM",
    },
    {
        "id": "est_4_323",
        "nombre": "Alsacia",
        "codAnden": "4_323",
        "lat": 40.41829,
        "lon": -3.62351,
        "fuente": "METRO",
        "accesibilidad": "universal",
    },
    # Las tres de abajo existen para poder distinguir los cuatro casos de
    # accesibilidad, que es lo único que hace comprobable esta parte.
    {
        "id": "est_4_77",
        "nombre": "Chueca",
        "codAnden": "4_77",
        "lat": 40.42260,
        "lon": -3.69700,
        "fuente": "METRO",
        "accesibilidad": "solo_ascensor",
    },
    {
        # El caso peligroso: tiene medidas complementarias pero NI ascensor NI
        # rampa, así que NO puede llevar el icono de silla ni contar como
        # accesible. Es el error que más daño haría de todos los posibles.
        "id": "est_4_88",
        "nombre": "Lavapies",
        "codAnden": "4_88",
        "lat": 40.40880,
        "lon": -3.70090,
        "fuente": "METRO",
        "accesibilidad": "solo_medidas",
    },
    {
        # Y una sin dato ninguno: no todas las estaciones están en la lista
        # oficial de Metro (76 de 242 no aparecen).
        "id": "est_4_99",
        "nombre": "Tirso de Molina",
        "codAnden": "4_99",
        "lat": 40.41190,
        "lon": -3.70320,
        "fuente": "METRO",
    },
    # Cercanías. Recoletos y no Atocha, que ya sale en otros tests como parada
    # de autobús y cambiaría lo que encuentran sus búsquedas.
    {
        "id": "cer_18001",
        "nombre": "Recoletos",
        "lat": 40.42262,
        "lon": -3.69153,
        "fuente": "CERCANIAS",
    },
]

LINEAS = [
    {
        "id": "EMT-027",
        "numero": "27",
        "nombre": "Plaza Castilla - Embajadores",
        "fuente": "EMT",
        "color": "0178BC",
        "colorTexto": "FFFFFF",
    },
    {
        "id": "EMT-270",
        "numero": "270",
        "nombre": "Canillejas - Torrejon",
        "fuente": "EMT",
        "color": "0178BC",
        "colorTexto": "FFFFFF",
    },
    {
        # Número bajo, pero con "27" en el NOMBRE. Es el caso que hace falta
        # para que el desempate de buscarLineas() se note: buscando "27" esta
        # línea también coincide, y por orden numérico (4 < 27) se colocaría
        # la primera. Sin una línea así en estos datos, el test pasaba igual
        # con el desempate borrado, o sea que no probaba nada.
        "id": "EMT-004",
        "numero": "4",
        "nombre": "Barrio del Pilar - 27 de Enero",
        "fuente": "EMT",
        "color": "0178BC",
        "colorTexto": "FFFFFF",
    },
    {
        "id": "METRO-4__2___",
        "numero": "2",
        "nombre": "Las Rosas - Cuatro Caminos",
        "fuente": "METRO",
        "color": "ED1C24",
        "colorTexto": "FFFFFF",
    },
]

COLORES_METRO = {
    "4__2___": {"numero": "2", "color": "ED1C24", "color_texto": "FFFFFF"},
    "4__3___": {"numero": "3", "color": "FFE114", "color_texto": "000000"},
}

RECORRIDO_27 = {
    "encontrada": True,
    "id": "EMT-027",
    "numero": "27",
    "nombre": "Plaza Castilla - Embajadores",
    "fuente": "EMT",
    "color": "0178BC",
    "colorTexto": "FFFFFF",
    "sentidos": [
        {
            "sentido": "0",
            "destino": "EMBAJADORES",
            "paradas": [
                {"id": "72", "nombre": "Cibeles"},
                {"id": "270", "nombre": "Atocha"},
            ],
        },
        # El otro sentido no pasa por la 72. test_ruta_de_un_autobus.py le
        # da la vuelta a la lista para que falle si app.js se queda con el
        # primer sentido en vez de buscar el que pasa por la parada abierta.
        {
            "sentido": "1",
            "destino": "PLAZA CASTILLA",
            "paradas": [
                {"id": "270", "nombre": "Atocha"},
            ],
        },
    ],
}

# El trazado por calles de la 27, un sentido distinto del otro para saber
# cuál se ha dibujado.
FORMA_27 = {
    "sentidos": {
        "0": [[40.41926, -3.69333], [40.41000, -3.69500], [40.40500, -3.70200]],
        "1": [[40.46700, -3.68900], [40.44000, -3.69000]],
    }
}

# Un par de llegadas de EMT con la forma cruda de su API (data[0].Arrive).
LLEGADAS_EMT = {
    "data": [
        {
            # geometry es obligatorio: app.js pinta un marcador por autobús
            # y lee bus.geometry.coordinates ([lon, lat]) antes de nada.
            "Arrive": [
                {
                    "line": "27",
                    "destination": "EMBAJADORES",
                    "estimateArrive": 120,
                    "geometry": {"coordinates": [-3.69333, 40.41926]},
                },
                {
                    "line": "27",
                    "destination": "EMBAJADORES",
                    "estimateArrive": 600,
                    "geometry": {"coordinates": [-3.69500, 40.42000]},
                },
            ]
        }
    ]
}

# Una estación de Metro con una línea y un tren, para poder reproducir la
# carrera entre la respuesta y el botón Volver.
METRO_ALSACIA = {
    "estacion": "ALSACIA",
    "codStop": "est_4_323",
    "codLines": ["4__2___"],
    "llegadas": [
        {
            "codLine": "4__2___",
            "linea": "2",
            "destino": "LAS ROSAS",
            "tiempos": ["2026-08-31T21:05:00+02:00"],
        }
    ],
}

VEHICULOS_L2 = {
    "linea": "Las Rosas-Cuatro Caminos",
    "codLine": "4__2___",
    "color": "ED1C24",
    "colorTexto": "FFFFFF",
    # "line" es obligatorio: app.js lee tren.line.shortDescription para el
    # número del distintivo y tren.line.description para el sentido. Sin él
    # revienta, el try lo traga y el test miente diciendo que no hay trenes.
    "vehiculos": [
        {
            "codVehicle": "1001",
            "coordinates": {"latitude": 40.4183, "longitude": -3.6235},
            "line": {
                "shortDescription": "2",
                "description": "2-Las Rosas-Cuatro Caminos",
            },
        },
        {
            "codVehicle": "1002",
            "coordinates": {"latitude": 40.4200, "longitude": -3.6300},
            "line": {
                "shortDescription": "2",
                "description": "2-Cuatro Caminos-Las Rosas",
            },
        },
    ],
}

# Tres avisos, uno de cada estado. Con los tres se puede comprobar que el
# contador solo cuenta los EN CURSO y que los terminados se enseñan igual,
# atenuados, porque saber que el desvío ya acabó también informa.
INCIDENCIAS = {
    "enCurso": 1,
    "programadas": 1,
    "incidencias": [
        {
            "titulo": "Corte en Gran Vía. Afectadas 4 líneas de EMT.",
            "descripcion": "Hoy, de 10:00 a 20:00, las líneas 1, 2, 44 y 133 circulan desviadas.",
            "causa": "04 - Manifestación",
            "efecto": "05 - Desvío programado",
            "desde": "01/09/2026 10:00:00",
            "hasta": "01/09/2026 20:00:00",
            "estado": "en_curso",
            "masInfo": "https://www.crtm.es/aviso.pdf",
        },
        {
            "titulo": "Carrera popular en Castellana. Afectadas 9 líneas.",
            "descripcion": "El 3 de septiembre, de 18:30 a 21:00.",
            "causa": "12 - Evento deportivo",
            "efecto": "05 - Desvío programado",
            "desde": "03/09/2026 18:30:00",
            "hasta": "03/09/2026 21:00:00",
            "estado": "programada",
            "masInfo": None,
        },
        {
            "titulo": "Obras en Atocha. Afectada la línea 27.",
            "descripcion": "El 20 de agosto, de 08:00 a 14:00.",
            "causa": "02 - Obras",
            "efecto": "05 - Desvío programado",
            "desde": "20/08/2026 08:00:00",
            "hasta": "20/08/2026 14:00:00",
            "estado": "terminada",
            "masInfo": None,
        },
    ],
}

# El planificador: Alsacia -> Recoletos (Cercanías). Misma forma que /ruta.
# Las horas van respecto a ahora porque la interfaz las cuenta desde ahí.
L2 = {"id": "METRO-4__2___", "numero": "2", "color": "ED1C24", "colorTexto": "FFFFFF", "fuente": "METRO"}
L3 = {"id": "METRO-4__3___", "numero": "3", "color": "FFD000", "colorTexto": "1F2937", "fuente": "METRO"}


def _estacion(id_, nombre):
    return {"id": id_, "nombre": nombre}


ALSACIA, TIRSO, CHUECA, RECOLETOS = (
    _estacion("est_4_323", "Alsacia"),
    _estacion("est_4_99", "Tirso de Molina"),
    _estacion("est_4_77", "Chueca"),
    _estacion("cer_18001", "Recoletos"),
)


def _tren(linea, desde, hasta, salida, llegada, en_vivo, hacia="Cuatro Caminos", estimada=False):
    return {
        "tipo": "tren", "linea": linea, "desde": desde, "hasta": hasta, "hacia": hacia,
        "paradas": 1, "recorrido": [desde["id"], hasta["id"]], "salida": salida, "llegada": llegada,
        "enVivo": en_vivo, "aproximado": not en_vivo, "estimada": estimada,
    }


def _pasillo(desde, hasta, llegada, segundos, por_la_calle):
    return {"tipo": "pasillo", "desde": desde, "hasta": hasta, "segundos": segundos,
            "llegada": llegada, "porLaCalle": por_la_calle}


def _ruta(ruta):
    """
    Lo rápido sale con dos rutas y "pendientes"; lo completo (completa=true)
    trae una tercera que llega ANTES, para ver que se reordena.
    """
    ahora = int(time.time())
    transbordo = {
        "llegada": ahora + 1700, "trenes": 2, "aproximada": True, "paseoInicial": 0, "paseoFinal": 0,
        "pasos": [
            _tren(L2, ALSACIA, TIRSO, ahora + 60, ahora + 660, True),
            _tren(L3, TIRSO, CHUECA, ahora + 900, ahora + 1230, False, hacia="Moncloa", estimada=True),
            _pasillo(CHUECA, RECOLETOS, ahora + 1700, 470, True),
        ],
    }
    directa = {
        "llegada": ahora + 2100, "trenes": 1, "aproximada": False, "paseoInicial": 0, "paseoFinal": 0,
        "pasos": [
            _tren(L2, ALSACIA, CHUECA, ahora + 300, ahora + 1700, True),
            _pasillo(CHUECA, RECOLETOS, ahora + 2100, 400, False),
        ],
    }
    # Con una línea cerrada no hay camino: así se ve el mensaje de los cortes.
    if "cerradas=" in ruta:
        return {"ahora": ahora, "cercanias": True, "pendientes": False, "rutas": []}
    if "completa=true" not in ruta:
        return {"ahora": ahora, "cercanias": True, "pendientes": True, "rutas": [transbordo, directa]}
    mejor = {
        "llegada": ahora + 1500, "trenes": 1, "aproximada": False, "paseoInicial": 0, "paseoFinal": 0,
        "pasos": [
            _tren(L2, ALSACIA, TIRSO, ahora + 120, ahora + 700, True),
            _pasillo(TIRSO, RECOLETOS, ahora + 1500, 800, None),
        ],
    }
    return {"ahora": ahora, "cercanias": True, "pendientes": False, "rutas": [mejor, transbordo, directa]}


# Todas las horas de servicio con dato, subiendo de 10 a 100 viajeros por
# autobús: así la hora actual siempre tiene nivel, sea cuando sea que se
# ejecute el test, y los tres niveles salen con umbrales 40 y 70.
# El guion puede sustituir esta respuesta en afluenciaCacheada para probar
# eventos y avisos.
AFLUENCIA_27 = {
    "disponible": True,
    "fecha": "2026-12-10",
    "porAutobus": [10 + 3 * h for h in range(31)],
    "madrugada": [None] * 7,
    "umbrales": [40, 70],
    "perfil": "LA",
    "evento": None,
    "desde": "2023-01-01",
    "hasta": "2025-12-31",
}

# Un tren de cada caso que distingue la tarjeta: con retraso, en hora, sin dato
# en vivo y cancelado. Las horas son epoch fijos (1800000000 son las 09:00 en
# Madrid), así que el texto esperado no depende de cuándo se ejecute el test.
def _tren_cercanias(viaje, estado, programada, estimada=None, retraso=None, posicion=None):
    return {
        "viaje": viaje, "linea": "CERCANIAS-C3", "numero": "C3", "color": "952585",
        "colorTexto": "FFFFFF", "destino": "Aranjuez", "estado": estado,
        "programada": programada, "estimada": estimada, "retraso": retraso, "posicion": posicion,
    }


# Los avisos de Renfe (/cercanias/avisos): uno de línea, que va a la vista de
# avisos, y uno de estación (un ascensor), que solo sale en su ficha.
AVISO_RENFE_LINEA = {
    "id": "AVISO_1", "texto": "Avería entre Atocha y Villaverde Alto.", "lineas": ["C3"],
    "estaciones": [], "estado": "en_curso", "desde": 1799990000, "hasta": None,
}
AVISO_RENFE_ASCENSOR = {
    "id": "INFO_2", "texto": "Ascensor de Recoletos fuera de servicio.", "lineas": [],
    "estaciones": ["cer_18001"], "estado": "en_curso", "desde": 1799990000, "hasta": None,
}
AVISOS_RENFE = {"avisos": [AVISO_RENFE_LINEA, AVISO_RENFE_ASCENSOR]}

LLEGADAS_CERCANIAS = {
    "estacion": "Recoletos",
    "codStop": "cer_18001",
    "ahora": 1799999000,
    "horarioDisponible": True,
    "avisos": [AVISO_RENFE_LINEA, AVISO_RENFE_ASCENSOR],
    "trenes": [
        _tren_cercanias("tarde", "en_vivo", 1800000000, 1800000300, 5, {"lat": 40.41, "lon": -3.69}),
        _tren_cercanias("puntual", "en_vivo", 1800000600, 1800000600, 0),
        _tren_cercanias("sin_dato", "programado", 1800000900),
        _tren_cercanias("cancelado", "cancelado", 1800000900),
    ],
}


# El tren de «7 min» se calcula en CADA petición, relativo al reloj real. Fijo
# al importar el conftest, en CI el test corría más de un minuto después y
# salía «6 min». 450 s y no 420 para que el redondeo hacia abajo dé 7.
def llegadas_cercanias():
    ahora = int(time.time())
    pronto = _tren_cercanias("pronto", "en_vivo", ahora + 450, ahora + 450, 0)
    return {**LLEGADAS_CERCANIAS, "trenes": [*LLEGADAS_CERCANIAS["trenes"], pronto]}

# Tres estaciones a distinta distancia de Sol (el centro del mapa de mentira),
# desordenadas a propósito: la lista tiene que ordenarlas.
BICIMAD = {
    "actualizado": 1800000000,
    "estaciones": [
        {"id": "3", "nombre": "Lejos", "lat": 40.45, "lon": -3.69,
         "bicis": 1, "anclajes": 20, "alquila": True, "devuelve": True},
        {"id": "1", "nombre": "Sol", "lat": 40.4168, "lon": -3.7036,
         "bicis": 5, "anclajes": 10, "alquila": True, "devuelve": True},
        {"id": "2", "nombre": "Ópera", "lat": 40.4180, "lon": -3.7100,
         "bicis": 0, "anclajes": 0, "alquila": False, "devuelve": False},
    ],
}

RESPUESTAS = {
    "/bicimad": BICIMAD,
    # Como sale de CartoCiudad: sin tildes y con el tipo de vía pelado. El
    # navegador le pone el nombre de OpenStreetMap («Calle de Alcalá 120»).
    "/direcciones": {"direcciones": [
        {"nombre": "Calle Alcala 120", "zona": "Madrid", "lat": 40.42624, "lon": -3.67217},
    ]},
    "/cercanias/estacion/cer_18001": llegadas_cercanias,
    "/cercanias/avisos": AVISOS_RENFE,
    "/crtm/avisos": {"avisos": []},
    "/paradas": PARADAS,
    "/incidencias": INCIDENCIAS,
    "/metro/parada/est_4_323": METRO_ALSACIA,
    "/metro/parada/est_4_323/lineas": {"codStop": "est_4_323", "codLines": ["4__2___"]},
    "/metro/linea/4__2___/vehiculos": VEHICULOS_L2,
    "/lineas": LINEAS,
    "/metro/lineas/colores": COLORES_METRO,
    "/linea/EMT-027": RECORRIDO_27,
    "/linea/EMT-027/forma": FORMA_27,
    "/linea/EMT-027/afluencia": AFLUENCIA_27,
    "/parada/72": LLEGADAS_EMT,
}


class _Servidor(socketserver.ThreadingMixIn, socketserver.TCPServer):
    """
    Con hilos y una cola de conexiones amplia. El TCPServer de serie atiende
    de una en una con una cola de 5, y Chrome abre más a la vez al cargar la
    página: las que no cabían se perdían y a veces textos.js y app.js no
    llegaban a ejecutarse. Era la causa de los «el guion no llamó a
    responder()» sueltos (medido el 2026-12-08: 7 de 36 cargas fallaban
    antes, ver CLAUDE.md).
    """

    daemon_threads = True
    request_queue_size = 64


class _Manejador(http.server.SimpleHTTPRequestHandler):
    """Sirve los archivos de la copia y, bajo RUTA_API, el backend de mentira."""

    def do_GET(self):
        ruta = self.path.split("?")[0]

        if ruta.startswith(RUTA_API):
            self._responder_api(ruta[len(RUTA_API) :])
            return

        super().do_GET()

    def _responder_api(self, ruta):
        # /ruta depende de la consulta (completa=true), que RESPUESTAS no ve.
        if ruta == "/ruta" or ruta in RESPUESTAS:
            respuesta = _ruta(self.path) if ruta == "/ruta" else RESPUESTAS[ruta]
            # Una función cuando el dato depende de la hora a la que se pide.
            if callable(respuesta):
                respuesta = respuesta()
            cuerpo = json.dumps(respuesta).encode("utf-8")
            self.send_response(200)
        else:
            # Igual que el backend real ante algo que no conoce. Importa que
            # sea un código de error y no un 200 vacío: pedirJson() distingue
            # por el código, y hay un test que depende de ello.
            cuerpo = json.dumps({"error": "no_encontrado"}).encode("utf-8")
            self.send_response(404)

        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *_args):
        """Sin ruido: si no, cada test escupe una línea por archivo servido."""


@pytest.fixture(scope="session", autouse=True)
def exigir_chrome():
    """Sin navegador no hay nada que probar aquí, pero tampoco nada que romper."""
    if not os.path.exists(CHROME):
        pytest.skip(
            f"No se encontró Chrome en {CHROME}. "
            f"Indica su ruta con CHROME_PARA_TESTS para ejecutar estos tests.",
            allow_module_level=True,
        )


@pytest.fixture(scope="session")
def sitio(tmp_path_factory):
    """
    Levanta la copia del frontend servida por HTTP y devuelve su URL base.

    De sesión y no por test: copiar los archivos y arrancar el servidor cuesta
    lo mismo para uno que para todos, y ningún test escribe en el directorio
    (cada uno genera su propia página, ver `render`).
    """
    directorio = tmp_path_factory.mktemp("frontend")

    shutil.copytree(DIRECTORIO_FRONTEND, directorio, dirs_exist_ok=True)
    shutil.copy(LEAFLET_FALSO, directorio / "leaflet_falso.js")

    _apuntar_al_backend_de_mentira(directorio / "app.js")
    _sustituir_leaflet(directorio / "index.html")

    manejador = lambda *args: _Manejador(*args, directory=str(directorio))
    servidor = _Servidor(("127.0.0.1", 0), manejador)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()

    puerto = servidor.server_address[1]

    yield {"url": f"http://127.0.0.1:{puerto}", "directorio": directorio}

    servidor.shutdown()
    servidor.server_close()


def _apuntar_al_backend_de_mentira(ruta_app_js):
    codigo = ruta_app_js.read_text(encoding="utf-8")

    # app.js decide su backend por el puerto (5500 es desarrollo local). Aquí
    # el puerto lo asigna el sistema operativo, así que se sustituye la
    # constante entera en vez de intentar acertar con el puerto.
    nuevo, sustituciones = re.subn(
        r'const URL_BACKEND = .*?;',
        f'const URL_BACKEND = "{RUTA_API}";',
        codigo,
        count=1,
    )

    assert sustituciones == 1, "No se encontró URL_BACKEND en app.js"

    ruta_app_js.write_text(nuevo, encoding="utf-8")


def _sustituir_leaflet(ruta_index):
    """
    Cambia Leaflet por el doble.

    Desde que Leaflet se autoaloja, esto ya no es por la red —el archivo está
    en el propio directorio copiado— sino por lo mismo de siempre: aquí no se
    prueba Leaflet, que es código de otros, sino el buscador, los paneles y el
    cambio de vistas. El doble hace que el mapa no reviente al crearse y ya.
    """
    html = ruta_index.read_text(encoding="utf-8")

    html = html.replace(
        '<script src="assets/leaflet/leaflet.js"></script>',
        '<script src="leaflet_falso.js"></script>',
    )

    # Los tests leen los textos en español. El Chrome de los tests tiene el
    # navegador en inglés, y la app elegiría inglés sola (textos.js), así que
    # se fija el idioma antes de que cargue. Un test que quiera probar el
    # inglés lo cambia él mismo, sin recargar: por eso aquí van todos los
    # idiomas, y no solo el activo como en la página de verdad. Esa carga la
    # prueba test_carga_de_idioma.py.
    idiomas = sorted((ruta_index.parent / "textos").glob("*.js"), key=lambda r: len(r.stem))
    html = html.replace(
        '<script src="textos.js"></script>',
        '<script>localStorage.setItem("moom:idioma", "es");</script>\n'
        '  <script src="textos.js"></script>\n'
        + "\n".join(f'  <script src="textos/{r.name}"></script>' for r in idiomas),
    )
    assert 'moom:idioma' in html, "No se fijó el idioma de los tests en index.html"

    # Su hoja de estilos tampoco hace falta y solo mete ruido en las medidas.
    html = html.replace('<link rel="stylesheet" href="assets/leaflet/leaflet.css" />', "")

    assert "leaflet_falso.js" in html, "No se sustituyó Leaflet en index.html"
    assert "leaflet/leaflet.js" not in html, "Queda el Leaflet de verdad en index.html"

    ruta_index.write_text(html, encoding="utf-8")


# --- Ejecutar un guion en la página -------------------------------------------

# Ayudas que se le dan a cada guion de prueba. Van aquí y no en cada test para
# que los tests digan QUÉ comprueban y no cómo esperar.
AYUDAS = """
<script>
  // Espera a que una condición se cumpla, hasta un límite. Hace falta porque
  // app.js arranca de forma asíncrona: pide las paradas y las líneas al
  // servidor, y hasta que no llegan no hay nada en pantalla que mirar.
  async function esperarA(condicion, limite = 8000) {
    const hasta = Date.now() + limite;
    while (Date.now() < hasta) {
      if (condicion()) return true;
      await new Promise((listo) => setTimeout(listo, 50));
    }
    return false;
  }

  // Los resultados del buscador incluyen encabezados de grupo ("Cerca de ti",
  // "Líneas"), que no son pulsables. Esta es la lista de los que sí.
  function resultados() {
    return [...document.querySelectorAll("#lista-resultados li:not(.grupo-resultados)")];
  }

  // Lo pulsable de un resultado es un <button class="resultado-principal">
  // dentro del <li>, no el <li>. Pulsar el <li> no hace nada, igual que para
  // una persona: el cambio se hizo para que el teclado pueda alcanzarlo.
  function pulsarResultado(n = 0) {
    resultados()[n].querySelector(".resultado-principal").click();
  }

  function escribirEnBuscador(texto) {
    const campo = document.getElementById("input-buscar");
    campo.value = texto;
    campo.dispatchEvent(new Event("input", { bubbles: true }));
  }

  // El resultado del guion se deja aquí, en JSON, y el test lo lee del DOM.
  // Es mucho más robusto que hacer que Python interprete el HTML entero.
  function responder(valor) {
    const caja = document.createElement("div");
    caja.id = "resultado-prueba";
    caja.textContent = JSON.stringify(valor);
    document.body.appendChild(caja);
  }

  function vistaVisible() {
    for (const id of ["vista-busqueda", "vista-linea", "vista-llegadas", "vista-incidencias", "vista-informacion", "vista-ruta-metro", "vista-ajustes"]) {
      const vista = document.getElementById(id);
      if (vista && getComputedStyle(vista).display !== "none") return id;
    }
    return null;
  }
</script>
"""

_RESULTADO = re.compile(
    r'<div id="resultado-prueba">(.*?)</div>', re.DOTALL
)


@pytest.fixture(scope="session")
def render(sitio):
    """
    Devuelve una función render(guion) -> lo que el guion pase a responder().

    El guion es JavaScript que se ejecuta en la página ya cargada. Debe acabar
    llamando a responder(...) con lo que el test quiera comprobar.
    """
    contador = {"n": 0}

    # ventana=(ancho, alto) fija el tamaño en vez de dejar el de cada Chrome:
    # en macOS sale a 756×469 (modo móvil) y en el Linux de CI a 800×600, que
    # ya es escritorio. Lo que dependa del modo móvil tiene que pedirlo.
    def _render(guion, presupuesto_ms=PRESUPUESTO_MS, ventana=None):
        contador["n"] += 1
        nombre = f"prueba-{contador['n']}.html"

        html = (sitio["directorio"] / "index.html").read_text(encoding="utf-8")
        pagina = html.replace(
            "</body>",
            AYUDAS + f"<script>(async () => {{ {guion} }})();</script></body>",
        )
        (sitio["directorio"] / nombre).write_text(pagina, encoding="utf-8")

        salida = subprocess.run(
            [
                CHROME,
                "--headless",
                "--disable-gpu",
                # Las dos siguientes son para que esto funcione también en un
                # servidor de integración continua, no en local: sin sandbox
                # porque allí se ejecuta como root, y sin /dev/shm porque en
                # un contenedor suele ser diminuto y Chrome se cae al llenarlo.
                "--no-sandbox",
                "--disable-dev-shm-usage",
                f"--virtual-time-budget={presupuesto_ms}",
                *([f"--window-size={ventana[0]},{ventana[1]}"] if ventana else []),
                "--dump-dom",
                f"{sitio['url']}/{nombre}",
            ],
            capture_output=True,
            text=True,
            timeout=90,
        )

        encontrado = _RESULTADO.search(salida.stdout)

        if not encontrado:
            raise AssertionError(
                "El guion no llamó a responder(). Puede que app.js lanzara un "
                "error antes de llegar.\n\n"
                f"--- DOM devuelto (primeros 2000 caracteres) ---\n"
                f"{salida.stdout[:2000]}"
            )

        return json.loads(_desescapar(encontrado.group(1)))

    return _render


def _desescapar(texto):
    """El DOM volcado trae las entidades HTML escapadas."""
    return (
        texto.replace("&quot;", '"')
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
    )

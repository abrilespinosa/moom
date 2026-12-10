"""
main.py

La aplicación FastAPI: CORS, el manejo de los fallos de las APIs externas y
el montaje de los endpoints, que viven por temas en backend/endpoints/ (se
separaron de este archivo el 2026-12-09, cuando pasaba de 1.700 líneas). Lo
que comparten —los datos cargados al arrancar y los nombres— está en
backend/comun.py.

Cómo arrancarlo (desde la raíz del proyecto, en terminal):
    uvicorn backend.main:app --reload

Luego puedes visitar en el navegador, por ejemplo:
    http://127.0.0.1:8000/parada/72
"""

import os
from urllib.parse import urlsplit

import requests
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.endpoints import bicimad, bus, cercanias, direcciones, metro, paradas, ruta

# Esta variable "app" es el corazón de FastAPI: representa nuestro servidor.
# Uvicorn (el programa que lo ejecuta) busca específicamente una variable
# llamada "app" en este archivo.
# Swagger y ReDoc cargan JavaScript de jsDelivr, sin integridad, y se
# ejecutaría en el origen de Moom con acceso a su localStorage. Fuera en
# producción (Vercel define VERCEL=1 al ejecutar); en local siguen en /docs.
# openapi.json se queda: es solo JSON.
EN_VERCEL = bool(os.environ.get("VERCEL"))
app = FastAPI(
    title="Moom API",
    docs_url=None if EN_VERCEL else "/docs",
    redoc_url=None if EN_VERCEL else "/redoc",
)

# CORS solo para desarrollo. En el despliegue el frontend y la API comparten
# dominio (la API cuelga de /api, ver vercel.json), así que el navegador ni
# llega a hacer la comprobación: producción no necesita ninguna de estas
# reglas. Quedan acotadas a los dos orígenes locales con los que se trabaja
# —el servidor estático del frontend y uvicorn— en vez del "*" de antes,
# que dejaba a cualquier página leer esta API desde el navegador.
#
# Solo GET: no hay un solo endpoint que escriba nada.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(paradas.router)
app.include_router(bus.router)
app.include_router(metro.router)
app.include_router(ruta.router)
app.include_router(cercanias.router)
app.include_router(bicimad.router)
app.include_router(direcciones.router)


@app.exception_handler(requests.RequestException)
def fallo_de_api_externa(peticion: Request, excepcion: requests.RequestException):
    """
    Convierte cualquier fallo de red contra EMT o el CRTM en un 503 con
    mensaje, en vez del 500 pelado que salía antes.

    Un único manejador para todos los endpoints porque el fallo es siempre
    el mismo: ninguna de estas rutas hace nada más que hablar con una API
    externa. requests.RequestException es la clase madre de todo lo que
    pueden lanzar los dos clientes — el Timeout que ahora sí puede saltar,
    la conexión rechazada, y el HTTPError de raise_for_status cuando la API
    responde con un 4xx o 5xx propio.

    503 y no 500 porque describe lo que de verdad pasa: no está roto
    nuestro código, está caída (o lenta) una API de la que dependemos.
    El frontend lo distingue por el código, sin leer el cuerpo.

    Las excepciones que ocurren dentro de en_paralelo() llegan igual aquí:
    .result() las vuelve a lanzar en el hilo del endpoint.
    """
    # flush=True porque cuando la salida no es una terminal (un servidor
    # desplegado, o uvicorn redirigido a un fichero) Python la almacena en
    # un búfer: sin esto, el aviso se pierde justo en el caso en el que
    # hace falta, que es depurar un fallo en producción. Comprobado.
    #
    # Sin el texto de la excepción: el de requests lleva la URL entera, y la
    # de /direcciones es lo que alguien escribió («calle mayor 5»), que
    # acabaría en los registros de Vercel. Basta el host y el código.
    respuesta = getattr(excepcion, "response", None)
    pedida = getattr(excepcion, "request", None)
    host = urlsplit(pedida.url).hostname if pedida is not None and pedida.url else "-"
    estado = respuesta.status_code if respuesta is not None else "-"
    print(
        f"[api externa] {peticion.url.path}: {type(excepcion).__name__} {estado} de {host}",
        flush=True,
    )

    return JSONResponse(
        status_code=503,
        content={
            "error": "api_externa_no_disponible",
            "mensaje": (
                "El servicio de datos en tiempo real no responde ahora mismo. "
                "Inténtalo de nuevo en unos segundos."
            ),
        },
    )


@app.get("/")
def inicio():
    """
    Ruta raíz, solo para confirmar que el servidor está vivo.
    Visitar http://127.0.0.1:8000/ debería mostrar este mensaje.
    """
    return {"mensaje": "Moom API funcionando. Prueba /parada/{numero_de_parada}"}

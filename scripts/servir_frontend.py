"""
Sirve frontend/ en http://127.0.0.1:5500 para desarrollo local.

Es `python3 -m http.server` con la cola de conexiones en 64 en vez de 5.
Desde que app.js se partió en archivos por tema, la página pide 17 scripts a
la vez, y con cola 5 el servidor de serie dejaba caer algunos: la mitad de
las cargas salían con un «… is not defined» que parecía un fallo del código
(medido con 12 cargas: 9 con errores; con 64, 0 de 16). Es el mismo arreglo
que ya lleva el servidor de los tests de navegador (tests/frontend/conftest.py).

Uso, desde la raíz: python -m scripts.servir_frontend
"""

import functools
import http.server
import os

PUERTO = 5500  # app.js reconoce el desarrollo local por este puerto
FRONTEND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")


class Servidor(http.server.ThreadingHTTPServer):
    request_queue_size = 64


if __name__ == "__main__":
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=FRONTEND)
    with Servidor(("127.0.0.1", PUERTO), manejador) as servidor:
        print(f"Frontend en http://127.0.0.1:{PUERTO}", flush=True)
        servidor.serve_forever()

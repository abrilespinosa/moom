"""
cartociudad_client.py

CartoCiudad (Instituto Geográfico Nacional): geocodificador público de
direcciones de toda España, sin clave. Solo se usa para lo que no trae la
lista de lugares de OpenStreetMap (frontend/datos/lugares.json): los NÚMEROS
DE PORTAL. Decisión de Abril, 2026-12-09.

Lo comprobado el 2026-12-09 contra /candidates:
- Los portales son exactos (Calle Alcalá 120 → 40.42624, -3.67217).
- No hay filtro por provincia que funcione (province_filter, autcom_filter y
  prov_filter se ignoran): busca en toda España y hay que filtrar aquí.
- Es quisquilloso con el tipo de vía: «gran via 28, madrid» no da ningún
  portal y «calle gran via 28, madrid» sí. Por eso se prueban variantes.
- Los lugares no los encuentra bien («museo del prado» da una calle de
  Almería): para eso está la lista de OpenStreetMap.
- Límites de uso: SIN COMPROBAR. No se encontró documentación.
- Licencia compatible con CC BY 4.0 (política de datos del CNIG); la
  atribución está en las páginas de privacidad.
"""

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from backend.http_acotado import json_acotado

URL_CANDIDATOS = "https://www.cartociudad.es/geocoder/api/geocoder/candidates"

_sesion = requests.Session()
# Como el CRTM: se reintenta la conexión, que falla al instante, pero no la
# lectura; quien escribe sigue escribiendo y la siguiente tecla lo repide.
_sesion.mount("https://", HTTPAdapter(max_retries=Retry(total=2, connect=2, read=0)))

# (conectar, leer). Respondió en 0,24–0,34 s en las pruebas del 2026-12-09.
TIMEOUT_SEGUNDOS = (5, 8)


def buscar_candidatos(texto, limite=15):
    """El JSON crudo de /candidates: una lista de candidatos de toda España."""
    respuesta = _sesion.get(
        URL_CANDIDATOS, params={"q": texto, "limit": limite}, timeout=TIMEOUT_SEGUNDOS,
        stream=True,
    )
    respuesta.raise_for_status()
    return json_acotado(respuesta, sum(TIMEOUT_SEGUNDOS))


if __name__ == "__main__":
    for candidato in buscar_candidatos("calle gran via 28, madrid")[:3]:
        print(candidato["type"], candidato["address"], candidato["lat"], candidato["lng"])

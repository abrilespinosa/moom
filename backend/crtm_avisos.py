"""
crtm_avisos.py

Los avisos de Metro, Metro Ligero e interurbanos, de la página «Información
actualizada» del CRTM. HTML y no JSON porque el JSON no los trae: su API tiene
GetIncidentsAffectations.php, pero el 2026-12-23 devolvía vacío para Metro
mientras la página anunciaba la L10 cortada entre Cuzco y Nuevos Ministerios.

La página ya se piensa para leerse entera (un listado con enlaces) y su
robots.txt no la excluye. Da el título, la fecha de inicio y el enlace al
detalle; no da cuándo acaba, y por eso no se afirma.
"""

import datetime
import html
import re
import time
from urllib.parse import urljoin

import requests

from backend.http_acotado import leer_acotado

URL = "https://www.crtm.es/comunicacion/actualidad-del-servicio/avisos/informacion-actualizada"
TIMEOUT_SEGUNDOS = (5, 10)

# Son obras y desvíos de semanas, no de minutos: cinco minutos bastan.
SEGUNDOS_VALIDEZ = 300

# Las secciones que interesan, por su encabezado. Cercanías y la EMT también
# salen, pero de ellas ya hay una fuente mejor.
SECCIONES = {
    "Metro Ligero/Tranvía": "METRO",
    "Metro": "METRO",
    "Autobuses Interurbanos": "CRTM",
}

_SECCION = re.compile(r"<h3>([^<]*): Estado en tiempo real</h3>(.*?)(?=<h3>|<style|$)", re.S)
_AVISO = re.compile(r'<p class="avisoInfo" id="([^"]*)">.*?<a [^>]*href="([^"]*)"[^>]*>(.*?)</a>', re.S)
# «L10», «L-7B», «ML1». Los interurbanos no ponen sus números en el título.
_LINEA = re.compile(r"\b(?:L[- ]?(\d{1,2}[AB]?)|(ML[- ]?\d))\b")

_cache = None  # (instante, avisos)


def leer_avisos(pagina, hoy):
    """[{titulo, red, lineas, estado, masInfo}] del HTML. Pura, para probarla."""
    # Dentro de comentarios hay restos de avisos viejos.
    pagina = re.sub(r"<!--.*?-->", "", pagina, flags=re.S)
    secciones = {html.unescape(n).strip(): cuerpo for n, cuerpo in _SECCION.findall(pagina)}
    if not SECCIONES.keys() & secciones.keys():
        # Ni una sección conocida es que han cambiado la página, y eso no es
        # lo mismo que «no hay avisos».
        raise ValueError("la página de avisos del CRTM ha cambiado de forma")
    avisos = []
    for seccion, red in SECCIONES.items():
        for id_, enlace, titulo in _AVISO.findall(secciones.get(seccion, "")):
            titulo = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", titulo)).split())
            url = urljoin(URL, html.unescape(enlace))
            fecha = re.match(r"(\d\d)_(\d\d)_(\d{4})", id_)
            try:
                empieza = datetime.date(*(int(n) for n in reversed(fecha.groups()))) if fecha else None
            except ValueError:
                empieza = None
            avisos.append({
                "titulo": titulo,
                "red": red,
                "lineas": [(a or b.replace("-", "").replace(" ", "")) for a, b in _LINEA.findall(titulo)] if red == "METRO" else [],
                "estado": "programada" if empieza and empieza > hoy else "en_curso",
                # Va a un href: solo a su propia web (un «javascript:» sería
                # código ejecutándose en Moom).
                "masInfo": url if url.startswith("https://www.crtm.es/") else None,
            })
    return avisos


def obtener_avisos():
    global _cache
    if _cache is None or time.time() - _cache[0] > SEGUNDOS_VALIDEZ:
        respuesta = requests.get(URL, timeout=TIMEOUT_SEGUNDOS, stream=True)
        respuesta.raise_for_status()
        pagina = leer_acotado(respuesta, sum(TIMEOUT_SEGUNDOS)).decode("utf-8", "replace")
        try:
            avisos = leer_avisos(pagina, datetime.date.today())
        except ValueError as error:
            # RequestException para que main.py responda 503, como en
            # cualquier otro fallo del proveedor.
            raise requests.RequestException(str(error)) from error
        _cache = (time.time(), avisos)
    return _cache[1]


if __name__ == "__main__":
    for aviso in obtener_avisos():
        print(aviso)

"""
Comprueba que producción contesta bien, fuente por fuente.

    python -m scripts.vigilar_produccion

Lo lanza cada media hora .github/workflows/vigilancia.yml. Si algo falla sale con
código 1, la tarea queda en rojo y GitHub manda un correo a la autora. Antes
la única forma de enterarse de una caída era abrir la página.

Mira la FORMA de cada respuesta y no cuántas llegadas trae: de madrugada una
estación sin trenes es lo normal. Y mira desde fuera, como un navegador: una
credencial de la EMT caducada solo existe en Vercel y ningún test la ve.
"""

import datetime
import sys
import time

import requests

BASE = "https://moom-abril-espinosa.vercel.app"
HORARIO = "https://raw.githubusercontent.com/abrilespinosa/moom/datos/cercanias/horario.json"

# Los proveedores tienen fallos sueltos (al CRTM se le han medido lecturas
# caducadas): solo cuenta lo que falla las tres veces seguidas.
#
# Tres minutos entre uno y otro, y no 20 s: el 30-12-2026 www.crtm.es rechazó
# conexiones y dio HTTP 500 durante al menos 75 s, los tres intentos cayeron
# dentro y llegó un correo por algo que en la siguiente pasada ya iba bien.
INTENTOS = 3
ESPERA_ENTRE_INTENTOS = 180

# El horario se rehace cada madrugada y cubre hoy y los dos días siguientes.
# Con 36 h ya se ha saltado una noche y queda más de un día para arreglarlo.
HORAS_MAXIMAS_DEL_HORARIO = 36


def _horario_reciente(datos, ahora=None):
    ahora = ahora or datetime.datetime.now(datetime.timezone.utc)
    antiguedad = ahora - datetime.datetime.fromisoformat(datos["generado"])
    return antiguedad < datetime.timedelta(hours=HORAS_MAXIMAS_DEL_HORARIO)


# (qué es, dirección, qué tiene que cumplir el JSON). Pocas a propósito: una
# por proveedor. Cada una gasta su cuota, también la de la EMT.
COMPROBACIONES = [
    ("Callejero", f"{BASE}/api/paradas", lambda d: len(d) > 13_000),
    ("EMT", f"{BASE}/api/parada/72", lambda d: "Arrive" in d["data"][0]),
    ("CRTM (Metro)", f"{BASE}/api/metro/parada/est_4_323", lambda d: "llegadas" in d and bool(d["codLines"])),
    ("CRTM (interurbano)", f"{BASE}/api/parada/par_8_09568", lambda d: "llegadas" in d),
    ("Renfe", f"{BASE}/api/cercanias/estacion/cer_18000", lambda d: d["horarioDisponible"] is True),
    ("Horario de Cercanías", HORARIO, _horario_reciente),
    ("BiciMAD", f"{BASE}/api/bicimad", lambda d: len(d["estaciones"]) > 300),
]


def comprobar(url, cumple, pedir=requests.get):
    """None si va bien; si no, qué ha pasado, en una línea."""
    try:
        respuesta = pedir(url, timeout=(5, 30))
        if respuesta.status_code != 200:
            return f"HTTP {respuesta.status_code}"
        return None if cumple(respuesta.json()) else "la respuesta no trae lo esperado"
    except requests.RequestException as error:
        return type(error).__name__
    except (KeyError, IndexError, TypeError, ValueError) as error:
        return f"respuesta con otra forma ({type(error).__name__})"


def main():
    pendientes = COMPROBACIONES
    for intento in range(INTENTOS):
        if intento:
            time.sleep(ESPERA_ENTRE_INTENTOS)
        fallos = [(c, comprobar(c[1], c[2])) for c in pendientes]
        fallos = [(c, motivo) for c, motivo in fallos if motivo]
        if not fallos:
            print("Todo responde bien.")
            return 0
        pendientes = [c for c, _ in fallos]
    for (nombre, url, _), motivo in fallos:
        # ::error:: lo enseña GitHub en el resumen, sin abrir el registro.
        print(f"::error::{nombre}: {motivo} — {url}")
    return 1


if __name__ == "__main__":
    sys.exit(main())

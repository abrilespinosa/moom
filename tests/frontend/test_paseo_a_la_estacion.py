"""
Rutas en Metro desde el buscador: el icono de ruta de una estación abre el
planificador con ella de destino y tu estación más cercana de origen, y el
primer paso es el paseo hasta ella, calculado en el navegador por las calles.
"""

import pytest

pytestmark = pytest.mark.navegador


# Una celda de mentira, en enteros de 1e-5 grados con diferencias (el formato
# de scripts/precalcular_peatonal.py). Una calle en L de A a C pasando por B,
# ~111 m de subida y ~85 m de lado. Y un tramo suelto que NO toca la L y
# cruzaría en diagonal: si el cálculo lo usara, saldría más corto de lo real.
CELDA = """{
  v: [
    [4041000, -370000, 100, 0, 0, 100],
    [4041050, -369990, 60, 60],
  ]
}"""


def test_el_paseo_sigue_las_calles_y_no_la_linea_recta(render):
    resultado = render(f"""
        cargarCeldaPeatonal = (clave) =>
          Promise.resolve(clave === "4041_-370" ? {CELDA} : {{ v: [] }});

        const desde = {{ lat: 40.41000, lon: -3.70000 }};
        const hasta = {{ lat: 40.41100, lon: -3.69900 }};
        const camino = await caminoAndando(desde, hasta);

        const lejos = await caminoAndando(desde, {{ lat: 40.60, lon: -3.40 }});

        responder({{ camino, lejosAproximado: lejos.aproximado }});
    """)

    camino = resultado["camino"]
    assert camino["aproximado"] is False
    # La L: 111 m + 85 m. En línea recta serían 140 m.
    assert 190 < camino["metros"] < 200
    assert [40.411, -3.7] in camino["puntos"], "pasa por la esquina de la L"
    # Demasiado lejos (más de 30 celdas): estimación, y dice que lo es.
    assert resultado["lejosAproximado"] is True


def test_el_icono_de_ruta_abre_el_planificador_desde_tu_estacion(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);

        // A unos 200 m de Alsacia, que es la estación más cercana.
        ubicacionUsuario = { lat: 40.41990, lon: -3.62351 };
        escribirEnBuscador("Chueca");
        await esperarA(() => document.querySelector("#lista-resultados .boton-ruta"));
        const enBus = (() => {
          escribirEnBuscador("Cibeles");
          return document.querySelectorAll("#lista-resultados .boton-ruta").length;
        })();

        escribirEnBuscador("Chueca");
        await esperarA(() => document.querySelector("#lista-resultados .boton-ruta"));
        document.querySelector("#lista-resultados .boton-ruta").click();

        await esperarA(() => document.querySelector(".ruta-andando"));

        const etiqueta = document.getElementById("ruta-origen-auto");
        responder({
          enBus,
          origen: document.getElementById("ruta-origen").value,
          destino: document.getElementById("ruta-destino").value,
          etiquetaVisible: etiqueta.getBoundingClientRect().width > 0,
          primerPaso: document.querySelector(".ruta-pasos > li").textContent,
          total: Number(document.querySelector(".ruta-minutos").textContent),
          puntoDelMapa: capasRutaMetro.some((c) => c._opciones?.dashArray),
        });
    """)

    assert resultado["enBus"] == 0, "las paradas de bus no llevan el icono de ruta"
    assert resultado["origen"] == "Alsacia"
    assert resultado["destino"] == "Chueca"
    assert resultado["etiquetaVisible"]
    assert resultado["primerPaso"].startswith("Andando hasta Alsacia")
    # La ruta de mentira dura 1380 s (23 min) en Metro; el total suma el paseo.
    assert resultado["total"] > 23
    assert resultado["puntoDelMapa"], "el paseo se dibuja en punteado"


def test_pasada_la_hora_el_paseo_va_en_horas_y_minutos(render):
    """«452 min» no se lee de un vistazo. Lo usan la distancia de «Cerca de
    ti», «Tú tardas» y el paseo del planificador."""
    resultado = render("""
        responder([1, 59, 60, 72, 452].map(duracionLegible));
    """)

    assert resultado == ["1 min", "59 min", "1 h", "1 h 12 min", "7 h 32 min"]

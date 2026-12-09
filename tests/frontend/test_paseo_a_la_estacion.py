"""
Cómo llegar desde el buscador: el icono de ruta de una estación abre el
planificador con ella de destino y tu ubicación de origen. A /ruta van las
estaciones de alrededor con el paseo a cada una, calculado en el navegador
por las calles, y el primer paso de la ruta es ese paseo.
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
        const pedida = performance.getEntriesByType("resource").map((e) => e.name).find((u) => u.includes("/ruta?"));

        responder({
          enBus,
          origen: document.getElementById("ruta-origen").value,
          destino: document.getElementById("ruta-destino").value,
          primerPaso: document.querySelector(".ruta-pasos > li").textContent,
          salidas: new URL(pedida).searchParams.get("origen"),
          puntoDelMapa: capasRutaMetro.some((c) => c._opciones?.dashArray),
        });
    """)

    assert resultado["enBus"] == 0, "las paradas de bus no llevan el icono de ruta"
    assert resultado["origen"] == "Tu ubicación"
    assert resultado["destino"] == "Chueca"
    assert "Tu ubicación" in resultado["primerPaso"]
    assert "Andando hasta Alsacia" in resultado["primerPaso"]
    # Las estaciones de alrededor van al backend con su paseo: los trenes
    # salen de cuando llegas, no de ahora. A Alsacia, ~200 m, unos 3 minutos.
    # (Con las paradas de mentira solo Alsacia queda cerca; que vayan varias
    # lo vigila test_llegar_a_un_lugar_buscado_en_la_lista.)
    salidas = dict(s.split(":") for s in resultado["salidas"].split(","))
    assert 60 < int(salidas["est_4_323"]) <= 600
    # Al minuto: varios paseos exactos juntos dirían dónde estás.
    assert int(salidas["est_4_323"]) % 60 == 0
    assert resultado["puntoDelMapa"], "el paseo se dibuja en punteado"


def test_pasada_la_hora_el_paseo_va_en_horas_y_minutos(render):
    """«452 min» no se lee de un vistazo. Lo usan la distancia de «Cerca de
    ti», «Tú tardas» y el paseo del planificador."""
    resultado = render("""
        responder([1, 59, 60, 72, 452].map(duracionLegible));
    """)

    assert resultado == ["1 min", "59 min", "1 h", "1 h 12 min", "7 h 32 min"]


def test_el_paseo_va_a_la_boca_abierta_mas_cercana(render):
    """
    La boca cercana cierra a las 21:40 (como Princesa pares en Moncloa): a las
    21:00 se va a ella y a las 22:00 a la otra. Un cierre pasada la medianoche
    (24:30) sigue abierto a las 0:10. Sin datos de accesos, al centro.
    """
    resultado = render("""
        const parada = { id: "est_prueba", lat: 40.4100, lon: -3.7000 };
        const punto = { lat: 40.4110, lon: -3.7000 };
        const h = (horas, minutos = 0) => horas * 3600 + minutos * 60;
        const accesos = { est_prueba: [
          [40.4108, -3.7000, "Cerca", h(6), h(21, 40)],
          [40.4092, -3.7000, "Lejos", null, null],
        ] };
        const noche = { est_prueba: [[40.4108, -3.7000, "Hasta la 0:30", h(6), h(24, 30)]] };
        responder({
          alas21: entradaMasCercana(punto, parada, accesos, h(21)).nombre,
          alas22: entradaMasCercana(punto, parada, accesos, h(22)).nombre,
          madrugada: accesoAbierto(noche.est_prueba[0], h(0, 10)),
          cerradoA5: accesoAbierto(noche.est_prueba[0], h(5)),
          sinDatos: entradaMasCercana(punto, parada, {}, h(12)) === parada,
          cargados: Object.keys(await cargarAccesos()).length,
        });
    """)
    assert resultado["alas21"] == "Cerca"
    assert resultado["alas22"] == "Lejos"
    assert resultado["madrugada"] is True
    assert resultado["cerradoA5"] is False
    assert resultado["sinDatos"] is True
    assert resultado["cargados"] > 200, "accesos_metro.json se sirve y se lee"


def test_tambien_se_anda_hasta_las_paradas_de_autobus(render):
    """Desde un sitio, a /ruta van también las paradas de autobús más cercanas (opción B)."""
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        cargarCeldaPeatonal = () => Promise.resolve({ v: [] });
        const cerca = await estacionesConPaseo({ tipo: "lugar", lat: 40.4195, lon: -3.6935 });
        responder({ ids: cerca.map((c) => c.parada.id), fuentes: cerca.map((c) => c.parada.fuente) });
    """)
    assert "72" in resultado["ids"], "la 72 de la EMT (Cibeles) está a unos 30 m"
    assert sum(f in ("EMT", "CRTM") for f in resultado["fuentes"]) <= 4

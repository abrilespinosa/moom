"""Los avisos de la EMT en el planificador: paradas suprimidas y líneas con desvío."""

import pytest

pytestmark = pytest.mark.navegador

# Textos reales de la EMT (diciembre de 2026).
AVISOS = """
        await esperarA(() => TODAS_LAS_LINEAS.length > 0);
        TODAS_LAS_LINEAS.push({ id: "EMT-037", numero: "37", fuente: "EMT", nombre: "x" });
        const aviso = (titulo, descripcion, desde = "4/12/2026 9:00:00", hasta = "04/12/2026 15:30:00") =>
          ({ titulo, descripcion, desde, hasta, estado: "terminada", masInfo: "http://feeds.emtmadrid.es:8082/x.pdf" });
        const SUPRESION = "El 4 de diciembre, la línea 37 suprime provisionalmente la parada 1381, ubicada en Bravo Murillo 87.";
"""


def test_solo_se_quita_la_parada_suprimida_y_solo_en_sus_horas(render):
    resultado = render(AVISOS + """
        const a = (descripcion, momento = "2026-12-04 12:00", ...fechas) => {
          avisosEmt = [aviso("Supresión de Parada", descripcion, ...fechas)];
          return paradasSuprimidasA(momento);
        };
        responder({
          vigente: a(SUPRESION),
          antes: a(SUPRESION, "2026-12-04 08:59"),
          despues: a(SUPRESION, "2026-12-04 15:31"),
          sinFechas: a(SUPRESION, "2026-12-04 12:00", "", ""),
          traslado: a("La línea 37 traslada provisionalmente la parada 2547, ubicada en calle de la Oca 28."),
          desvio: a("La línea 37 tendrá retenciones y modificaciones en sus itinerarios en Alcalá."),
          dos: a("La línea 37 suprime la parada 1381 y la línea 27 suprime la parada 54."),
        });
    """)

    assert resultado["vigente"] == ["EMT-037:1381"]
    assert all(resultado[caso] == [] for caso in resultado if caso != "vigente"), resultado


def test_el_paso_en_autobus_enlaza_el_aviso_de_su_linea(render):
    resultado = render(AVISOS + """
        avisosEmt = [
          aviso("Supresión de Parada: Bravo Murillo. Afectada línea 37 de EMT.", SUPRESION),
          aviso("Modificación de horarios en Nochebuena. Afectadas todas las líneas de EMT.", "Noche del 24.", "24/12/2026 20:30:00", "25/12/2026 8:45:00"),
        ];
        const a = (texto) => Date.parse(texto) / 1000;
        const titulos = (numero, hora) => avisosDeLineaEmt(numero, a(hora)).map((x) => x.titulo.slice(0, 12));
        const enlace = avisoDeLineaEnRuta(avisosEmt[0]);
        responder({
          suya: titulos("37", "2026-12-04T09:00:00+01:00"),
          otra: titulos("27", "2026-12-04T09:00:00+01:00"),
          nochebuena: titulos("27", "2026-12-24T22:00:00+01:00"),
          texto: enlace.textContent, href: enlace.href,
        });
    """)

    assert resultado == {
        "suya": ["Supresión de"], "otra": [], "nochebuena": ["Modificación"],
        "texto": "EMT: Supresión de Parada: Bravo Murillo", "href": "http://feeds.emtmadrid.es:8082/x.pdf",
    }


def test_la_ruta_manda_la_parada_suprimida(render):
    resultado = render(AVISOS + """
        const original = pedirJson;
        const pedidas = [];
        pedirJson = async (url) => {
          if (url.endsWith("/incidencias")) return { incidencias: [aviso("Supresión", SUPRESION, "1/1/2020 9:00:00", "31/12/2099 9:00:00")] };
          if (url.includes("/ruta?")) pedidas.push(new URL(url, location.href).searchParams.get("sin_parada"));
          return original(url);
        };
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        cargarCortes();
        abrirRutaMetro({
          origen: { tipo: "estacion", parada: PARADAS_POR_ID.get("est_4_323") },
          destino: { tipo: "estacion", parada: PARADAS_POR_ID.get("cer_18001") } });
        await esperarA(() => pedidas.length > 0);
        responder({ primera: pedidas[0] });
    """)

    assert resultado == {"primera": "EMT-037:1381"}

"""
Planos y tarifas: la vista de consulta.

Lo que se comprueba no es que se pinte una lista, sino las tres cosas que la
hacen honesta: que los enlaces salgan a los canales oficiales, que el peso de
cada plano esté a la vista antes de pulsarlo, y que los precios lleven fecha.
"""

import pytest

pytestmark = pytest.mark.navegador

# Los únicos hosts a los que puede apuntar esto. Coincide con lo declarado en
# frontend/privacidad.html; si aparece otro, el test de terceros también salta.
HOSTS_OFICIALES = (
    "www.metromadrid.es", "www.crtm.es", "www.emtmadrid.es",
    "www.renfe.com", "www.comunidad.madrid",
)


def test_el_boton_esta_siempre_y_abre_la_vista(render):
    """
    Al revés que el de avisos, que solo aparece cuando pasa algo: este es
    consulta, y hace falta justo cuando no te sabes la red. Desde el
    2026-12-09 vive en Ajustes, y el engranaje se ve nada más abrir.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        const engranaje = document.getElementById("boton-ajustes");
        const visibleAntes = engranaje.getBoundingClientRect().height > 0;

        engranaje.click();
        await esperarA(() => vistaVisible() === "vista-ajustes");
        document.getElementById("boton-informacion").click();
        await esperarA(() => vistaVisible() === "vista-informacion");
        const titulos = [...document.querySelectorAll(".informacion-titulo")]
                          .map((h) => h.textContent.trim());

        // Volver desde planos devuelve a Ajustes, que es de donde se vino.
        document.getElementById("boton-volver-informacion").click();
        await esperarA(() => vistaVisible() === "vista-ajustes");
        const trasVolver = vistaVisible();
        document.getElementById("boton-volver-ajustes").click();
        await esperarA(() => vistaVisible() === "vista-busqueda");

        responder({ visibleAntes, titulos, trasVolver, alFinal: vistaVisible() });
    """)

    assert resultado["visibleAntes"] is True
    assert resultado["titulos"] == ["Planos", "Accesibilidad"]
    assert resultado["trasVolver"] == "vista-ajustes"
    assert resultado["alFinal"] == "vista-busqueda"


def test_cada_plano_dice_lo_que_pesa_antes_de_abrirlo(render):
    """
    El esquemático son 6,2 MB. En la calle y con datos móviles, saberlo antes
    es la diferencia entre abrirlo y arrepentirse.
    """
    resultado = render("""
        document.getElementById("boton-informacion").click();
        await esperarA(() => vistaVisible() === "vista-informacion");

        responder([...document.querySelectorAll(".ficha-enlace")].map((f) => ({
          titulo: f.querySelector(".ficha-titulo").textContent.trim(),
          peso: f.querySelector(".ficha-peso")
                  ? f.querySelector(".ficha-peso").textContent.trim()
                  : null,
          url: f.querySelector("a").getAttribute("href"),
          destino: f.querySelector("a").getAttribute("target"),
          rel: f.querySelector("a").getAttribute("rel"),
        })));
    """)

    planos = [f for f in resultado if f["url"].endswith(".pdf")]
    assert planos, "sin planos en PDF no se prueba nada"

    for ficha in planos:
        assert ficha["peso"], f"{ficha['titulo']} no dice lo que pesa"
        assert "MB" in ficha["peso"]

    # Y ninguno se sirve desde aquí: son documentos de Metro y del CRTM.
    for ficha in resultado:
        assert ficha["url"].startswith("https://"), ficha["url"]
        assert any(h in ficha["url"] for h in HOSTS_OFICIALES), ficha["url"]
        # target _blank sin noopener le da a la página de destino una
        # referencia a la nuestra por window.opener.
        assert ficha["destino"] == "_blank"
        assert "noopener" in (ficha["rel"] or "")


@pytest.mark.parametrize("ano, metro", [(2026, "1,50 € a 2,00 €"), (2027, "1,50 €")])
def test_los_precios_son_los_del_ano_y_lo_dicen(render, ano, metro):
    """
    Un precio viejo sin fecha es una mentira; con la fecha delante sigue
    informando. Los de 2027 entran solos el 1 de enero, en hora de Madrid.
    """
    resultado = render(f"""
        ahoraEnMadrid = () => ({{ fecha: "{ano}-{'12-31' if ano == 2026 else '01-01'}", segundos: 0 }});
        document.getElementById("boton-tarifas").click();
        await esperarA(() => vistaVisible() === "vista-informacion");

        const texto = (e) => e.textContent.trim().replace(/\\u00a0/g, " ");
        const filas = [...document.querySelectorAll(".tarifa")];
        responder({{
          vigencia: texto(document.querySelector(".informacion-vigencia")),
          precios: [...document.querySelectorAll(".tarifa-precio:not(.gratis)")].map(texto),
          metro: filas.filter((f) => f.textContent.includes("Metro, zona A"))
                      .map((f) => texto(f.querySelector(".tarifa-precio"))),
          zonas: [...document.querySelectorAll(".tarifa-zonas li")].map(texto),
          enlaceBocm: Boolean(document.querySelector('a[href*="bocm-20251231"]')),
          // Nada se sale por el lado, ni en el ancho más estrecho del panel.
          desborda: contenidoInformacion.scrollWidth > contenidoInformacion.clientWidth,
        }});
    """)

    assert str(ano) in resultado["vigencia"]
    assert resultado["metro"] == [metro]
    assert len(resultado["precios"]) > 20 and all("€" in p for p in resultado["precios"])
    assert resultado["zonas"][0] == "A32,70 €" and len(resultado["zonas"]) == 8
    # El boletín de 2026 no es la fuente de los precios de 2027.
    assert resultado["enlaceBocm"] is (ano == 2026)
    assert not resultado["desborda"]


def test_los_precios_con_letra_pequena_la_cuentan(render):
    """
    Cotejado con el CRTM el 2026-12-23. Sin esto, quien va al aeropuerto en
    Metro no contaba con 3 € y los gratuitos parecían valer hasta Toledo.
    """
    filas = render("""
        document.getElementById("boton-tarifas").click();
        await esperarA(() => vistaVisible() === "vista-informacion");
        responder([...document.querySelectorAll(".tarifa")]
          .map((f) => f.textContent.replace(/\\u00a0/g, " ").trim()));
    """)

    def fila(texto):
        return [f for f in filas if texto in f]

    assert any("entre municipios" in f and "3,00 €" in f for f in fila("Autobús interurbano"))
    assert any("dentro de un municipio" in f and "1,50 €" in f for f in fila("Autobús interurbano"))
    assert "3,00 €" in fila("Suplemento de aeropuerto")[0]
    assert "no entra en el abono" in fila("Exprés Aeropuerto")[0]
    assert fila("0–14") == ["0–14A – C2Gratis"] and fila("65+") == ["65+A – C2Gratis"]


def test_planos_y_tarifas_son_dos_pantallas(render):
    """
    Separadas por Abril el 2026-12-23. Cada una con su dirección, y al pasar de
    una a otra no se queda lo de la anterior.
    """
    resultado = render("""
        const ver = async (boton) => {
          document.getElementById("boton-ajustes").click();
          document.getElementById(boton).click();
          await esperarA(() => vistaVisible() === "vista-informacion");
          return {
            titulos: [...document.querySelectorAll(".informacion-titulo")].map((h) => h.textContent),
            direccion: location.hash,
            subtitulo: subtituloHeader.getBoundingClientRect().height > 0,
            tarifas: document.querySelectorAll(".tarifa").length > 0,
          };
        };
        const tarifas = await ver("boton-tarifas");
        const planos = await ver("boton-informacion");

        // Quien recarga o abre un enlace entra por la dirección.
        location.hash = "#/tarifas";
        await esperarA(() => document.querySelector(".tarifa"));
        responder({ tarifas, planos, porEnlace: document.getElementById("titulo-informacion").textContent });
    """)

    assert resultado["tarifas"] == {"titulos": ["Billetes y tarifas"], "direccion": "#/tarifas", "subtitulo": False, "tarifas": True}
    assert resultado["planos"] == {"titulos": ["Planos", "Accesibilidad"], "direccion": "#/planos", "subtitulo": False, "tarifas": False}
    assert resultado["porEnlace"] == "Billetes y tarifas"


def test_volver_regresa_a_donde_se_estaba(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        pulsarResultado();
        await esperarA(() => vistaVisible() === "vista-llegadas");

        document.getElementById("boton-informacion").click();
        await esperarA(() => vistaVisible() === "vista-informacion");

        document.getElementById("boton-volver-informacion").click();
        responder(vistaVisible());
    """)

    assert resultado == "vista-llegadas"

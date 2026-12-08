"""
La aplicación en inglés, francés, italiano, portugués y alemán, para quien no lee español (turistas). Los tests van
en español (conftest fija «moom:idioma»); este lo cambia a mano.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_en_ingles_la_interfaz_cambia_y_los_nombres_propios_no(render):
    resultado = render("""
        // El idioma se lee al cargar textos.js: se cambia la variable y se
        // vuelven a aplicar los textos, como haría la recarga de verdad.
        IDIOMA = "en";
        aplicarTextosFijos();
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        responder({
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          filtro: document.querySelector('[data-filtro="EMT"] .filtro-etiqueta').textContent,
          boton: document.getElementById("idioma-actual").textContent,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((g) => g.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          minutos: formatearEspera(30).valor,
        });
    """)

    assert resultado["lang"] == "en"
    assert resultado["placeholder"] == "Search stop or line..."
    assert resultado["filtro"] == "City bus"
    assert resultado["boton"] == "EN", "la pastilla enseña el idioma ACTUAL"
    assert "Stops" in resultado["grupos"]
    # El nombre de la parada no se traduce: es el que está en la calle.
    assert "Cibeles" in resultado["parada"]
    assert resultado["minutos"] == "Arriving"


def test_en_frances_la_interfaz_cambia_y_los_nombres_propios_no(render):
    resultado = render("""
        IDIOMA = "fr";
        aplicarTextosFijos();
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        responder({
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          boton: document.getElementById("idioma-actual").textContent,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((g) => g.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
        });
    """)

    assert resultado["lang"] == "fr"
    assert resultado["placeholder"] == "Arrêt ou ligne..."
    assert resultado["boton"] == "FR"
    assert "Arrêts" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Ven, Sam"
    assert resultado["precio"] == "1,50 € à 2,00 €"


def test_en_italiano_la_interfaz_cambia_y_los_nombres_propios_no(render):
    resultado = render("""
        localStorage.setItem(CLAVE_IDIOMA, "it");
        IDIOMA = idiomaInicial();
        localStorage.setItem(CLAVE_IDIOMA, "es");
        aplicarTextosFijos();
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        responder({
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          boton: document.getElementById("idioma-actual").textContent,
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((g) => g.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          peso: cifraEnIdioma("PDF · 6,2 MB"),
        });
    """)

    assert resultado["lang"] == "it"
    assert resultado["placeholder"] == "Cerca fermata o linea..."
    assert resultado["boton"] == "IT"
    assert resultado["opcion"] == "it"
    assert "Fermate" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Ven, Sab"
    assert resultado["precio"] == "1,50 € – 2,00 €"
    assert resultado["peso"] == "PDF · 6,2 MB"


def test_en_portugues_la_interfaz_cambia_y_los_nombres_propios_no(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["pt-PT", "pt-BR"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "pt");
        IDIOMA = idiomaInicial();
        localStorage.setItem(CLAVE_IDIOMA, "es");
        aplicarTextosFijos();
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        responder({
          detectados,
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          boton: document.getElementById("idioma-actual").textContent,
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((g) => g.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          peso: cifraEnIdioma("PDF · 6,2 MB"),
        });
    """)

    assert resultado["detectados"] == ["pt", "pt"]
    assert resultado["lang"] == "pt"
    assert resultado["placeholder"] == "Pesquisar paragem ou linha..."
    assert resultado["boton"] == "PT"
    assert resultado["opcion"] == "pt"
    assert "Paragens" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Sex, Sáb"
    assert resultado["precio"] == "1,50 € a 2,00 €"
    assert resultado["peso"] == "PDF · 6,2 MB"


def test_en_aleman_la_interfaz_cambia_y_los_nombres_propios_no(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["de-DE", "de-CH"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "de");
        IDIOMA = idiomaInicial();
        localStorage.setItem(CLAVE_IDIOMA, "es");
        aplicarTextosFijos();
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        responder({
          detectados,
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          boton: document.getElementById("idioma-actual").textContent,
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((g) => g.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          peso: cifraEnIdioma("PDF · 6,2 MB"),
        });
    """)

    assert resultado["detectados"] == ["de", "de"]
    assert resultado["lang"] == "de"
    assert resultado["placeholder"] == "Haltestelle oder Linie suchen..."
    assert resultado["boton"] == "DE"
    assert resultado["opcion"] == "de"
    assert "Haltestellen" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Fr, Sa"
    assert resultado["precio"] == "1,50 € bis 2,00 €"
    assert resultado["peso"] == "PDF · 6,2 MB"


def test_en_espanol_por_defecto_en_los_tests(render):
    resultado = render("""responder({ idioma: IDIOMA, placeholder: document.getElementById("input-buscar").placeholder });""")
    assert resultado == {"idioma": "es", "placeholder": "Buscar parada o línea..."}

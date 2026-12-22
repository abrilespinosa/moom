"""
El navegador de pruebas arranca en español para que el idioma del sistema
no altere la suite. Aquí se comprueban las demás traducciones.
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((g) => g.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          minutos: formatearEspera(30).valor,
        });
    """)

    assert resultado["lang"] == "en"
    assert resultado["placeholder"] == "Search stop or line..."
    assert resultado["filtro"] == "City bus"
    assert resultado["ajustes"] == "Settings", "el engranaje lleva su nombre en el idioma activo"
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((g) => g.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
        });
    """)

    assert resultado["lang"] == "fr"
    assert resultado["placeholder"] == "Arrêt ou ligne..."
    assert resultado["ajustes"] == "Réglages"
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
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
    assert resultado["ajustes"] == "Impostazioni"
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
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
    assert resultado["ajustes"] == "Definições"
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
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
    assert resultado["ajustes"] == "Einstellungen"
    assert resultado["opcion"] == "de"
    assert "Haltestellen" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Fr, Sa"
    assert resultado["precio"] == "1,50 € bis 2,00 €"
    assert resultado["peso"] == "PDF · 6,2 MB"


def test_en_chino_simplificado_la_interfaz_usa_noto_y_conserva_los_nombres(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["zh", "zh-CN", "zh-SG", "zh-Hans-CN", "zh-TW", "zh-Hant-HK"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "zh-Hans");
        IDIOMA = idiomaInicial();
        localStorage.setItem(CLAVE_IDIOMA, "es");
        aplicarTextosFijos();

        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        const fuentes = await document.fonts.load('400 16px "Noto Sans SC"', "即将到站");
        responder({
          detectados,
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          duracion: duracionLegible(67),
          fuente: fuentes.some((fuente) => fuente.status === "loaded"),
          familia: getComputedStyle(document.body).fontFamily,
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """)

    assert resultado["detectados"] == ["zh-Hans", "zh-Hans", "zh-Hans", "zh-Hans", "en", "en"]
    assert resultado["lang"] == resultado["opcion"] == "zh-Hans"
    assert resultado["ajustes"] == "设置"
    assert resultado["placeholder"] == "搜索站点或线路…"
    assert "站点" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "周五、周六"
    assert resultado["precio"] == "1.50 € 至 2.00 €"
    assert resultado["duracion"] == "1 小时 7 分钟"
    assert resultado["fuente"]
    assert resultado["familia"].index("Inter") < resultado["familia"].index("Noto Sans SC")
    assert resultado["privacidad"] == "privacy-zh.html"


def test_en_polaco_se_traducen_la_interfaz_y_los_plurales(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        Object.defineProperty(navigator, "languages", { configurable: true, value: ["pl-PL"] });
        const detectado = idiomaInicial();
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "pl");
        IDIOMA = idiomaInicial();
        localStorage.setItem(CLAVE_IDIOMA, "es");
        aplicarTextosFijos();

        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        responder({
          detectado,
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          paradas: [0, 1, 2, 5, 12, 22].map((n) => t("linea.paradas", { n })),
          bicimad: t("bicimad.disponibles", { bicis: 2, anclajes: 12 }),
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """)

    assert resultado["detectado"] == "pl"
    assert resultado["lang"] == resultado["opcion"] == "pl"
    assert resultado["ajustes"] == "Ustawienia"
    assert resultado["placeholder"] == "Szukaj przystanku lub linii…"
    assert "Przystanki" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Pt., Sob."
    assert resultado["precio"] == "1,50 € – 2,00 €"
    assert resultado["paradas"] == [
        "0 przystanków", "1 przystanek", "2 przystanki",
        "5 przystanków", "12 przystanków", "22 przystanki",
    ]
    assert resultado["bicimad"] == "2 rowery · 12 wolnych stanowisk"
    assert resultado["privacidad"] == "privacy-pl.html"


def test_en_japones_la_interfaz_usa_noto_y_conserva_los_nombres(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["ja", "ja-JP", "ja-JP-u-ca-japanese"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "ja");
        IDIOMA = idiomaInicial();
        localStorage.setItem(CLAVE_IDIOMA, "es");
        aplicarTextosFijos();

        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        const fuentes = await document.fonts.load('400 16px "Noto Sans JP"', "まもなく到着");
        responder({
          detectados,
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          duracion: duracionLegible(67),
          fuente: fuentes.some((fuente) => fuente.status === "loaded"),
          familia: getComputedStyle(document.body).fontFamily,
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """)

    assert resultado["detectados"] == ["ja", "ja", "ja"]
    assert resultado["lang"] == resultado["opcion"] == "ja"
    assert resultado["ajustes"] == "設定"
    assert resultado["placeholder"] == "停留所や路線を検索…"
    assert "停留所" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "金、土"
    assert resultado["precio"] == "1.50 €〜2.00 €"
    assert resultado["duracion"] == "1時間7分"
    assert resultado["fuente"]
    assert resultado["familia"].index("Inter") < resultado["familia"].index("Noto Sans JP")
    assert resultado["privacidad"] == "privacy-ja.html"


def test_en_neerlandes_se_traducen_la_interfaz_y_los_formatos(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["nl-NL", "nl-BE"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "nl");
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          paradas: [1, 2].map((n) => t("linea.paradas", { n })),
          direcciones: t("ruta.grupo.direcciones"),
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """)

    assert resultado["detectados"] == ["nl", "nl"]
    assert resultado["lang"] == resultado["opcion"] == "nl"
    assert resultado["ajustes"] == "Instellingen"
    assert resultado["placeholder"] == "Zoek halte of lijn…"
    assert "Haltes" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "vr, za"
    assert resultado["precio"] == "€ 1,50 tot € 2,00"
    assert resultado["paradas"] == ["1 halte", "2 haltes"]
    assert resultado["direcciones"] == "Adressen"
    assert resultado["privacidad"] == "privacy-nl.html"


def test_en_coreano_la_interfaz_usa_noto_y_conserva_los_nombres(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["ko", "ko-KR"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "ko");
        IDIOMA = idiomaInicial();
        localStorage.setItem(CLAVE_IDIOMA, "es");
        aplicarTextosFijos();

        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        const fuentes = await document.fonts.load('400 16px "Noto Sans KR"', "곧 도착");
        responder({
          detectados,
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          duracion: duracionLegible(67),
          fuente: fuentes.some((fuente) => fuente.status === "loaded"),
          familia: getComputedStyle(document.body).fontFamily,
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """)

    assert resultado["detectados"] == ["ko", "ko"]
    assert resultado["lang"] == resultado["opcion"] == "ko"
    assert resultado["ajustes"] == "설정"
    assert resultado["placeholder"] == "정류장 또는 노선 검색…"
    assert "정류장" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "금, 토"
    assert resultado["precio"] == "1.50 € ~ 2.00 €"
    assert resultado["duracion"] == "1시간 7분"
    assert resultado["fuente"]
    assert resultado["familia"].index("Inter") < resultado["familia"].index("Noto Sans KR")
    assert resultado["privacidad"] == "privacy-ko.html"


def test_en_rumano_se_traducen_la_interfaz_y_los_plurales(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        Object.defineProperty(navigator, "languages", { configurable: true, value: ["ro-RO"] });
        const detectado = idiomaInicial();
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "ro");
        IDIOMA = idiomaInicial();
        localStorage.setItem(CLAVE_IDIOMA, "es");
        aplicarTextosFijos();

        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        responder({
          detectado,
          lang: document.documentElement.lang,
          placeholder: document.getElementById("input-buscar").placeholder,
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          paradas: [0, 1, 2, 19, 20, 100, 101, 120].map((n) => t("linea.paradas", { n })),
          bicimad: t("bicimad.disponibles", { bicis: 2, anclajes: 20 }),
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """)

    assert resultado["detectado"] == "ro"
    assert resultado["lang"] == resultado["opcion"] == "ro"
    assert resultado["ajustes"] == "Setări"
    assert resultado["placeholder"] == "Caută o stație sau o linie…"
    assert "Stații" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Vi, Sâ"
    assert resultado["precio"] == "1,50 € – 2,00 €"
    assert resultado["paradas"] == [
        "0 stații", "1 stație", "2 stații", "19 stații",
        "20 de stații", "100 de stații", "101 stații", "120 de stații",
    ]
    assert resultado["bicimad"] == "2 biciclete · 20 de locuri libere"
    assert resultado["privacidad"] == "privacy-ro.html"


def test_en_arabe_se_refleja_el_panel_y_se_aislan_los_datos_latinos(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        Object.defineProperty(navigator, "languages", { configurable: true, value: ["ar-MA"] });
        const detectado = idiomaInicial();
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "ar");
        IDIOMA = idiomaInicial();
        localStorage.setItem(CLAVE_IDIOMA, "es");
        aplicarTextosFijos();

        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);
        const fuentes = await document.fonts.load('400 16px "Noto Sans Arabic UI"', "المحطات");
        const caja = (selector) => document.querySelector(selector).getBoundingClientRect();
        const anchoAntes = caja("#panel").width;
        document.getElementById("divisor").dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft" }));
        const anchoDespues = caja("#panel").width;

        responder({
          detectado,
          lang: document.documentElement.lang,
          dir: document.documentElement.dir,
          mapa: getComputedStyle(document.getElementById("mapa")).direction,
          panelADerecha: caja("#panel").left >= caja("#mapa").right,
          diferencia: anchoDespues - anchoAntes,
          placeholder: document.getElementById("input-buscar").placeholder,
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          salida: t("ruta.saleDe", { estacion: "Cibeles", hora: "14:05" }),
          linea: t("globo.linea", { linea: "C-4", destino: "Sol" }),
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          plazas: [1, 2, 4, 12].map((n) => t("linea.paradas", { n })),
          fuente: fuentes.some((fuente) => fuente.status === "loaded"),
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """, ventana=(1200, 800))

    assert resultado["detectado"] == resultado["lang"] == "ar"
    assert resultado["dir"] == "rtl"
    assert resultado["mapa"] == "ltr"
    assert resultado["panelADerecha"]
    assert resultado["diferencia"] == 16
    assert resultado["placeholder"] == "ابحث عن محطة أو خط…"
    assert "Cibeles" in resultado["parada"]
    assert resultado["salida"] == "يغادر من \u2068Cibeles\u2069 عند \u206814:05\u2069"
    assert resultado["linea"] == "الخط \u2068C-4\u2069 نحو \u2068Sol\u2069"
    assert resultado["dias"] == "جمع، سبت"
    assert resultado["precio"] == "\u20661,50 €\u2069 إلى \u20662,00 €\u2069"
    assert resultado["plazas"] == ["محطة", "محطتان", "4 محطات", "12 محطة"]
    assert resultado["fuente"]
    assert resultado["privacidad"] == "privacy-ar.html"


def test_en_catalan_se_traducen_la_interfaz_y_los_formatos(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["ca", "ca-ES"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "ca");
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          paradas: [1, 2].map((n) => t("linea.paradas", { n })),
          direcciones: t("ruta.grupo.direcciones"),
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """)

    assert resultado["detectados"] == ["ca", "ca"]
    assert resultado["lang"] == resultado["opcion"] == "ca"
    assert resultado["ajustes"] == "Configuració"
    assert resultado["placeholder"] == "Cerca una parada o una línia…"
    assert "Parades" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Dv, Ds"
    assert resultado["precio"] == "1,50 € a 2,00 €"
    assert resultado["paradas"] == ["1 parada", "2 parades"]
    assert resultado["direcciones"] == "Adreces"
    assert resultado["privacidad"] == "privacy-ca.html"


def test_en_euskera_se_traducen_la_interfaz_y_los_formatos(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["eu", "eu-ES"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "eu");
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          paradas: [1, 2].map((n) => t("linea.paradas", { n })),
          direcciones: t("ruta.grupo.direcciones"),
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """)

    assert resultado["detectados"] == ["eu", "eu"]
    assert resultado["lang"] == resultado["opcion"] == "eu"
    assert resultado["ajustes"] == "Ezarpenak"
    assert resultado["placeholder"] == "Bilatu geraleku edo linea…"
    assert "Geralekuak" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Or, Lr"
    assert resultado["precio"] == "1,50 € – 2,00 €"
    assert resultado["paradas"] == ["1 geraleku", "2 geraleku"]
    assert resultado["direcciones"] == "Helbideak"
    assert resultado["privacidad"] == "privacy-eu.html"


def test_en_gallego_se_traducen_la_interfaz_y_los_formatos(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["gl", "gl-ES"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "gl");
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          paradas: [1, 2].map((n) => t("linea.paradas", { n })),
          direcciones: t("ruta.grupo.direcciones"),
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
        });
    """)

    assert resultado["detectados"] == ["gl", "gl"]
    assert resultado["lang"] == resultado["opcion"] == "gl"
    assert resultado["ajustes"] == "Axustes"
    assert resultado["placeholder"] == "Busca unha parada ou unha liña…"
    assert "Paradas" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Ve, Sá"
    assert resultado["precio"] == "1,50 € a 2,00 €"
    assert resultado["paradas"] == ["1 parada", "2 paradas"]
    assert resultado["direcciones"] == "Enderezos"
    assert resultado["privacidad"] == "privacy-gl.html"


def test_en_valenciano_se_adapta_el_texto_y_se_comparte_el_catalan(render):
    resultado = render("""
        localStorage.removeItem(CLAVE_IDIOMA);
        const detectados = ["ca-valencia", "ca-ES-valencia", "ca-ES"].map((preferido) => {
          Object.defineProperty(navigator, "languages", { configurable: true, value: [preferido] });
          return idiomaInicial();
        });
        delete navigator.languages;

        localStorage.setItem(CLAVE_IDIOMA, "ca-valencia");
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
          ajustes: document.getElementById("boton-ajustes").getAttribute("aria-label"),
          opcion: document.getElementById("boton-idioma").value,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
                    .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          paradas: [1, 2].map((n) => t("linea.paradas", { n })),
          direcciones: t("ruta.grupo.direcciones"),
          privacidad: PAGINA_PRIVACIDAD[IDIOMA],
          origen: t("ruta.origen"),
          mapa: enIdioma({ es: "Plano", ca: "Plànol" }),
        });
    """)

    assert resultado["detectados"] == ["ca-valencia", "ca-valencia", "ca"]
    assert resultado["lang"] == resultado["opcion"] == "ca-valencia"
    assert resultado["ajustes"] == "Configuració"
    assert resultado["placeholder"] == "Busca una parada o una línia…"
    assert "Parades" in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == "Dv, Ds"
    assert resultado["precio"] == "1,50 € a 2,00 €"
    assert resultado["paradas"] == ["1 parada", "2 parades"]
    assert resultado["direcciones"] == "Adreces"
    assert resultado["privacidad"] == "privacy-ca-valencia.html"
    assert resultado["origen"] == "Eixida"
    assert resultado["mapa"] == "Plànol"


def test_en_espanol_por_defecto_en_los_tests(render):
    resultado = render("""responder({ idioma: IDIOMA, placeholder: document.getElementById("input-buscar").placeholder });""")
    assert resultado == {"idioma": "es", "placeholder": "Buscar parada o línea..."}


@pytest.mark.parametrize(
    "idioma, preferido, buscador, grupo, dias, paradas, duracion, precio",
    [
        ("el", "el-GR", "Αναζήτηση στάσης ή γραμμής…", "Στάσεις", "Παρ, Σάβ",
         ["1 στάση", "2 στάσεις", "5 στάσεις", "21 στάσεις"], "1 ώ. 5 λεπ.", "1,50 € – 2,00 €"),
        ("sv", "sv-SE", "Sök hållplats eller linje…", "Hållplatser", "Fre, Lör",
         ["1 hållplats", "2 hållplatser", "5 hållplatser", "21 hållplatser"], "1 tim 5 min", "1,50 € – 2,00 €"),
        ("uk", "uk-UA", "Пошук зупинки або лінії…", "Зупинки", "Пт, Сб",
         ["1 зупинка", "2 зупинки", "5 зупинок", "21 зупинка"], "1 год 5 хв", "1,50 € – 2,00 €"),
        # En búlgaro solo el 1 va en singular: «21 спирки», no «21 спирка».
        ("bg", "bg-BG", "Търсене на спирка или линия…", "Спирки", "Пт, Сб",
         ["1 спирка", "2 спирки", "5 спирки", "21 спирки"], "1 ч 5 мин", "1,50 € – 2,00 €"),
        # Chrome anuncia el filipino como «fil-PH»; las cifras van como en inglés.
        ("fil", "fil-PH", "Maghanap ng hintuan o linya…", "Mga hintuan", "Biy, Sab",
         ["1 hintuan", "2 hintuan", "5 hintuan", "21 hintuan"], "1 oras 5 min", "€1.50 hanggang €2.00"),
        ("tr", "tr-TR", "Durak veya hat ara…", "Duraklar", "Cum, Cmt",
         ["1 durak", "2 durak", "5 durak", "21 durak"], "1 sa 5 dk", "1,50 € – 2,00 €"),
        ("ru", "ru-RU", "Поиск остановки или линии…", "Остановки", "Пт, Сб",
         ["1 остановка", "2 остановки", "5 остановок", "21 остановка"], "1 ч 5 мин", "1,50 € – 2,00 €"),
        ("hu", "hu-HU", "Megálló vagy vonal keresése…", "Megállók", "P, Szo",
         ["1 megálló", "2 megálló", "5 megálló", "21 megálló"], "1 ó 5 perc", "1,50 € – 2,00 €"),
        ("cs", "cs-CZ", "Hledat zastávku nebo linku…", "Zastávky", "Pá, So",
         ["1 zastávka", "2 zastávky", "5 zastávek", "21 zastávek"], "1 h 5 min", "1,50 € – 2,00 €"),
        ("da", "da-DK", "Søg stoppested eller linje…", "Stoppesteder", "Fre, Lør",
         ["1 stop", "2 stop", "5 stop", "21 stop"], "1 t 5 min", "1,50 € – 2,00 €"),
        # «no» a secas también es noruego, y tiene que caer en bokmål.
        ("nb", "no", "Søk holdeplass eller linje…", "Holdeplasser", "Fre, Lør",
         ["1 stopp", "2 stopp", "5 stopp", "21 stopp"], "1 t 5 min", "1,50 € – 2,00 €"),
        ("fi", "fi-FI", "Hae pysäkkiä tai linjaa…", "Pysäkit", "Pe, La",
         ["1 pysäkki", "2 pysäkkiä", "5 pysäkkiä", "21 pysäkkiä"], "1 h 5 min", "1,50 € – 2,00 €"),
    ],
    ids=["griego", "sueco", "ucraniano", "bulgaro", "filipino",
         "turco", "ruso", "hungaro", "checo", "danes", "noruego", "fines"],
)
def test_en_los_idiomas_anadidos_desde_el_griego(
    render, idioma, preferido, buscador, grupo, dias, paradas, duracion, precio,
):
    resultado = render(f"""
        localStorage.removeItem(CLAVE_IDIOMA);
        Object.defineProperty(navigator, "languages", {{ value: ["{preferido}"] }});
        IDIOMA = idiomaInicial();
        aplicarTextosFijos();

        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        escribirEnBuscador("cibeles");
        await esperarA(() => resultados().length > 0);

        await document.fonts.ready;
        const privacidad = PAGINA_PRIVACIDAD[IDIOMA];
        const paginaLegal = await fetch(privacidad);
        const legal = new DOMParser().parseFromString(await paginaLegal.text(), "text/html");
        const filtros = document.getElementById("filtros-fuente");
        filtros.style.flex = "0 0 288px";
        const etiquetasCortadas = [...filtros.querySelectorAll(".filtro-etiqueta")]
            .filter((etiqueta) => etiqueta.scrollWidth > etiqueta.clientWidth)
            .map((etiqueta) => etiqueta.textContent);
        const anchoFiltros = Math.round(filtros.getBoundingClientRect().width);

        responder({{
          lang: document.documentElement.lang,
          opcion: document.getElementById("boton-idioma").value,
          buscador: document.getElementById("input-buscar").placeholder,
          grupos: [...document.querySelectorAll("#lista-resultados .grupo-resultados")]
            .map((grupo) => grupo.textContent),
          parada: document.querySelector("#lista-resultados li:not(.grupo-resultados)").textContent,
          dias: diasEnIdioma("V, S"),
          paradas: [1, 2, 5, 21].map((n) => t("linea.paradas", {{ n }})),
          duracion: duracionLegible(65),
          faltan: Object.keys(TEXTOS.es).filter((clave) => !Object.hasOwn(TEXTOS[IDIOMA], clave)),
          precio: cifraEnIdioma("1,50 € a 2,00 €"),
          privacidad,
          idiomaLegal: legal.documentElement.lang,
          etiquetasCortadas,
          anchoFiltros,
          fuente: performance.getEntriesByType("resource").map((recurso) => recurso.name),
        }});
    """, ventana=(500, 780))
    assert resultado["lang"] == resultado["opcion"] == idioma
    assert resultado["buscador"] == buscador
    assert grupo in resultado["grupos"]
    assert "Cibeles" in resultado["parada"]
    assert resultado["dias"] == dias
    assert resultado["paradas"] == paradas
    assert resultado["duracion"] == duracion
    assert resultado["faltan"] == []
    assert resultado["precio"] == precio
    assert resultado["privacidad"] == f"privacy-{idioma}.html"
    assert resultado["idiomaLegal"] == idioma
    assert resultado["anchoFiltros"] <= 288
    assert resultado["etiquetasCortadas"] == []
    if idioma in ("el", "uk", "bg", "ru"):
        fuente = {"el": "inter-greek.woff2", "uk": "inter-cyrillic.woff2", "bg": "inter-cyrillic.woff2",
                  "ru": "inter-cyrillic.woff2"}[idioma]
        assert any(recurso.endswith(fuente) for recurso in resultado["fuente"])


def test_en_polaco_los_filtros_caben_en_un_movil_de_320(render):
    # La ventana de Chrome no baja de 500px en macOS, y la regla que lo
    # arregla va por @media (max-width: 340px): se mide dentro de un iframe
    # de 320, que sí tiene ese ancho de viewport.
    resultado = render("""
        const marco = document.createElement("iframe");
        marco.style.cssText = "width:320px;height:640px;border:0";
        marco.src = "index.html";
        document.body.appendChild(marco);
        await esperarA(() => marco.contentWindow.aplicarTextosFijos
                             && marco.contentDocument.querySelector(".filtro-etiqueta"));
        // IDIOMA es un let de textos.js: no cuelga de window, hay que
        // cambiarlo desde el propio ámbito del marco.
        marco.contentWindow.eval('IDIOMA = "pl"; aplicarTextosFijos();');
        await marco.contentDocument.fonts.ready;
        const etiquetas = [...marco.contentDocument.querySelectorAll(".filtro-etiqueta")];
        responder({
          textos: etiquetas.map((e) => e.textContent),
          cortadas: etiquetas.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent),
        });
    """)

    assert "Podmiejskie" in resultado["textos"]
    assert resultado["cortadas"] == []

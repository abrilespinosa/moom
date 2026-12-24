"""El planificador evita los tramos que el CRTM da por cortados, y se puede insistir."""

import pytest

pytestmark = pytest.mark.navegador

AVISO = """
        const pedidas = [];
        const original = pedirJson;
        const clave = "METRO-4__2___:est_4_323:cer_18001";
        const aviso = { titulo: "Suspensión L2", red: "METRO", lineas: ["2"], estado: "en_curso", texto: "",
          empieza: "2020-01-01", termina: "2099-12-31", masInfo: "https://www.crtm.es/x/",
          corte: { linea: "METRO-4__2___", desde: "est_4_323", hasta: "cer_18001" } };
        pedirJson = async (url) => {
          if (url.endsWith("/crtm/avisos")) return { avisos: [aviso] };
          const datos = await original(url);
          if (!url.includes("/ruta?")) return datos;
          const tramos = new URL(url, location.href).searchParams.get("tramos");
          pedidas.push(tramos);
          return { ...datos, pendientes: false, tramosEvitados: tramos ? [tramos] : [] };
        };
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        await cargarCortes();
        await cortesListos;
        const ir = () => abrirRutaMetro({
          origen: { tipo: "estacion", parada: PARADAS_POR_ID.get("est_4_323") },
          destino: { tipo: "estacion", parada: PARADAS_POR_ID.get("cer_18001") } });
        const caja = () => document.querySelector(".ruta-corte");
"""


def test_se_evita_se_avisa_y_se_puede_reabrir(render):
    resultado = render(AVISO + """
        ir();
        await esperarA(() => caja());
        const evitado = caja().textContent;
        const enlace = caja().querySelector("a").href;
        caja().querySelector("button").click();
        await esperarA(() => pedidas.length === 2 && caja()?.textContent.includes("igualmente."));
        const usado = caja().textContent;
        caja().querySelector("button").click();
        await esperarA(() => pedidas.length === 3 && caja()?.textContent.includes("evitan"));
        responder({ pedidas, clave, evitado, usado, enlace });
    """)

    clave = resultado["clave"]
    assert resultado["pedidas"] == [clave, None, clave]
    assert "Las rutas lo evitan" in resultado["evitado"] and "Usar el tramo igualmente" in resultado["evitado"]
    assert "31/12/2099" in resultado["evitado"]
    assert "Volver a evitarlo" in resultado["usado"]
    assert resultado["enlace"] == "https://www.crtm.es/x/"


def test_un_corte_ya_terminado_no_quita_nada(render):
    resultado = render(AVISO + """
        aviso.termina = "2020-02-01";
        ir();
        await esperarA(() => pedidas.length === 1 && document.querySelector(".ruta-tarjeta"));
        responder({ pedidas, caja: Boolean(caja()) });
    """)

    assert resultado == {"pedidas": [None], "caja": False}


def test_un_corte_de_renfe_tambien_y_con_su_texto(render):
    resultado = render(AVISO + """
        const deRenfe = { id: "A", texto: "Suspendido. Hay autobuses.", lineas: ["C9"], estaciones: [], estado: "en_curso",
          desde: 1767222000, hasta: null, cortes: [{ linea: "CERCANIAS-C9", desde: "est_4_323", hasta: "cer_18001" }] };
        const conCrtm = pedirJson;
        pedirJson = async (url) => {
          if (url.endsWith("/crtm/avisos")) throw new Error("el CRTM no responde");
          return url.endsWith("/cercanias/avisos") ? { avisos: [deRenfe] } : conCrtm(url);
        };
        cargarCortes().crtm.catch(() => {});
        await cortesListos;
        ir();
        await esperarA(() => caja());
        responder({ pedidas, texto: caja().textContent, enlace: Boolean(caja().querySelector("a")), empieza: cortesAvisados[0].empieza });
    """)

    assert resultado["pedidas"] == ["CERCANIAS-C9:est_4_323:cer_18001"]
    assert "según Renfe" in resultado["texto"] and "Hay autobuses." in resultado["texto"]
    assert resultado["enlace"] is False
    # 2026-01-01 00:00 en Madrid, que en UTC es todavía 2025.
    assert resultado["empieza"] == "2026-01-01"


def test_la_ficha_de_una_estacion_del_tramo_lo_avisa_una_sola_vez(render):
    resultado = render(AVISO + """
        aviso.corte.estaciones = ["est_4_323", "cer_18001"];
        await cargarCortes();
        await cortesListos;
        seleccionarParada(PARADAS_POR_ID.get("est_4_323"));
        const avisos = () => [...document.querySelectorAll("#lista-llegadas .aviso-corte")];
        await esperarA(() => avisos().length === 1 && document.querySelector(".tarjeta-bus"));
        await actualizarTiemposMetro();
        const texto = avisos().map((a) => a.textContent);
        const primero = document.querySelector("#lista-llegadas").firstElementChild === avisos()[0];
        const trenes = document.querySelectorAll(".tarjeta-bus").length;
        aviso.corte.estaciones = ["cer_18001"];
        await cargarCortes();
        await cortesListos;
        responder({ texto, primero, trenes, fuera: avisos().length });
    """)

    assert len(resultado["texto"]) == 1
    assert "según el CRTM" in resultado["texto"][0] and "Alsacia" in resultado["texto"][0]
    assert resultado["primero"] is True
    assert resultado["trenes"] > 0
    assert resultado["fuera"] == 0

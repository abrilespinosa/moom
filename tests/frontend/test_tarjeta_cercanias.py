"""
La tarjeta de un tren de Cercanías: la hora del horario tachada en rojo y la
nueva al lado cuando va con retraso, y un aviso cuando no hay dato en vivo o
el tren no viene. Lo eligió la autora el 2026-12-07.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_cada_tren_dice_si_va_tarde_si_no_esta_confirmado_o_si_no_viene(render):
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        seleccionarParada(PARADAS_POR_ID.get("cer_18001"));
        await esperarA(() => document.querySelectorAll(".tarjeta-cercanias").length === 5);

        const leer = (sel, el) => el.querySelector(sel)?.textContent.trim() ?? null;
        responder({
          tarjetas: [...document.querySelectorAll(".tarjeta-cercanias")].map((t) => ({
            tachada: leer(".hora-tachada", t),
            hora: leer(".hora-cercanias", t),
            nota: leer(".nota-cercanias", t),
            tachadaEnRojo: t.querySelector(".hora-tachada")
              ? getComputedStyle(t.querySelector(".hora-tachada")).color
              : null,
          })),
          trenesEnMapa: marcadoresTrenesActuales.length,
          // Medido y no leído de .hidden: un test que lee lo que acaba de
          // escribir no puede fallar (ver CLAUDE.md).
          avisoVisible: getComputedStyle(document.getElementById("aviso-conexion")).display !== "none",
        });
    """)

    tarde, puntual, sin_dato, cancelado, pronto = resultado["tarjetas"]

    # La tachada lleva delante un texto solo para lectores de pantalla.
    assert tarde["tachada"].endswith("09:00") and tarde["hora"] == "09:05"
    assert tarde["nota"] == "Retraso de 5 min"
    assert tarde["tachadaEnRojo"] == "rgb(209, 0, 2)"

    assert puntual == {"tachada": None, "hora": "09:10", "nota": None, "tachadaEnRojo": None}

    assert sin_dato["tachada"] is None and sin_dato["hora"] == "09:15"
    assert sin_dato["nota"] == "Programado · sin confirmar"

    assert cancelado["tachada"].endswith("09:15") and cancelado["hora"] is None
    assert cancelado["nota"] == "Cancelado"

    # A menos de una hora, lo que falta y no la hora del reloj.
    assert pronto["hora"] == "7 min" and pronto["tachada"] is None

    # Solo el que trae posición; los demás no se pintan en ningún sitio, y
    # tampoco revientan (un tren sin posición lanzaba y saltaba el aviso).
    assert resultado["trenesEnMapa"] == 1
    assert not resultado["avisoVisible"]


def test_la_ficha_de_la_estacion_trae_sus_avisos_encima_de_los_trenes(render):
    """
    El de su línea lleva el número delante; el de su ascensor, no. Encima de
    todo, también de las líneas favoritas que suben arriba.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);
        seleccionarParada(PARADAS_POR_ID.get("cer_18001"));
        await esperarA(() => document.querySelectorAll(".tarjeta-cercanias").length === 5);
        const items = [...document.getElementById("lista-llegadas").children];
        responder(items.slice(0, 3).map((li) => [li.className, li.textContent]));
    """)

    assert resultado[0] == ["aviso-cercanias", "C3 · Avería entre Atocha y Villaverde Alto."]
    assert resultado[1] == ["aviso-cercanias", "Ascensor de Recoletos fuera de servicio."]
    assert "tarjeta-cercanias" in resultado[2][0]

"""
El algoritmo RAPTOR de backend/planificador.py sobre una red de juguete,
pensada para que cada test distinga una regla concreta:

        L1 (horario)            L2 (horario)
    A ──────────────── B ─────────────────── D
    │   sale 1000, 2000   sale 1500, 1600    │
    │   llega a B 300 s después              │
    │   y a C 600 s después    C ── pasillo 300 s ── E
    │                                        │
    └──────────── M (frecuencia) ────────────┘
         cada 600 s, tarda 1500 s de A a D

Horas en segundos desde medianoche. Se sale de A a las 900.
"""

import datetime

from backend.planificador import CAMBIO_DE_ANDEN, raptor

PATRONES = {
    "L1": {"linea": "L1", "tipo": "horario", "paradas": ["A", "B", "C"], "viajes": [[1000, 1300, 1600], [2000, 2300, 2600]]},
    "L2": {"linea": "L2", "tipo": "horario", "paradas": ["B", "D"], "viajes": [[1500, 1700], [1600, 1800]]},
    "M": {"linea": "M", "tipo": "frecuencia", "paradas": ["A", "D"], "intervalo": 600, "acumulado": [0, 1500]},
}
PASILLOS = {"C": [("E", 300)], "E": [("C", 300)]}


def test_mas_trenes_solo_si_se_llega_antes():
    rutas = raptor(PATRONES, PASILLOS, {"A": 900}, {"D": 0})
    # Directo en M: 900 + 600 de espera + 1500 = 3000.
    # Con un transbordo, L1 y L2: 1800. Las dos valen: una es más cómoda,
    # la otra más rápida.
    assert [(r["trenes"], r["llegada"]) for r in rutas] == [(1, 3000), (2, 1800)]


def test_el_cambio_de_anden_hace_perder_el_tren_justo():
    # L1 llega a B a las 1300. Sin el cambio de andén (240 s) se cogería el
    # L2 de las 1500; con él ya no da tiempo (1540) y toca el de las 1600.
    assert CAMBIO_DE_ANDEN > 200
    ruta = raptor(PATRONES, PASILLOS, {"A": 900}, {"D": 0})[-1]
    assert ruta["pasos"][1] == {"tipo": "tren", "patron": "L2", "desde": "B", "hasta": "D", "salida": 1600, "llegada": 1800}


def test_la_frecuencia_espera_el_intervalo_entero():
    # Media espera daría 2700; se supone que el tren se acaba de ir.
    sin_l1 = {k: v for k, v in PATRONES.items() if k != "L1"}
    assert raptor(sin_l1, PASILLOS, {"A": 900}, {"D": 0})[0]["llegada"] == 3000


def test_se_llega_andando_por_un_pasillo():
    ruta = raptor(PATRONES, PASILLOS, {"A": 900}, {"E": 0})[0]
    assert ruta["llegada"] == 1900
    assert [p["tipo"] for p in ruta["pasos"]] == ["tren", "pasillo"]


def test_una_ruta_con_mas_trenes_que_no_mejora_no_sale():
    # Si a D se pudiera llegar directo a las 1700, la de dos trenes (1800)
    # sobra.
    rapido = dict(PATRONES, M={**PATRONES["M"], "intervalo": 0, "acumulado": [0, 800]})
    rutas = raptor(rapido, PASILLOS, {"A": 900}, {"D": 0})
    assert [(r["trenes"], r["llegada"]) for r in rutas] == [(1, 1700)]


def test_sin_tren_posible_no_hay_ruta():
    # Pasado el último L1 y sin M: nada.
    sin_m = {k: v for k, v in PATRONES.items() if k != "M"}
    assert raptor(sin_m, PASILLOS, {"A": 2500}, {"D": 0}) == []


def test_con_varios_destinos_cuenta_el_paseo_final():
    # E está a 0 s del destino final y D a 500. En un tren se llega a E a
    # las 1900; con dos, a D a las 1800, pero con su paseo son 2300: peor,
    # y no debe salir. La poda por hora de llegada sola no lo ve, porque
    # compara 1800 con 1900 sin el paseo.
    rutas = raptor(PATRONES, PASILLOS, {"A": 900}, {"D": 500, "E": 0})
    assert [(r["trenes"], r["llegada"]) for r in rutas] == [(1, 1900)]


# --- Fase 2: afinar con datos en vivo -------------------------------------


def test_en_bici_cuenta_como_un_vehiculo_sin_espera():
    # De A a D en bici en 500 s: sale nada más llegar y cuenta como un
    # vehículo, con su patrón «BICIMAD~A>D» para quien llama.
    rutas = raptor(PATRONES, PASILLOS, {"A": 900}, {"D": 0}, bici={"A": [("D", 500)]})
    assert [(r["trenes"], r["llegada"]) for r in rutas] == [(1, 1400)]
    assert rutas[0]["pasos"] == [{"tipo": "tren", "patron": "BICIMAD~A>D", "desde": "A", "hasta": "D", "salida": 900, "llegada": 1400}]


def test_la_bici_despues_de_un_tren_espera_el_cambio():
    # L1 deja en B a las 1300; la bici sale al estar listo (+ cambio de andén).
    ruta = raptor(PATRONES, PASILLOS, {"A": 900}, {"Z": 0}, bici={"B": [("Z", 100)]})[0]
    assert ruta["trenes"] == 2
    assert ruta["pasos"][-1]["salida"] == 1300 + CAMBIO_DE_ANDEN

from backend.planificador import afinar, frente_de_pareto  # noqa: E402

# El L2 de la red de juguete, con ids como Cercanías para casar retrasos.
CON_IDS = dict(PATRONES, L2={**PATRONES["L2"], "ids": ["l2-1500", "l2-1600"]})


def _directo_en_m():
    return raptor(CON_IDS, PASILLOS, {"A": 900}, {"D": 0})[0]


def test_un_metro_en_vivo_adelanta_la_espera_supuesta():
    # Fase 1 supone que M se acaba de ir (sale a las 1500). El CRTM dice que
    # pasa uno hacia D a las 1000: se coge ese.
    ruta = afinar(_directo_en_m(), CON_IDS, 900, {"A": [("M", {"D"}, 1000)]}, {})
    assert ruta["llegada"] == 2500
    assert ruta["pasos"][0]["enVivo"] and not ruta["aproximada"]


def test_un_metro_en_vivo_en_el_otro_sentido_no_vale():
    # El destino del tren no está por delante en el patrón: va al revés.
    ruta = afinar(_directo_en_m(), CON_IDS, 900, {"A": [("M", {"A"}, 1000)]}, {})
    assert ruta["llegada"] == 3000 and ruta["aproximada"]


def test_un_cercanias_con_retraso_se_puede_coger():
    # El L2 de las 1500 se perdía (listo a las 1540). Con 100 s de retraso
    # sale a las 1600 y se coge: llega a las 1700 + 100.
    dos_trenes = raptor(CON_IDS, PASILLOS, {"A": 900}, {"D": 0})[1]
    ruta = afinar(dos_trenes, CON_IDS, 900, {}, {"l2-1500": 100})
    assert (ruta["pasos"][1]["salida"], ruta["llegada"]) == (1600, 1800)
    assert ruta["pasos"][1]["enVivo"]


def test_si_el_unico_tren_esta_cancelado_la_ruta_desaparece():
    dos_trenes = raptor(CON_IDS, PASILLOS, {"A": 900}, {"D": 0})[1]
    assert afinar(dos_trenes, CON_IDS, 900, {}, {"l2-1600": None}) is None


def test_tras_afinar_se_vuelve_a_filtrar_el_frente():
    # Si el Metro en vivo deja el directo a las 1700, la ruta de dos trenes
    # (1800) ya no compensa.
    lenta = {"trenes": 2, "llegada": 1800}
    rapida = {"trenes": 1, "llegada": 1700}
    assert frente_de_pareto([lenta, rapida]) == [rapida]


# --- Cortes: líneas cerradas y estaciones tachadas (aplicar_cortes) ---

from backend.planificador import aplicar_cortes, pasillos_sin  # noqa: E402


def test_una_linea_cerrada_no_se_usa():
    sin_l2 = aplicar_cortes(PATRONES, cerradas=["L2"])
    rutas = raptor(sin_l2, PASILLOS, {"A": 900}, {"D": 0})
    assert [(r["trenes"], r["llegada"]) for r in rutas] == [(1, 3000)]
    assert "L2" in PATRONES, "no se puede tocar el original: viene de una caché"


def test_tachada_en_corte_parte_la_linea():
    # Con B cortada, L1 va de A a... nada: A sola no es un trozo. Y de B a C
    # tampoco: B no existe. Solo queda M.
    cortada = aplicar_cortes(PATRONES, tachadas=["B"], modo="corte")
    assert not any(p["paradas"][0] == "A" and "C" in p["paradas"] for p in cortada.values())
    assert raptor(cortada, PASILLOS, {"A": 900}, {"E": 0}) == []


def test_tachada_en_paso_los_trenes_siguen_sin_parar():
    # L1 pasa por B sin parar: A -> C sigue valiendo, con las mismas horas.
    con_paso = aplicar_cortes(PATRONES, tachadas=["B"], modo="paso")
    ruta = raptor(con_paso, PASILLOS, {"A": 900}, {"E": 0})[0]
    assert ruta["llegada"] == 1900
    # Y en B ya no se puede cambiar a L2.
    assert raptor(con_paso, PASILLOS, {"A": 900}, {"D": 0})[0]["llegada"] == 3000


def test_tachada_en_frecuencia_conserva_el_tiempo_de_viaje():
    tres = {"M": {"linea": "M", "tipo": "frecuencia", "paradas": ["A", "X", "D"], "intervalo": 600, "acumulado": [0, 700, 1500]}}
    con_paso = aplicar_cortes(tres, tachadas=["X"], modo="paso")
    assert raptor(con_paso, {}, {"A": 900}, {"D": 0})[0]["llegada"] == 3000
    assert raptor(aplicar_cortes(tres, tachadas=["X"]), {}, {"A": 900}, {"D": 0}) == []


def test_una_estacion_tachada_cierra_sus_pasillos():
    assert pasillos_sin(PASILLOS, ["E"]) == {"C": []}
    assert raptor(PATRONES, pasillos_sin(PASILLOS, ["E"]), {"A": 900}, {"E": 0}) == []


def test_un_pasillo_cerrado_a_esa_hora_no_se_usa():
    """
    Como un intercambiador de 0:00 a 6:00. Se llega a C a las 1600: cerrado
    desde las 1500 no hay forma de llegar a E; cerrado solo hasta las 1500,
    sí. Se mira la hora a la que se empieza a andar, no la de salida de casa.
    """
    def cerrado_desde(hora_cierre):
        return lambda a, b, hora: {a, b} == {"C", "E"} and hora >= hora_cierre

    assert raptor(PATRONES, PASILLOS, {"A": 900}, {"E": 0}, cerrado=cerrado_desde(1500)) == []
    assert raptor(PATRONES, PASILLOS, {"A": 900}, {"E": 0}, cerrado=cerrado_desde(1700))[0]["llegada"] == 1900


def test_el_horario_de_un_pasillo_pasada_la_medianoche():
    from backend.planificador import pasillo_abierto

    intercambiador = (6 * 3600, 24 * 3600)
    assert pasillo_abierto(intercambiador, 23 * 3600 + 59 * 60)
    assert not pasillo_abierto(intercambiador, 0)
    assert not pasillo_abierto(intercambiador, 5 * 3600 + 59 * 60)
    assert pasillo_abierto(intercambiador, 6 * 3600)
    hasta_la_media = (6 * 3600, 24 * 3600 + 30 * 60)
    assert pasillo_abierto(hasta_la_media, 10 * 60) and not pasillo_abierto(hasta_la_media, 40 * 60)


def test_emt_cierra_la_red_entera():
    from backend.planificador import aplicar_cortes as cortes

    patrones = {
        "a": {"linea": "EMT-027", "paradas": ["X", "Y"]},
        "b": {"linea": "EMT-N1", "paradas": ["X", "Y"]},
        "c": {"linea": "METRO-4__1___", "paradas": ["X", "Y"]},
    }
    assert list(cortes(patrones, cerradas=["EMT"])) == ["c"]


def test_si_un_autobus_adelanta_a_otro_se_coge_el_primero_que_pasa():
    """El B sale después de la cabecera y pasa antes por la parada 1: con la bisección salía el C."""
    from backend.planificador import _primera_subida, _subida_con_retrasos, patrones_crtm

    datos = {
        "servicios": {"L": {"dias": list(range(7)), "desde": "20260101", "hasta": "20271231"}},
        "excepciones": {}, "nombres_servicio": ["L"],
        "patrones": [{"linea": "CRTM-X", "paradas": ["a", "b", "c"],
                      "perfiles": [[0, 3000, 3600], [0, 600, 900]],
                      # A (lento), B, C y D
                      "viajes": [[0, 0, 0], [600, 1, 0], [1200, 1, 0], [6000, 1, 0]]}],
    }
    patron = next(iter(patrones_crtm(datos, datetime.date(2026, 12, 22), 0).values()))
    for listo in range(0, 6600, 100):
        primero = min(v[1] for v in patron["viajes"] if v[1] >= listo)
        assert _primera_subida(patron, 1, listo)[1][1] == primero
        assert _subida_con_retrasos(patron, 1, 2, listo, {})[0] == primero
    assert _primera_subida(patron, 1, 6601) is None

import pytest

pytestmark = pytest.mark.navegador


def test_la_pagina_arranca_y_pinta_las_paradas(render):
    """Prueba de humo: si esto falla, app.js ha reventado al cargar."""
    resultado = render("""
        await esperarA(() => document.querySelectorAll("#lista-resultados li").length > 0);
        responder({ titulo: document.title, vista: vistaVisible() });
    """)

    assert "Moom" in resultado["titulo"]
    assert resultado["vista"] == "vista-busqueda"


def test_la_ubicacion_exacta_no_sale_del_navegador(render):
    """
    privacidad.html promete que la ubicación no sale del dispositivo, y
    /paradas/cerca la mandaba con todos sus decimales en la URL. Ahora solo
    sale una celda de ~1 km (2 decimales); el orden fino se hace aquí.

    Se fuerza callejeroCompleto a false porque, con el backend de mentira, el
    callejero llega antes de que el guion empiece y el atajo no se pediría.
    """
    resultado = render("""
        await esperarA(() => TODAS_LAS_PARADAS.length > 0);

        const pedidas = [];
        const fetchOriginal = window.fetch;
        window.fetch = (url, ...resto) => {
            pedidas.push(String(url));
            return fetchOriginal(url, ...resto);
        };

        callejeroCompleto = false;
        usarUbicacion({ coords: { latitude: 40.416823, longitude: -3.703791 } });
        await esperarA(() => pedidas.some((u) => u.includes("/paradas/cerca")));

        responder({ urls: pedidas.filter((u) => u.includes("/paradas/cerca")) });
    """)

    assert resultado["urls"], "no se pidió /paradas/cerca"
    for url in resultado["urls"]:
        assert "lat=40.42&lon=-3.70" in url, url
        assert "40.4168" not in url and "3.7037" not in url, url

"""
Si no se puede obtener la ubicación, se dice en un globo junto al botón y no
con un alert(), que para la página entera.
"""

import pytest

pytestmark = pytest.mark.navegador


def test_el_fallo_de_ubicacion_sale_en_un_globo_y_no_en_un_alert(render):
    resultado = render("""
        let alertas = 0;
        window.alert = () => alertas++;
        navigator.geolocation.getCurrentPosition = (_, error) => error({ code: 1 });

        const nota = document.getElementById("nota-ubicacion");
        const alto = () => nota.getBoundingClientRect().height;
        const antes = alto();
        document.getElementById("boton-ubicacion").click();
        const caja = nota.getBoundingClientRect();
        const boton = document.getElementById("boton-ubicacion").getBoundingClientRect();
        const texto = nota.textContent;
        nota.click();

        responder({
          alertas, antes, texto, alto: caja.height, cerrada: alto(),
          dentro: caja.left >= 0 && caja.top >= 0 && caja.bottom <= innerHeight,
          tapaElBoton: caja.right > boton.left,
        });
    """)

    assert resultado["alertas"] == 0
    assert resultado["antes"] == 0
    assert "No se pudo obtener tu ubicación" in resultado["texto"]
    assert resultado["alto"] > 0
    assert resultado["dentro"]
    assert not resultado["tapaElBoton"]
    assert resultado["cerrada"] == 0, "se quita al tocarla"

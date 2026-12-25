// Leaflet de mentira, solo para los tests.
//
// El de verdad viene de unpkg por CDN. Cargarlo en cada test ataría la suite
// a que un servidor ajeno esté en pie, que es justo lo que el resto de tests
// evita a conciencia. Y no hace falta: aquí no se prueba Leaflet —eso es
// código de otros y ya está probado— sino el buscador, los paneles y el
// cambio de vistas, que solo necesitan que el mapa no reviente al crearse.
//
// Implementa EXACTAMENTE lo que app.js usa, que es poco (comprobado con grep
// sobre el archivo). Si algún día app.js llama a algo que no esté aquí, el
// test fallará con "no es una función", que es un error legible y avisa de
// que hay que ampliar este archivo.
window.L = (function () {
  function capa() {
    const self = {
      _enMapa: false,
      addTo(mapa) {
        this._enMapa = true;
        mapa._capas.add(this);
        return this;
      },
      remove() {
        this._enMapa = false;
        return this;
      },
      on() {
        return this;
      },
      setIcon(icono) {
        this._icono = icono;
        return this;
      },
      setOpacity(valor) {
        this._opacidad = valor;
        return this;
      },
      bindTooltip() {
        return this;
      },
      // Se guarda el contenido para poder comprobar qué dice el globo.
      bindPopup(contenido) {
        this._globo = contenido;
        return this;
      },
      openPopup() {
        this._globoAbierto = true;
        return this;
      },
      setLatLng(pos) {
        this._pos = pos;
        return this;
      },
      getLatLng() {
        // app.js se lo pasa a bounds.contains(), que abajo acepta cualquier
        // cosa: el filtro por área visible no se prueba desde aquí.
        return this._pos;
      },
    };
    return self;
  }

  return {
    map() {
      const mapa = {
        _capas: new Set(),
        // Zoom por encima de ZOOM_MINIMO_PARADAS (15) para que las paradas
        // se dibujen: si devolviera el zoom inicial de 14, el mapa estaría
        // vacío y varios tests no tendrían nada que mirar.
        _zoom: 16,
        setView(centro) {
          mapa._centro = centro;
          return mapa;
        },
        // La Puerta del Sol: la lista de BiciMAD ordena por aquí sin ubicación.
        getCenter() {
          return { lat: 40.4169, lng: -3.7035 };
        },
        getZoom() {
          return mapa._zoom;
        },
        // Todo entra en pantalla: el recorte por área visible es cosa de
        // Leaflet y no se prueba aquí.
        getBounds() {
          return { contains: () => true };
        },
        hasLayer(capa) {
          return mapa._capas.has(capa);
        },
        removeLayer(capa) {
          mapa._capas.delete(capa);
          return mapa;
        },
        attributionControl: { setPrefix() {} },
        invalidateSize() {
          return mapa;
        },
        // El planificador encuadra la ruta. Se guarda el último encuadre para
        // poder comprobar que se hizo.
        // Al abrir una parada en móvil, app.js sube la parada a la franja
        // de mapa que deja ver la hoja.
        panBy() {
          return mapa;
        },
        fitBounds(puntos) {
          mapa._encuadre = puntos;
          return mapa;
        },
        on() {
          return mapa;
        },
        createPane() {
          return document.createElement("div");
        },
      };
      return mapa;
    },
    tileLayer(url) {
      const teselas = capa();
      teselas._url = url;
      teselas.setUrl = (nueva) => { teselas._url = nueva; };
      return teselas;
    },
    // La ruta del planificador de Metro: una línea por tramo.
    polyline(puntos, opciones) {
      const linea = capa();
      linea._puntos = puntos;
      linea._opciones = opciones;
      // El autobús del planificador cambia a su forma cuando llega.
      linea.setLatLngs = (nuevos) => {
        linea._puntos = nuevos;
        return linea;
      };
      return linea;
    },
    // El gris de las provincias sin abrir (js/provincias.js).
    polygon(puntos, opciones) {
      const p = capa();
      p._puntos = puntos;
      p._opciones = opciones;
      return p;
    },
    layerGroup(capas) {
      const grupo = capa();
      grupo._dentro = capas;
      return grupo;
    },
    svg(opciones) {
      return opciones;
    },
    // Los nodos de origen, transbordo y destino de la ruta de Metro.
    circleMarker(pos, opciones) {
      const m = capa();
      m._pos = pos;
      m._opciones = opciones;
      return m;
    },
    marker(pos, opciones) {
      const m = capa();
      m._pos = pos;
      m._icono = opciones?.icon;
      return m;
    },
    icon(opciones) {
      return opciones;
    },
    divIcon(opciones) {
      return opciones;
    },
  };
})();

// --- BICIMAD (capa del mapa y lista del panel) ---
//
// Marcadores con un globo que dice cuántas bicis y anclajes libres hay y,
// con el chip «BiciMAD», la lista de las estaciones más cercanas en el panel
// (2026-12-08: con el chip puesto el panel salía vacío y parecía roto). Sin
// favoritos ni ficha propia, a propósito (ver docs/bicimad.md): se añadirán
// si de verdad se usa.
//
// No hay temporizador. Se pide al mover el mapa, como mucho una vez por
// minuto y solo con la capa a la vista: quien no hace zoom a un barrio no
// gasta ni una petición en bicis.
const ICONO_BICIMAD = crearIconoTesela("tesela-bicimad.svg", 22, "parada-tesela");
const MS_VALIDEZ_BICIMAD = 60000;

// id -> marcador. Los marcadores se crean una sola vez y al refrescar solo se
// cambia su "estacion": si se rehicieran, el globo abierto se cerraría en
// cuanto el propio globo desplaza el mapa para caber y dispara un refresco.
const marcadoresBicimad = new Map();
let bicimadPedidoEn = 0;
let bicimadActualizado = null; // epoch del feed, en segundos
let bicimadFallo = false; // la última petición falló: la lista lo dice

function bicimadDebeVerse() {
  // Con «Todos» va junto a las paradas; con su chip sola o junto a las redes
  // que se hayan marcado (decisiones de la autora, 2026-12-07 y 2026-12-10).
  return mapa.getZoom() >= ZOOM_MINIMO_PARADAS && redActiva("BICIMAD") && !planificadorVisible;
}

// Las estaciones entran en la lista del panel solo con su chip marcado: con
// «Todos» se quedan en el mapa, como siempre.
function listaBicimadVisible() {
  return redesActivas.has("BICIMAD") && vistaVisibleAhora() === "busqueda";
}

// Su chip y ningún otro: la lista es entera de bicis.
function soloBicimad() {
  return redesActivas.size === 1 && redesActivas.has("BICIMAD");
}

// Las estaciones cargadas, de la más cercana a `desde` a la más lejana, que
// tengan `texto` en el nombre. null si aún no ha llegado ninguna: quien
// llama distingue «cargando» de «ninguna casa con lo escrito».
function estacionesBicimadPorCercania(desde, texto) {
  const estaciones = [...marcadoresBicimad.values()].map((marcador) => marcador.estacion);
  if (estaciones.length === 0) {
    pedirBicimad();
    return null;
  }
  return estaciones
    .filter((estacion) => estacion.nombre.toLowerCase().includes(texto))
    .map((estacion) => ({ estacion, metros: distanciaEnMetros(desde, estacion) }))
    .sort((a, b) => a.metros - b.metros)
    .map((x) => x.estacion);
}

// Como mucho una vez por minuto. La comparten la capa del mapa y la lista.
async function pedirBicimad() {
  if (Date.now() - bicimadPedidoEn > MS_VALIDEZ_BICIMAD) {
    // Se apunta ANTES de la espera: moveend llega a ráfagas y, si no, cada
    // evento del arrastre lanzaría su propia petición.
    bicimadPedidoEn = Date.now();
    try {
      const datos = await pedirJson(`${URL_BACKEND}/bicimad`);
      bicimadActualizado = datos.actualizado;
      bicimadFallo = false;
      datos.estaciones.forEach((estacion) => {
        let marcador = marcadoresBicimad.get(estacion.id);
        if (!marcador) {
          marcador = L.marker([estacion.lat, estacion.lon], { icon: ICONO_BICIMAD });
          // Función y no contenido fijo: Leaflet la llama al abrir el globo,
          // así que enseña el último dato y su antigüedad de ese momento.
          marcador.bindPopup(() => globoBicimad(marcador.estacion));
          marcadoresBicimad.set(estacion.id, marcador);
        }
        marcador.estacion = estacion;
      });
    } catch (error) {
      // Sin aviso de conexión: ese aviso habla de los tiempos de llegada, y
      // que falle BiciMAD no los hace viejos. Se conservan los marcadores
      // que hubiera y se reintenta en el siguiente minuto.
      console.warn("BiciMAD no responde:", error);
      bicimadFallo = true;
    }
    // También si falló: la lista deja de decir «Cargando».
    if (listaBicimadVisible()) actualizarResultadosBusqueda();
  }
}

async function actualizarBicimad() {
  if (bicimadDebeVerse()) await pedirBicimad();

  // Sin ubicación, la lista ordena por el centro del mapa: al moverlo cambia.
  if (!ubicacionUsuario && listaBicimadVisible()) actualizarResultadosBusqueda();

  // Después de la espera, con el mapa como esté AHORA: si se alejó el zoom
  // mientras llegaba la respuesta, no hay que pintar nada.
  const debeVerse = bicimadDebeVerse();
  const limites = mapa.getBounds();
  marcadoresBicimad.forEach((marcador) => {
    const ver = debeVerse && limites.contains(marcador.getLatLng());
    if (ver && !mapa.hasLayer(marcador)) {
      marcador.addTo(mapa);
    } else if (!ver && mapa.hasLayer(marcador)) {
      mapa.removeLayer(marcador);
    }
    if (ver) {
      marcador.setOpacity(paradaSeleccionada !== null ? OPACIDAD_PARADA_ATENUADA : 1);
    }
  });
}

// Lo que dice una estación, en líneas: lo usan el globo y la lista.
function disponibilidadBicimad(estacion) {
  if (!estacion.alquila && !estacion.devuelve) return [t("bicimad.fueraDeServicio")];
  if (estacion.bicis === null || estacion.anclajes === null) return [t("bicimad.desconocida")];
  // La virtual no tiene anclajes: su «0 bicis · 0 anclajes» parecía una base
  // vacía y llena a la vez. Y su recuento de bicis tampoco vale: el 9-12-2026
  // daba 0 disponibles con una bici aparcada en su zona.
  const lineas = estacion.virtual
    ? [t("bicimad.virtual")]
    : [t("bicimad.disponibles", { bicis: estacion.bicis, anclajes: estacion.anclajes })];
  if (!estacion.alquila) lineas.push(t("bicimad.noAlquila"));
  if (!estacion.devuelve) lineas.push(t("bicimad.noDevuelve"));
  // Llena no es «no puedes devolver»: BiciMAD deja aparcarla junto a la base,
  // dentro del perímetro de su GPS (bicimad.com, «bicimad en 8 tips», 7).
  else if (!estacion.virtual && estacion.anclajes === 0) lineas.push(t("bicimad.llena"));
  // El feed avanza cada pocos segundos, pero una estación puede llevar horas
  // sin dar dato propio y repetir sus últimos números (3 en servicio el
  // 9-12-2026, de 1,4 a 3,6 h).
  const horas = estacion.reportado ? Math.floor((Date.now() / 1000 - estacion.reportado) / 3600) : 0;
  if (horas >= 1) lineas.push(t("bicimad.sinDatoPropio", { n: horas }));
  return lineas;
}

// «Actualizado hace N min» del feed y, si la última petición falló, que no
// responde: sin eso la lista seguía enseñando números viejos como buenos.
function frescuraBicimad() {
  const partes = [];
  if (bicimadFallo) partes.push(t("bicimad.sinDatos"));
  if (bicimadActualizado) {
    const minutos = Math.floor((Date.now() / 1000 - bicimadActualizado) / 60);
    const hace = minutos < 1 ? t("llegadas.ahoraMismo") : t("llegadas.haceMinutos", { n: minutos });
    partes.push(t("llegadas.actualizado", { hace }));
  }
  return partes.join(" · ");
}

function globoBicimad(estacion) {
  const globo = document.createElement("div");
  const linea = (texto) => globo.append(document.createElement("br"), texto);

  globo.append(estacion.nombre);
  disponibilidadBicimad(estacion).forEach(linea);

  const frescura = frescuraBicimad();
  if (frescura) linea(frescura);

  return globo;
}

// Ocho y no las cinco de «Cerca de ti»: aquí no hay favoritos ni recientes
// detrás, y una estación vacía obliga a mirar la siguiente.
const MAXIMO_ESTACIONES_BICIMAD = 8;

// Las más cercanas a ti o, sin ubicación, al centro del mapa. Lo escrito en
// el buscador filtra por nombre.
function pintarEstacionesBicimad(texto) {
  const centroMapa = mapa.getCenter();
  const desde = ubicacionUsuario ?? { lat: centroMapa.lat, lon: centroMapa.lng };
  const ordenadas = estacionesBicimadPorCercania(desde, texto);
  if (ordenadas === null) {
    listaResultados.appendChild(encabezadoDeGrupo(t(bicimadFallo ? "bicimad.sinDatos" : "bicimad.cargando")));
    return;
  }
  const elegidas = ordenadas.slice(0, MAXIMO_ESTACIONES_BICIMAD);

  if (elegidas.length === 0) {
    listaResultados.appendChild(encabezadoDeGrupo(t("grupo.sinResultados")));
    return;
  }

  const grupo = ubicacionUsuario ? t("grupo.cerca") : t("bicimad.cercaDelMapa");
  const frescura = frescuraBicimad();
  listaResultados.appendChild(encabezadoDeGrupo(frescura ? `${grupo} · ${frescura}` : grupo));
  elegidas.forEach((estacion) => listaResultados.appendChild(crearResultadoBicimad(estacion)));
}

function crearResultadoBicimad(estacion) {
  const item = document.createElement("li");
  const texto = document.createElement("span");
  texto.className = "texto";

  const nombre = document.createElement("span");
  nombre.className = "titulo";
  nombre.textContent = estacion.nombre;
  texto.appendChild(nombre);

  const disponibilidad = disponibilidadBicimad(estacion).join(" · ");
  const linea = document.createElement("span");
  linea.className = "disponibilidad-bicimad";
  linea.textContent = disponibilidad;
  texto.appendChild(linea);

  const distancia = crearEtiquetaDistancia(estacion);
  if (distancia) texto.appendChild(distancia);

  const partes = [estacion.nombre, disponibilidad];
  const metros = distanciaAndando(estacion);
  if (metros !== null) partes.push(t("ficha.distanciaAria", { distancia: describirDistancia(metros) }));

  const boton = crearBotonDeResultado(
    () => verEstacionBicimad(estacion),
    t("bicimad.estacionAria", { partes: partes.join(", ") })
  );
  const icono = document.createElement("img");
  icono.className = "resultado-icono";
  icono.src = "assets/tesela-bicimad.svg";
  icono.alt = "";
  boton.append(icono, texto);
  item.appendChild(boton);
  return item;
}

// La lleva al mapa con su globo abierto. En móvil la hoja baja para que se
// vea el mapa.
function verEstacionBicimad(estacion) {
  if (consultaMovil.matches) fijarEstadoHoja("recogida");
  mapa.setView([estacion.lat, estacion.lon], Math.max(mapa.getZoom(), 17));
  const marcador = marcadoresBicimad.get(estacion.id);
  if (!mapa.hasLayer(marcador)) marcador.addTo(mapa);
  marcador.openPopup();
}

